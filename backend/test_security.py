"""Security hardening verification tests (run against the test client)."""
import io
import hmac
import hashlib
import json as _json
from app import create_app
from app.extensions import db as _db
from app.models import User, Contract, EscrowTransaction, ESCROW_PENDING

app = create_app("testing")
# Use a shared file DB so revoked-token rows persist across requests
# (the default :memory: SQLite gives each connection its own database).
import os as _os
_test_db = "/tmp/vc_security_test.db"
if _os.path.exists(_test_db):
    _os.remove(_test_db)
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{_test_db}"
client = app.test_client()

passed = 0
failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}")


def register(email, pw="password123", role="client"):
    return client.post("/api/auth/register", json={
        "email": email,
        "phone": "+234" + str(abs(hash(email)) % 10**10).zfill(10)[:10],
        "password": pw,
        "role": role,
    })


def login(identifier, pw):
    return client.post("/api/auth/login", json={"identifier": identifier, "password": pw})


print("== Token rotation + revocation ==")
with app.app_context():
    _db.drop_all()
    _db.create_all()
r = register("rotate@example.com")
check("register ok", r.status_code == 201)
refresh = r.get_json()["data"]["refresh_token"]

r2 = client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {refresh}"})
check("refresh ok", r2.status_code == 200)
new_refresh = r2.get_json()["data"]["refresh_token"]

r3 = client.post("/api/auth/refresh", headers={"Authorization": f"Bearer {refresh}"})
check("old refresh revoked (401)", r3.status_code == 401)

access = r.get_json()["data"]["access_token"]
me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
check("access works before logout", me.status_code == 200)
lo = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {access}"})
check("logout ok", lo.status_code == 200)
me2 = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
check("access revoked after logout (401)", me2.status_code == 401)

print("== Account lockout ==")
register("lock@example.com")
for _ in range(5):
    login("lock@example.com", "wrongpassword")
locked = login("lock@example.com", "wrongpassword")
check("locked after threshold (423)", locked.status_code == 423)
locked2 = login("lock@example.com", "password123")
check("correct pw blocked while locked (423)", locked2.status_code == 423)

print("== Upload hardening (magic bytes) ==")
register("up@example.com")
tok = login("up@example.com", "password123").get_json()["data"]["access_token"]
png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
good = client.post("/api/upload/media", headers={"Authorization": f"Bearer {tok}"},
                   data={"file": (io.BytesIO(png_bytes), "pic.png")}, content_type="multipart/form-data")
check("valid PNG uploaded", good.status_code == 201)
fake = client.post("/api/upload/media", headers={"Authorization": f"Bearer {tok}"},
                   data={"file": (io.BytesIO(b"<html>alert(1)</html>"), "x.png")}, content_type="multipart/form-data")
check("invalid content rejected (400)", fake.status_code == 400)

print("== Webhook fail-closed (simulation off) ==")
with app.app_context():
    u = User.query.filter_by(email="up@example.com").first()
    c = Contract(reference="VC-TEST-WH", client_id=u.id, artisan_id=u.id, title="t",
                 total_labor=100, total_materials=0)
    _db.session.add(c)
    _db.session.commit()
    t = EscrowTransaction(contract_id=c.id, type="funding", amount=100, reference="WH-1",
                          status=ESCROW_PENDING, gateway="paystack")
    _db.session.add(t)
    _db.session.commit()
# flip to production-like webhook config for this check
app.config["PAYMENT_SIMULATION"] = False
app.config["PAYSTACK_WEBHOOK_SECRET"] = "whsec"
raw = _json.dumps({"event": "charge.success", "data": {"reference": "WH-1", "amount": 10000}}).encode()
sig = hmac.new(b"whsec", raw, hashlib.sha512).hexdigest()
no_sig = client.post("/api/payments/webhook", json=_json.loads(raw.decode()))
check("webhook rejects missing signature (401)", no_sig.status_code == 401)
with_sig = client.post("/api/payments/webhook", data=raw,
                       headers={"Content-Type": "application/json", "x-paystack-signature": sig})
check("webhook accepts valid signature (200)", with_sig.status_code == 200)

print(f"\nRESULT: {passed} passed, {failed} failed")
exit(1 if failed else 0)
