# VeriCraft

**Milestone escrow & contractor-verification platform for high-trust service projects in Nigeria** — starting with home renovations, auto repairs, and custom craftsmanship.

VeriCraft is a three-sided ecosystem (Customers · Artisans · Platform Admins) that protects both sides of a job:

1. **Verified onboarding** — artisans prove identity via **NIN/BVN**, address checks, and a portfolio of past work.
2. **Split digital contracts** — quotes separate *locked labour* from *itemised materials*, broken into clear **milestones**. The artisan uploads a live "before" photo.
3. **Milestone escrow** — the client funds a **CBN-regulated escrow** (Paystack / Flutterwave). Money is held safely: the artisan knows it's there, the client is protected from non-delivery.
4. **Proof-of-work & release** — at each milestone the artisan submits **timestamped, geotagged** photo/video proof; on client approval the phase funds release automatically.
5. **Fair variation orders** — if material prices rise, the artisan raises an in-app variation with a supplier invoice; the client tops up escrow or supplies materials — no stalls.

---

## Tech stack

| Layer      | Technology |
|------------|------------|
| Backend    | Python · Flask · Flask-SQLAlchemy · Flask-JWT-Extended · Flask-Bcrypt · Flask-Limiter |
| Frontend   | React 18 · React Router · Bootstrap 5 · Vite · Axios |
| Database   | PostgreSQL (Supabase) — SQLite for local dev |
| Payments   | Paystack / Flutterwave (simulation mode for local dev) |
| Hosting    | Backend → **Render** · Static SPA → **Supabase Hosting** |
| Security   | Fernet field-encryption (NIN/BVN), JWT, rate limiting, CORS allow-list, Talisman headers, bcrypt |

---

## Project structure

```
vericraft/
├── backend/                 # Flask API + serves built SPA in dev
│   ├── app/
│   │   ├── __init__.py      # App factory, blueprint registration, JWT handlers
│   │   ├── config.py        # dev / prod / test configs
│   │   ├── models.py        # Users, profiles, contracts, milestones, escrow, variations
│   │   ├── schemas.py       # Marshmallow (de)serialization + validation
│   │   ├── crypto.py        # Fernet encryption for NIN/BVN
│   │   ├── decorators.py    # role_required guards
│   │   ├── errors.py        # Centralised JSON error handlers
│   │   ├── routes/          # auth, artisans, verification, contracts, milestones,
│   │   │                    #   escrow, variations, upload, admin, payment(webhook)
│   │   └── services/        # payment.py (Paystack/Flutterwave), verification.py (KYC)
│   ├── migrations/          # Flask-Migrate / Alembic
│   ├── run.py               # Entry point
│   ├── requirements.txt
│   ├── Procfile · render.yaml · .env.example
│   └── test_flow.py         # End-to-end smoke test
└── frontend/                # React SPA
    ├── src/
    │   ├── api.js           # Axios instance + token refresh
    │   ├── AuthContext.jsx  # Auth state
    │   ├── App.jsx          # Routes + landing page
    │   └── pages/           # Auth, Directory, ArtisanPublic, ClientPortal,
    │                        #   ArtisanPortal, ContractDetail, AdminPortal
    ├── vite.config.js
    └── package.json
```

---

## Running locally (single server, zero config)

The backend serves the built React app automatically when `frontend/dist` exists, so one command runs everything:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # dev defaults are safe; generate FIELD_ENCRYPTION_KEY
flask db upgrade                # create tables from migration
python run.py                   # http://localhost:5000  (serves API + SPA)
```

Open http://localhost:5000.

> Tip: to run the front-end as a hot-reload Vite dev server instead, use the
> two-process setup (below). The Vite proxy forwards `/api` and `/uploads` to :5000.

### Two-process dev (Vite + Flask)

```bash
# terminal 1 — backend
cd backend && flask db upgrade && python run.py

# terminal 2 — frontend (hot reload on :5173)
cd frontend && npm install && npm run dev
```

---

## Environment variables

Copy `backend/.env.example` → `backend/.env`. Key values:

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY`, `JWT_SECRET_KEY` | Session / token signing (must be strong in prod) |
| `DATABASE_URL` | Postgres URL (Supabase). Leave unset → local SQLite |
| `FIELD_ENCRYPTION_KEY` | **Fernet key** — encrypts NIN/BVN at rest. Generate: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `PAYMENT_PROVIDER` / `PAYMENT_SIMULATION` | `paystack` or `flutterwave`; `true` simulates success without real money |
| `PAYSTACK_SECRET_KEY`, `PAYSTACK_PUBLIC_KEY`, `PAYSTACK_WEBHOOK_SECRET` | Real gateway keys (prod) |
| `ADMIN_REGISTRATION_CODE` | Required to register the first admin |
| `USE_TALISMAN` | `true` in prod → HSTS + security headers |
| `CORS_ORIGINS` | Comma-separated allowed front-end origins |

---

## Demo walkthrough

1. **Register** as a *Customer* and as an *Artisan* (and an *Admin* with the code).
2. Artisan → **submit NIN/BVN** (simulation auto-verifies). Admin → confirm in the admin queue.
3. Customer → **Find artisans**, open a profile, **Hire**, and build a contract with milestones.
4. Artisan → **accept** the contract. Customer → **fund escrow** (activates the job).
5. Artisan → upload **proof** per milestone. Customer → **approve** → funds release.
6. Mid-project, artisan raises a **variation** (supplier invoice); customer approves a **top-up** and funds the difference.
7. All milestones approved → contract **completes**.

