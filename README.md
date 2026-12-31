# Billing System API

## What problem this solves

This service provides a small, reliable backend for billing workflows:

- Track customers
- Create invoices from inventory batches with stock validation
- Ensure stock deductions/restorations are consistent under concurrency
- Provide authentication and role-based access for staff/admin users

It is designed as an API-only backend with predictable error responses and production-friendly logging.

## Architecture overview

- API layer: FastAPI routes under `/api/v1/*`
- Service layer: business rules + transactional logic (e.g., invoice creation/cancellation)
- Data layer: SQLAlchemy ORM models backed by PostgreSQL
- Migrations: Alembic
- Cross-cutting: JSON structured logs, request IDs, health checks, and one in-process daily report task

## Transaction guarantees

Invoice operations are executed atomically:

- Invoice creation locks the referenced batch rows (`SELECT ... FOR UPDATE`), checks expiry/stock, writes invoice + items, and deducts stock in a single DB transaction.
- Invoice cancellation locks invoice/items/batches and restores stock in a single DB transaction.

Money values are stored as `NUMERIC(12,2)` and handled as `Decimal` (no floats).

## Tech stack

- Python 3.12
- FastAPI
- SQLAlchemy 2.x
- Alembic
- PostgreSQL
- Auth:
	- Legacy mode: local JWT auth (python-jose) + password hashing (passlib/bcrypt)
	- Supabase mode: Supabase Auth JWTs verified via JWKS (RS256)

## How to run locally

### Prereqs

- Python 3.12
- PostgreSQL

### Setup

1. Create a virtual environment and install dependencies:

	- `pip install -r requirements.txt`

2. Create a `.env` file (you can start from `.env.example`):

	- `ENV=development`
	- `DATABASE_URL=postgresql+psycopg://postgres:<YOUR_DB_PASSWORD>@localhost:5433/billing_db`

	Choose one auth mode:
	- Legacy JWT auth (default):
	  - `AUTH_MODE=legacy`
	  - `JWT_SECRET_KEY=<your 32+ char secret>`
	- Supabase Auth (Option B):
	  - `AUTH_MODE=supabase`
	  - `SUPABASE_URL=https://<your-project-ref>.supabase.co`
	  - (optional) `SUPABASE_JWT_AUDIENCE=authenticated`

3. Run migrations:

	- `alembic upgrade head`

4. Start the API:

	- `uvicorn app.main:app --reload`

### Verify

- Health: `GET http://127.0.0.1:8000/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

## Auth quick check

### Legacy mode (AUTH_MODE=legacy)

- Login: `POST /api/v1/auth/login`
- Register (staff only): `POST /api/v1/auth/register`
- Use the returned access token as: `Authorization: Bearer <token>`

### Supabase mode (AUTH_MODE=supabase)

- Frontend signs in via Supabase Auth and receives a Supabase access token.
- Call the API with: `Authorization: Bearer <supabase_access_token>`

Role requirement:
- The API expects an application role claim of `admin` or `staff` in `app_metadata.role`.
- Set this for users using a privileged process (recommended). For example, from the Supabase SQL editor (with appropriate privileges/service role):
	- `update auth.users set raw_app_meta_data = raw_app_meta_data || '{"role":"staff"}'::jsonb where email = 'someone@example.com';`

Notes:
- Self-registration always creates a `staff` user (cannot register as admin).
- On startup, the API can bootstrap a single initial admin user if the `users` table is empty.
	Configure via env vars: `BOOTSTRAP_ADMIN_EMAIL`, `BOOTSTRAP_ADMIN_PASSWORD`.

## Frontend connectivity (important)

By default, the frontend should call the API via `VITE_API_BASE_URL`.

- If the API runs on `http://127.0.0.1:8000`, set (in your frontend env):
  - `VITE_API_BASE_URL=http://127.0.0.1:8000`

Also ensure the API allows your frontend origin via `CORS_ALLOW_ORIGINS`:
- Vite dev server default: `http://localhost:5173`

### Frontend Supabase env (for Supabase Auth)

In `frontend/.env` (or your shell env when running Vite), set:

- `VITE_SUPABASE_URL=https://<your-project-ref>.supabase.co`
- `VITE_SUPABASE_ANON_KEY=<your supabase anon key>`

## How to run (end-to-end)

### 1) Start backend + database (Docker)

- `docker compose up --build`

Then run migrations (once):

- `docker compose exec api alembic upgrade head`

Verify:

- `GET http://127.0.0.1:8000/health` (must be 200)

### Run backend against Supabase (Docker)

If you want Docker to run the API container but use Supabase Postgres/Auth (no local `db` container), use:

- Create `.env.supabase` (you can copy from `.env.supabase.example`) and set:
	- `DATABASE_URL=...` (Supabase Postgres connection string)
	- `AUTH_MODE=supabase`
	- `SUPABASE_URL=https://<your-project-ref>.supabase.co`
- Then run:
	- `docker compose -f docker-compose.supabase.yml up --build`

### 2) Start frontend (Vite)

In another terminal:

- `cd frontend`
- `npm install`
- `VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev`

Open:

- `http://localhost:5173`

### If you land on /forbidden

You are logged in with a user that is not `STAFF` or `ADMIN` (or the role isn’t set correctly in the DB).
Protected routes require `STAFF`/`ADMIN`.
