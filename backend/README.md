# ARGUS AI Business Expansion Advisor — Backend API

Production-ready FastAPI backend for the **ARGUS AI Business Expansion Advisor** platform, providing persistent relational storage on **Supabase PostgreSQL** for startup corporate profiles, multi-country expansion plans, and granular workforce requirements.

---

## 1. System Architecture & Relational Schema

The backend maps to the normalized PostgreSQL database schema (`argus-expansion` on Supabase):

```
┌─────────────────────────────────┐
│        public.companies         │
│  (Startup Profile & Parameters) │
└────────────────┬────────────────┘
                 │ 1
                 │
                 ▼ M (ON DELETE CASCADE)
┌─────────────────────────────────┐
│      public.expansion_plans     │
│    (Target Country & Strategy)  │
└────────────────┬────────────────┘
                 │ 1
                 │
                 ▼ M (ON DELETE CASCADE)
┌─────────────────────────────────┐
│  public.workforce_requirements  │
│      (14-Role Staffing Plan)    │
└─────────────────────────────────┘
```

### Table Mappings:
1. **`public.companies`**:
   - `id`: UUID (Primary Key)
   - `name`: Company / startup name
   - `current_country`: Home jurisdiction (e.g. `India`)
   - `industry`: Business sector (e.g. `Software / SaaS`)
   - `business_model`: Operating model (`B2B`, `B2C`, etc.)
   - `company_size`, `annual_revenue_usd`, `current_employees`
   - `expansion_budget_usd`, `expansion_budget_home_currency`, `home_currency`
   - `timeline`, `has_physical_products`
   - `created_at`, `updated_at`: Timestamps

2. **`public.expansion_plans`**:
   - `id`: UUID (Primary Key)
   - `company_id`: Foreign Key referencing `public.companies(id)` (ON DELETE CASCADE)
   - `name`: Plan title
   - `target_country_code`: Primary destination code (`SG`, `AE`, `DE`)
   - `selected_countries`: Array / JSON of countries evaluated
   - `objectives`: Array of expansion objectives
   - `priorities`: JSON map of strategic priorities
   - `factor_weights`: JSON map of scoring factor weights
   - `cost_overrides`: JSON map of user cost overrides
   - `completed_checklist_ids`: Array of roadmap checklist step IDs
   - `created_at`, `updated_at`: Timestamps

3. **`public.workforce_requirements`**:
   - `id`: UUID (Primary Key)
   - `plan_id`: Foreign Key referencing `public.expansion_plans(id)` (ON DELETE CASCADE)
   - `role`: Role category (e.g. `Software / IT`, `Customer Support`)
   - `count`: Headcount (minimum 1)
   - `experience`: `Entry`, `Mid`, `Senior`, `Executive`
   - `skill_level`: Optional tier (`Unskilled`, `Semi-skilled`, `Skilled`)
   - `salary_expectation_monthly_usd`: Monthly base salary per employee in USD
   - `languages`: Array of required languages
   - `work_mode`: `On-site`, `Hybrid`, `Remote`
   - `preference`: `Local employee`, `Foreign employee`, `Either`
   - `qualification`: Optional prerequisite
   - `created_at`, `updated_at`: Timestamps

---

## 2. Windows PowerShell Setup & Execution

### Step 1: Open PowerShell in the backend directory
```powershell
cd D:\EDI_Ty\backend
```

### Step 2: Create and activate a Python virtual environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
*(If PowerShell displays an execution policy restriction, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and re-run the activate command).*

### Step 3: Install backend dependencies
```powershell
pip install -r requirements.txt
```

### Step 4: Configure environment variables
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Edit `backend/.env` with your actual Supabase connection string:
```ini
DATABASE_URL=postgresql://postgres:[YOUR-PASSWORD]@db.[PROJECT-REF].supabase.co:5432/postgres
```
> **Security Rule**: The `.env` file is excluded in `.gitignore`. Never commit credentials to version control. The React frontend never connects directly to the database.

### Step 5: Start the local FastAPI server
```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Interactive Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
- Interactive ReDoc: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- Health check: [http://localhost:8000/health](http://localhost:8000/health)
- Database health: [http://localhost:8000/health/database](http://localhost:8000/health/database)

---

## 3. Running the Test Suite

The test suite runs against an **isolated in-memory SQLite database** with foreign key cascading and does not delete or alter any real user data in Supabase.

From the `D:\EDI_Ty` root:
```powershell
python -m pytest backend/tests -v
```
Or from `D:\EDI_Ty\backend`:
```powershell
pytest tests -v
```

---

## 4. API Endpoints Reference

| Method | Endpoint | Description |
|:---|:---|:---|
| `GET` | `/health` | Application status & version |
| `GET` | `/health/database` | Supabase PostgreSQL connectivity check |
| `POST` | `/api/v1/companies` | Register a new company / startup |
| `GET` | `/api/v1/companies` | List all companies (paginated) |
| `GET` | `/api/v1/companies/{company_id}` | Retrieve company by UUID |
| `POST` | `/api/v1/plans` | Create an expansion plan (validates parent company exists) |
| `GET` | `/api/v1/plans` | List expansion plans (optional `?company_id=` filter) |
| `GET` | `/api/v1/plans/{plan_id}` | Get plan details with attached workforce & company info |
| `PATCH` | `/api/v1/plans/{plan_id}` | Partially update an expansion plan |
| `DELETE` | `/api/v1/plans/{plan_id}` | Delete plan (cascades deletion to workforce) |
| `GET` | `/api/v1/plans/{plan_id}/workforce` | List all workforce roles for a plan |
| `POST` | `/api/v1/plans/{plan_id}/workforce` | Add a workforce requirement to a plan |
| `PATCH` | `/api/v1/workforce/{workforce_id}` | Update workforce requirement (count, salary, mode) |
| `DELETE` | `/api/v1/workforce/{workforce_id}` | Delete workforce requirement |

---

## 5. Security & CORS Configuration

- **CORS Protection**: Configured strictly for local frontend origins: `http://localhost:5173`, `http://localhost:8081`, `http://localhost:8080`, and `http://127.0.0.1:8081`.
- **Database Credentials**: Managed through server-side `pydantic-settings`. Passwords are sanitized and masked in logs.
- **Input Validation**: Strict Pydantic v2 schemas reject malformed payloads, non-UUID identifiers, and invalid numeric constraints with standard HTTP 422 errors.
- **SQL Injection Prevention**: Built entirely with SQLAlchemy 2.x parameterized statements and ORM mappings.
