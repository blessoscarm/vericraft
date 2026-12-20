"""End-to-end smoke test of the VeriCraft backend using the Flask test client."""
import os, tempfile
from cryptography.fernet import Fernet

os.environ["APP_ENV"] = "development"
os.environ["FIELD_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["PAYMENT_SIMULATION"] = "true"
os.environ["ADMIN_REGISTRATION_CODE"] = "bootstrap"
db_fd, db_path = tempfile.mkstemp(suffix=".db")
os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"

from app import create_app
from app.extensions import db

app = create_app("development")
c = app.test_client()

def call(method, path, json=None, token=None, headers=None):
    h = headers or {}
    if token:
        h["Authorization"] = f"Bearer {token}"
    r = c.open(path, method=method, json=json, headers=h)
    try:
        body = r.get_json()
    except Exception:
        body = r.data
    ok = 200 <= r.status_code < 300
    print(f"{method} {path} -> {r.status_code}", "OK" if ok else body)
    if not ok:
        raise SystemExit(f"FAILED at {path}: {body}")
    return body

# Create tables
with app.app_context():
    db.create_all()

# 1. Register admin, client, artisan
admin = call("POST", "/api/auth/register",
    {"email":"admin@vericraft.ng","phone":"+2348000000001","password":"password123",
     "role":"admin","admin_code":"bootstrap"})["data"]
admin_token = admin["access_token"]

client = call("POST", "/api/auth/register",
    {"email":"client@vericraft.ng","phone":"+2348000000002","password":"password123",
     "role":"client","full_name":"Ada Client"})["data"]
client_token = client["access_token"]

artisan = call("POST", "/api/auth/register",
    {"email":"artisan@vericraft.ng","phone":"+2348000000003","password":"password123",
     "role":"artisan","business_name":"FineBuild","craft_category":"renovation"})["data"]
artisan_token = artisan["access_token"]
artisan_id = artisan["user"]["id"]

# 2. Artisan submits identity verification -> queued for admin review (pending)
v = call("POST", "/api/verification/submit",
    {"nin":"12345678901","bvn":"12345678902","address":"12 Allen Ave","city":"Ikeja",
     "state":"Lagos","business_name":"FineBuild","craft_category":"renovation"},
    token=artisan_token)["data"]
assert v["verification_status"] == "pending", "submission should be pending admin review"
assert v["nin_masked"].endswith("***"), "NIN must be masked"
print("NIN masked as:", v["nin_masked"])

# 3. Admin reviews and verifies the artisan
call("PATCH", f"/api/admin/artisans/{artisan_id}/verify",
     {"status":"verified","note":"looks good"}, token=admin_token)
verified = call("GET", f"/api/artisans/{artisan_id}")["data"]
assert verified["verification_status"] == "verified", verified
assert verified["nin_verified"] and verified["bvn_verified"], "admin verify confirms identity"
assert verified["role"] == "artisan"

# 4. Client creates a contract with 2 milestones
contract = call("POST", "/api/contracts",
    {"artisan_id":artisan_id,"title":"Kitchen Renovation",
     "description":"Full kitchen remodel","before_image_url":"https://x/y.jpg",
     "milestones":[
        {"title":"Demolition","description":"Remove old cabinets","labor_amount":50000,"materials_amount":20000},
        {"title":"Finish","description":"Install new","labor_amount":80000,"materials_amount":50000},
     ]}, token=client_token)["data"]
contract_id = contract["id"]
assert contract["status"] == "awaiting_artisan"
print("Contract total:", contract["total_cost"])

# 5. Artisan accepts
contract = call("PATCH", f"/api/contracts/{contract_id}/accept", token=artisan_token)["data"]
assert contract["status"] == "awaiting_funding"

# 6. Client funds escrow (simulation -> immediate success, activates contract)
fund = call("POST", f"/api/escrow/{contract_id}/fund", {"amount":200000}, token=client_token)["data"]
assert fund["contract"]["status"] == "active", fund
print("Escrow balance after funding:", fund["contract"]["escrow_balance"])

# 7. Artisan submits proof for milestone 1
m1 = contract["milestones"][0]
proof = call("POST", f"/api/contracts/{contract_id}/milestones/{m1['id']}/proof",
    {"proof_url":"https://x/proof1.jpg","proof_lat":6.5,"proof_lng":3.3}, token=artisan_token)["data"]
assert proof["status"] == "submitted"

# 8. Client approves milestone 1 -> release
approved = call("POST", f"/api/contracts/{contract_id}/milestones/{m1['id']}/approve",
    {"note":"Looks great"}, token=client_token)["data"]
assert approved["escrow_balance"] == "130000.0", approved["escrow_balance"]
print("Escrow balance after milestone 1 release:", approved["escrow_balance"])

# 9. Variation order (materials price rise)
var = call("POST", "/api/variations",
    {"contract_id":contract_id,"milestone_id":m1["id"],"reason":"Tile prices rose 20%",
     "additional_labor":0,"additional_materials":15000,"supplier_invoice_url":"https://x/inv.pdf"},
    token=artisan_token)["data"]
assert var["status"] == "pending"
resolved = call("POST", f"/api/variations/{var['id']}/resolve",
    {"resolution":"topup","note":"approve top up"}, token=client_token)["data"]
assert float(resolved["total_materials"]) == 85000.0, resolved["total_materials"]
print("New total cost after variation:", resolved["total_cost"])
# client tops up escrow
call("POST", f"/api/escrow/{contract_id}/fund", {"amount":15000}, token=client_token)

# 10. Approve milestone 2
m2 = resolved["milestones"][1]
call("POST", f"/api/contracts/{contract_id}/milestones/{m2['id']}/proof",
    {"proof_url":"https://x/proof2.jpg"}, token=artisan_token)
final = call("POST", f"/api/contracts/{contract_id}/milestones/{m2['id']}/approve",
    token=client_token)["data"]
assert final["status"] == "completed", final["status"]
print("Contract completed. Final balance:", final["escrow_balance"])

# 11. Security: unauthenticated access blocked
r = c.get("/api/contracts")
assert r.status_code in (401, 403), r.status_code
print("Unauthenticated request blocked:", r.status_code)

print("\nALL CHECKS PASSED ✅")
os.close(db_fd)