---

## Security posture

- **Passwords** — bcrypt with configurable cost (default 12).
- **Sensitive PII** — NIN/BVN are **encrypted at rest with Fernet** (key-versioned, with a `FIELD_ENCRYPTION_KEY_PREVIOUS` for zero-downtime rotation) and only ever returned **masked** (`123********`), and only to the owner/admin. Missing key in production is **fail-closed** (app refuses to start).
- **Auth** — stateless JWT (15-min access + 30-day refresh) with **refresh-token rotation + server-side revocation** (logout and every refresh revoke the previous token via a `revoked_tokens` blocklist; `JWT_BLOCKLIST_ENABLED`).
- **Brute-force protection** — failed-login counter with temporary account lockout (`423 Locked`) after 5 attempts for 15 minutes.
- **Rate limiting** — auth endpoints throttled (login 10/min, register 5/min) plus a global default.
- **CORS** — strict allow-list (no wildcard). Security headers via Talisman in prod (HSTS, frame-deny, no-sniff).
- **Input validation** — Marshmallow schemas reject malformed payloads; SQL built only through the ORM (no string concatenation).
- **DB hardening** — `CHECK` constraints on every enum/amount column, `UNIQUE` constraints (e.g. one milestone position per contract), indexes on all FK/lookup columns, and an append-only `escrow_audit_logs` money trail.
- **Uploads** — filename never trusted; file **content (magic bytes)** is validated against its declared type, size-capped at 15 MB, stored with a random name, and served as `Content-Disposition: attachment` + `X-Content-Type-Options: nosniff` so user content can't execute in the browser.
- **Admin bootstrap** — admin registration gated behind a shared code so the role can't be spoofed openly.
- **KYC** — pluggable provider seam (`simulation | dojah | identitypass`); real providers verify NIN/BVN and cross-check the returned name.
- **Payments** — escrow funding/verification and artisan disbursement are isolated in a service layer with a safe simulation fallback. **Webhooks are fail-closed**: in production they require a valid HMAC-SHA512 `x-paystack-signature`, refuse to trust an unconfigured secret, and reject a charge whose paid amount (kobo→naira) doesn't match the escrow transaction.

### Pre-production checklist
- [ ] Set `FIELD_ENCRYPTION_KEY` (Fernet key) — required in prod, app won't boot without it.
- [ ] Set `DATABASE_URL` to Supabase Postgres; run `flask db upgrade`.
- [ ] `PAYMENT_SIMULATION=false` + real `PAYSTACK_SECRET_KEY` / `PAYSTACK_WEBHOOK_SECRET`.
- [ ] `KYC_PROVIDER=dojah|identitypass` + `KYC_PROVIDER_KEY` (+ `KYC_PROVIDER_APP_ID` for Dojah).
- [ ] `USE_TALISMAN=true` and **`FORCE_HTTPS=false`** (Render/Supabase terminate TLS and health-check over HTTP; forcing HTTPS would 301-redirect the health check and crash-loop the service — HSTS is still sent for real browsers). Only set `FORCE_HTTPS=true` if your proxy does NOT terminate TLS.
- [ ] `CORS_ORIGINS` = your frontend domain(s) only (e.g. `https://vericraft.netlify.app`).
- [ ] `RATELIMIT_STORAGE_URI=redis://...` so limits survive restarts/multiple workers.
- [ ] Move media storage to Supabase Storage / S3 and return CDN URLs.
- [ ] Add monitoring/alerting on the `escrow_audit_logs` table.

---

## Production deployment

### Backend → Render

1. Push the repo; create a **Web Service** using `render.yaml` (provided).
2. Add a **Render Postgres** database (or paste a **Supabase** Postgres connection string into `DATABASE_URL`).
3. Set env vars (see above). `releaseCommand` runs `flask db upgrade`; `startCommand` runs `gunicorn run:app`.
4. Health check: `GET /api/health`. `FORCE_HTTPS` is `false` by default so Render's HTTP health check passes.

### Static SPA → Supabase Hosting / Netlify / Vercel

```bash
cd frontend
# Easiest: use the provided script (pass the Render API URL)
./deploy.sh https://<your-render-backend>.onrender.com
# Equivalent manual build:
VITE_API_BASE=https://<your-render-backend>.onrender.com npm run build
```

# Deploy the dist/ folder to Supabase Hosting (or Netlify/Vercel).
```

Set `CORS_ORIGINS` on the backend to your Supabase site URL.

---

## API summary

| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| POST | `/api/auth/register` `/login` `/refresh` `/me` | public | Auth |
| POST | `/api/verification/submit` · `/me` | artisan | NIN/BVN + address |
| GET  | `/api/artisans` · `/api/artisans/<id>` · `/me` | public/artisan | Discovery + profile |
| POST | `/api/artisans/me/portfolio` | artisan | Portfolio item |
| POST | `/api/contracts` · GET list/detail · PATCH `accept`/`cancel` | client/artisan | Contracts |
| POST | `/api/contracts/<id>/milestones/<m>/proof\|approve\|reject` | artisan/client | Proof & release |
| POST | `/api/escrow/<id>/fund` · GET status | client | Funding & balance |
| POST | `/api/variations` · PATCH `<id>/resolve` | artisan/client | Variations |
| POST | `/api/upload/media` | any | Media (proof/portfolio) |
| GET/PATCH | `/api/admin/artisans…` · `/admin/stats` | admin | Verification queue |

See `backend/test_flow.py` for a full worked example of the escrow lifecycle.
