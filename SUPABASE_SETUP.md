# Supabase Setup Guide (`billing-system`)

Follow these steps to create a new Supabase project (or restore an existing one) and connect it to `billing-system`.

---

## 1. Create a New Supabase Project

1. Go to [https://supabase.com/dashboard](https://supabase.com/dashboard) and sign in.
2. Click **New project** (select your organization if prompted).
3. Fill in:
   - **Name:** `ssm-billing` (or any name)
   - **Database Password:** Choose a strong password and **save it**. *(Avoid special characters like `#`, `@`, `/` if possible, or URL-encode them as `%23`, `%40`, `%2F`.)*
   - **Region:** `South Asia (Mumbai)` (`ap-south-1`)
4. Click **Create new project** and wait 1–2 minutes until provisioning finishes.

---

## 2. Get the Database Connection String (Session Pooler)

1. Click the **Connect** button at the top of your Supabase project dashboard.
2. Under **Connection String → Type: `URI`**, select **Method: `Session pooler`**.
   > **Important:** Use **Session pooler** (works over IPv4 in Docker/Windows). Direct connection (`db.<ref>.supabase.co`) is IPv6-only on newer projects.
3. Copy the URI and replace `[YOUR-PASSWORD]` with your database password:
   ```text
   postgresql://postgres.<project-ref>:<YOUR-PASSWORD>@aws-0-ap-south-1.pooler.supabase.com:5432/postgres
   ```
4. Change the scheme prefix from `postgresql://` to `postgresql+psycopg://` for SQLAlchemy:
   ```text
   postgresql+psycopg://postgres.<project-ref>:<YOUR-PASSWORD>@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require
   ```

---

## 3. Get Project URL & Anon Key (Optional — only for Supabase Auth)

1. Go to **Project Settings** (gear icon) → **API** (or **Data API / API Keys**).
2. Copy:
   - **Project URL:** `https://<project-ref>.supabase.co`
   - **anon / public** key

---

## 4. Configure `.env.supabase`

Edit `.env.supabase` in the repository root:

### Option A: Supabase Postgres + Local Login
```env
ENV=production
AUTH_MODE=legacy
JWT_SECRET_KEY=<your-32-plus-char-secret>
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_PASSWORD=<strong-12+-char-password>
DATABASE_URL=postgresql+psycopg://postgres.<project-ref>:<YOUR-PASSWORD>@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require
```

### Option B: Supabase Postgres + Supabase Auth
```env
ENV=production
AUTH_MODE=supabase
SUPABASE_URL=https://<project-ref>.supabase.co
DATABASE_URL=postgresql+psycopg://postgres.<project-ref>:<YOUR-PASSWORD>@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require
```
*(If using Option B, also update `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in `frontend/.env.local` and set `"role": "admin"` in Supabase `raw_app_meta_data` for your user.)*

---

## 5. Run Containers, Migrations & Import Excel Data

From the repository root:

```powershell
cd <repo-dir>

# 1. Start the API container using .env.supabase
docker compose -f docker-compose.supabase.yml up --build -d

# 2. Create all tables in Supabase
docker compose -f docker-compose.supabase.yml exec -T api alembic upgrade head

# 3. Import stock & customers from Excel
docker cp "<path-to-stock-sheet.xls>" billing_api:/tmp/stock.xls
docker compose -f docker-compose.supabase.yml exec -T api python -m scripts.import_ssm_excel /tmp/stock.xls
```

*(Note: Check `docker-compose.supabase.yml` port mapping — if port `8000` is used by another app, map `"8001:8000"` to match `VITE_API_BASE_URL=http://127.0.0.1:8001` in `frontend/.env.local`.)*

---

## 6. Note on Paused Free-Tier Projects

Supabase automatically pauses free-tier projects after **7 days of inactivity**. If your app suddenly cannot connect (`Could not resolve host` or connection timeout), open the [Supabase Dashboard](https://supabase.com/dashboard) and click **Restore project**.
