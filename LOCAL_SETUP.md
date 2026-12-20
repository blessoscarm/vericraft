# VeriCraft — Local Development Setup (VS Code)

Run the whole platform on your machine with VS Code. **No database install required** — local dev uses SQLite by default; PostgreSQL/Supabase is only for production.

---

## 1. Things to install

| Tool | Version | Why | Install |
|------|---------|-----|---------|
| **Python** | 3.10+ (3.13 fine) | Backend (Flask) | https://www.python.org/downloads/ — tick **“Add Python to PATH”** on Windows |
| **pip** | ships with Python | Install packages | already included with Python |
| **Node.js + npm** | Node 18+ (20 LTS fine) | Frontend (React/Vite) | https://nodejs.org/ (LTS) |
| **Git** | any | (optional) clone/manage | https://git-scm.com/ |
| **VS Code** | latest | Editor | https://code.visualstudio.com/ |
| **PostgreSQL** | *optional* | Only for prod-like local testing | https://www.postgresql.org/ — **not needed** for the default SQLite flow |

**Recommended VS Code extensions:** *Python* (ms-python.python), *ESLint*, *Prettier*, *SQLite Viewer*, *REST Client*.

Verify installs:
```bash
python --version      # e.g. Python 3.13.x
pip --version
node --version        # e.g. v20.x
npm --version
```

---

## 2. Get the code

If you have the project folder already (e.g. from this workspace), copy it to your machine, e.g. `C:\dev\vericraft` or `~/dev/vericraft`.

Folder layout you should have:
```
vericraft/
├── backend/
│   ├── app/                 # Flask app (models, routes, services)
│   ├── migrations/          # DB migrations (Alembic)
│   ├── run.py               # entry point
│   ├── requirements.txt
│   ├── .env.example
│   ├── Procfile · render.yaml
│   └── test_flow.py
└── frontend/
    ├── src/                 # React app
    ├── package.json
    ├── vite.config.js
    └── index.html
```

---

## 3. Backend setup (terminal 1)

```bash
cd backend

# create & activate a virtual environment
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# install dependencies
pip install -r requirements.txt

# create your local environment file
cp .env.example .env
```

Open `.env` and set **two** values (the rest have safe dev defaults):

```ini
# Generate a Fernet key for encrypting NIN/BVN (run, then paste output):
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
FIELD_ENCRYPTION_KEY= paste_the_key_here

# Code needed to register the first admin account in the UI
ADMIN_REGISTRATION_CODE= bootstrap
```

> Leave `DATABASE_URL` **empty** → the app uses a local SQLite file at `backend/instance/dev.db`.

Create the database tables:
```bash
# Windows PowerShell / macOS-Linux:
$env:FLASK_APP="run:app"        # PowerShell
export FLASK_APP=run:app        # bash/zsh
flask db upgrade
```

Run the backend:
```bash
python run.py
```
→ API + (if built) the SPA available at **http://localhost:5000** (`GET /api/health` should return JSON).

---

## 4. Frontend setup (terminal 2)

You have **two** ways to run the UI.

### Option A — Vite dev server (recommended for development, hot reload)
```bash
cd frontend
npm install
npm run dev
```
→ Open **http://localhost:5173**. Vite proxies `/api` and `/uploads` to the Flask backend on :5000.

### Option B — Single server (Flask serves the built SPA)
```bash
cd frontend
npm install
npm run build      # outputs frontend/dist
cd ../backend
python run.py      # serves API + SPA together on :5000
```
→ Open **http://localhost:5000**.

---

## 5. Create accounts & try the flow

1. Go to the app (`:5173` or `:5000`) → **Get started**.
2. Register a **Customer**, an **Artisan**, and an **Admin** (admin needs code `bootstrap`).
3. As the **Artisan**: submit NIN `12345678901` + BVN `12345678902` (simulation auto-verifies).
4. As **Admin**: open Admin page → confirm the artisan.
5. As **Customer**: Find artisans → Hire → create a contract with milestones → fund escrow → approve proofs.
6. As **Artisan**: accept contract → upload proof per milestone.

Payments run in **simulation mode** (`PAYMENT_SIMULATION=true`), so no real money moves.

---

## 6. Useful commands

```bash
# Backend
flask db migrate -m "describe change"   # generate a new migration
flask db upgrade                        # apply migrations
flask db downgrade                      # rollback one step
pytest                                  # (add tests under backend/tests)

# Frontend
npm run build       # production bundle -> frontend/dist
npm run preview    # preview the built bundle locally
```

---

## 7. Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError` on import | Activate the venv (`.venv`) and re-run `pip install -r requirements.txt`. |
| `unable to open database file` | Run `flask db upgrade` first; ensure `backend/instance/` exists. |
| Frontend can’t reach API (CORS / network) | Make sure Flask is running on :5000 and `.env` `CORS_ORIGINS` includes `http://localhost:5173`. In Vite dev, the proxy handles `/api`. |
| 401 after login in the UI | Clear `localStorage` (devtools → Application) and log in again; tokens auto-refresh. |
| `FIELD_ENCRYPTION_KEY` errors | Generate a Fernet key (see step 3) and paste it into `.env`. |
| Port already in use | Change the port: `python run.py` uses `$PORT` (default 5000); Vite uses `npm run dev -- --port 3000`. |

---

## 8. Going to production (later)

- **Database:** set `DATABASE_URL` to your Supabase/Postgres connection string.
- **Backend:** deploy to Render using `render.yaml` + `Procfile` (gunicorn). `releaseCommand` runs `flask db upgrade`.
- **Frontend:** `VITE_API_BASE=https://<your-backend>.onrender.com npm run build`, deploy `dist/` to Supabase Hosting.
- Set real `PAYSTACK_*` keys and `PAYMENT_SIMULATION=false`; enable `USE_TALISMAN=true`.
