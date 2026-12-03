# Pennywise

A responsive, private personal finance workspace built with Next.js App Router / TypeScript, FastAPI / SQLAlchemy, and PostgreSQL. The starting repository was empty.

## Start with Docker

Requires Docker Engine and Compose. Copy `.env.example` to `.env`, set a strong `POSTGRES_PASSWORD`, then run:

```sh
cp .env.example .env
docker compose up --build
```

Open http://localhost:3000 and choose **Create an account**. No sample financial records are inserted. Each account receives only default category names. PostgreSQL data persists in the `pgdata` volume. The backend runs `alembic upgrade head` before starting. Only the Next.js server is exposed; it proxies `/api` to FastAPI on the internal network.

## Run services individually

Use Node.js 22+, Python 3.10+ (3.12 recommended), and PostgreSQL 16+. Create the database and user, then export environment variables from your local `.env` using your environment manager. In particular set `DATABASE_URL`, `APP_URL`, and `COOKIE_SECURE`. Percent-encode special characters in a manually assembled DATABASE_URL. Compose passes the password separately and handles special characters safely. `.env` is not automatically loaded outside Compose.

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

`API_URL` defaults to http://127.0.0.1:8000. Production checks: `npm run build` in frontend and `python -m pytest tests -q` in backend. Interactive API documentation is available on the backend at `/docs` when running directly.

## Features and accounting

- Signup, login, logout, profile preferences, SMTP password reset; Argon2 password hashes, expiring opaque sessions stored as hashes, HttpOnly SameSite cookies, reset tokens hashed and single use. Resetting a password revokes all sessions.
- Dashboard: daily totals in the profile time zone, month selector, six-month income/expense chart, category chart, balance, EMI commitments, upcoming selected-month unpaid EMI, savings progress, and income planner.
- Income and expense CRUD, category/search/date filters, 20-row pagination, daily/weekly/monthly recurrence, and CSV export with spreadsheet formula escaping. Recurrences are materialized on data reads through the local current day; monthly dates clamp to month end. Edit the original recurring entry to affect future occurrences; generated historical occurrences are independent. Deleting a recurring source stops further generation.
- Per-loan monthly due days and start dates, optional lender balances/rates/counts, completed status, idempotent monthly payment prevention, and undo. Balances/counts are snapshots supplied by the user; payments do not automatically amortize balances or decrement remaining counts. Non-monthly repayment schedules are outside this monthly EMI product.
- Category budgets per month with user-configurable near-limit warning. Duplicate category budgets are rejected.
- Monthly/yearly reports, arbitrary date range, category breakdown for selected month, and CSV export of the user's income/expense transactions. EMI payments appear separately in reports.
- Every record query and mutation is scoped to its authenticated owner, including payment creation, undo and CSV export. Tests exercise cross-account IDs for each resource.

**Accounting:** EMI payments must be entered in the EMI tracker, not also as expense transactions. The UI labels expenses as excluding EMI payments. Dashboard balance subtracts actual payments allocated to the selected EMI month; reports use actual payment dates. Savings is positive unspent cash, not a separate savings ledger. The planner uses profile essentials + other planned expenses + active monthly EMIs + savings target + buffer. Planned expense inputs explicitly exclude EMIs. Currency selection changes units, without exchange-rate conversion. Charts and aggregates derive from authenticated API records and refresh after mutations. The current implementation fetches the user's full dataset for charts and client-side filters; for very large ledgers, add server-side aggregation and pagination.

## Email and deployment configuration

Password reset requires `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM`, and optionally `SMTP_USER` / `SMTP_PASSWORD`; STARTTLS is required. Without SMTP, the endpoint still returns a generic privacy-preserving message but cannot deliver mail. No reset tokens are returned by the API or logged. Reset links expire after 30 minutes.

For deployment, put the frontend behind HTTPS, set `APP_URL` to its exact public origin and `COOKIE_SECURE=true`. Set a production database credential, enable managed PostgreSQL backups, and keep the backend private. Use a shared rate limiter at the reverse proxy when deploying multiple API workers; the included authentication throttle is per process. Hosting is not provisioned by this repository. No external analytics or financial integrations are included. Fonts load from Google Fonts with system fallbacks.

## Key modules

- `backend/app/models.py`: user-owned entities, foreign keys, indexes, uniqueness constraints.
- `backend/app/main.py`: authenticated CRUD, sessions, reset delivery, recurring transactions, payment and CSV routes.
- `backend/migrations/`: Alembic initial schema migration. Future revisions should use explicit operations and preserve earlier revision definitions.
- `backend/tests/test_api.py`: isolation, validation, CSV, duplicate payment, and logout regression checks.
- `frontend/app/page.tsx`: connected dashboard, forms, charts, reports, settings and authentication.
- `frontend/app/globals.css`: responsive interface and accessible focus styles.
- `compose.yaml`, service Dockerfiles, `.env.example`: deployment and environment setup.

## Monthly income goals

Dashboard and Budgets include one private goal per month for **new net income after creation**. Existing transactions are excluded using a server-captured record cutoff. Progress = daily net amounts: newly recorded income minus newly recorded expenses within the selected month. EMI payments, undoing payments, and creating, editing or deleting EMIs never affect monthly or mini income goal progress. Backdated entries added afterward count if they belong to the goal month; changing or removing older entries does not affect the goal. Edits/deletions of newer records adjust progress. Recurring entries already due are generated before setting the starting point.

A ₹2,000 goal starts at ₹0 even if the existing available balance is ₹403. Recording ₹500 income and ₹100 expenses afterward produces ₹400 progress and ₹1,600 remaining. Negative net activity increases the shortfall, and displayed progress is clamped to 0–100%. Editing the amount preserves the starting point. Remove and recreate the goal to start again. Goals never reserve or transfer money.

Migration `003` captures the current starting point for existing goals, so those goals restart from zero when the migration runs. Previous creation-time history was not recorded and cannot be reconstructed reliably. Financial records and targets are preserved. Deploy the backend before the frontend; Render’s startup command runs `alembic upgrade head` automatically.

### Mini income goals

Named milestones appear beneath each main monthly income goal on Dashboard and the tracker. Add, edit or remove a name and amount. Targets together cannot exceed the main target; lowering the parent target below the sum is rejected. Milestones fill in creation order from the main goal's positive net income, without double-counting: with ₹800 progress and milestones of ₹500 and ₹500, they show ₹500 and ₹300. Later spending can reduce milestone progress. Editing amounts or removing milestones reallocates progress in the same order. Mini goals inherit the main goal's original starting point and do not change transactions. Deleting the main goal deletes its milestones too. Migration `004` creates the user-owned `mini_goals` table; Render's existing startup command applies it on deployment.
