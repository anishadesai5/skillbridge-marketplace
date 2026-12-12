# SkillBridge Marketplace

CS 701 implementation of the SkillBridge independent service provider marketplace. This repository converts the approved CS 700 DFDs, ERD, application design, and security design into a runnable academic prototype.

## Current checkpoint scope

- Three roles: customer, provider, administrator
- Provider profiles, credentials, service packages, and publication approval
- Customer discovery and booking persistence
- Booking milestones and simulated transaction ledger
- Database constraints derived from BR-01 through BR-15
- Seeded demonstration records and acceptance tests
- Registration, login, password hashing, and bearer-token authentication
- Customer, provider, and administrator route protection
- Provider profile submission and administrator approval
- Searchable service listings with category, price, rating, and keyword filters
- Approved provider detail pages and active package display
- Authenticated booking requests with server-calculated pricing
- Customer booking history with persisted Pending status
- Validated booking lifecycle from Pending through Completed or Cancelled
- Provider-defined milestones with unique sequences and exact 100% allocation
- Provider availability calendar and booking conflict prevention
- Provider booking inbox with accept and reject responses
- Provider milestone submission and resubmission after customer revision requests
- Idempotent customer approval with reconciled simulated commission and payout records
- Persistent in-app notifications for booking and milestone events
- Role-specific dashboard counts, milestone actions, and simulated release totals
- Customer disputes that pause milestone approval until an administrator decides the outcome
- Completed-booking reviews with one rating per booking and recalculated provider averages
- Effective-date commission rules with prospective commission and provider-payout estimates
- Responsive customer, provider, booking, notification, and review layouts

The application does not collect, hold, or transfer real funds. All charges, commissions, and payouts are simulated ledger records.

## Stack

- React, TypeScript, and Vite client
- Python FastAPI API
- PostgreSQL database
- SQLAlchemy and Alembic migrations
- pytest API and business-rule tests
- Docker Compose local environment

## Local setup with Docker Desktop

1. Copy `.env.example` to `.env`.
2. Run `docker compose up --build`.
3. Open the API documentation at `http://localhost:8000/docs`.
4. Open the client at `http://localhost:5173`.

The API container applies the migration and loads seed data during startup.

## Windows evaluator release

Extract the complete `SkillBridge_Windows_x64.zip` archive and double-click
`SkillBridge.exe`. Keep the `_internal` folder beside the executable. The app
opens the default browser and listens only on the local machine. Use the demo
accounts below. Close the console or press Ctrl+C when finished.

The portable release bundles the compiled React app and the API runtime and
seeds an embedded SQLite database at
`%LOCALAPPDATA%\SkillBridge\demo.sqlite3`. It requires no separate development
runtime or database server. The normal developer deployment still uses PostgreSQL.

To rebuild the Windows x64 release, use Python 3.12, PowerShell 7.5 or later,
Node.js, and the backend requirements. Install PyInstaller 6.22.3 into the same
Python environment. From the repository root:

```powershell
npm.cmd --prefix frontend ci
$env:VITE_API_BASE_URL = ''
npm.cmd --prefix frontend run build
Remove-Item Env:VITE_API_BASE_URL
$assets = (Resolve-Path frontend/dist).Path
python -m PyInstaller --onedir --name SkillBridge --paths backend `
  --hidden-import uvicorn.logging --hidden-import uvicorn.loops.asyncio `
  --hidden-import uvicorn.protocols.http.h11_impl --hidden-import uvicorn.lifespan.on `
  --hidden-import sqlalchemy.dialects.sqlite.pysqlite --hidden-import pwdlib.hashers.argon2 `
  --add-data "$($assets):dist" --specpath build --workpath build --distpath dist `
  backend/portable_demo.py
```

Distribute the complete `dist/SkillBridge` folder. Migration 0007 upgrades
existing PostgreSQL installations to the normalized schema. Keep a pre-upgrade
backup if an installation may need to return to revision 0006.

## Run backend without Docker

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item ..\.env.example ..\.env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

## Tests

```powershell
cd backend
pytest
```

## Seeded demonstration data

| Role | Email |
|---|---|
| Customer | `jordan.customer@example.test` |
| Provider | `maya.provider@example.test` |
| Administrator | `admin@skillbridge.test` |

The local demo passwords are `Customer123!`, `Provider123!`, and `Admin123!` for the roles shown above. They can be overridden through `DEMO_CUSTOMER_PASSWORD`, `DEMO_PROVIDER_PASSWORD`, and `DEMO_ADMIN_PASSWORD`. The seed command is repeatable and restores the configured local credentials without storing plaintext passwords in the database. Change all demo credentials and `JWT_SECRET` before any non-demo use.

The seed also prepares three presentation scenarios: a pending provider response, an active two-milestone workflow, and a completed booking with a reconciled simulated release and customer review.

## Authentication and approval endpoints

- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`
- `GET` and `PUT /providers/me`
- `POST /providers/me/credentials`
- `GET /admin/providers/pending`
- `POST /admin/providers/{provider_id}/decision`

## Customer search and booking endpoints

- `GET /services`
- `GET /providers/{provider_id}`
- `POST /bookings` (customer only)
- `GET /customers/me/bookings` (customer only)

## Booking state and milestone endpoints

- `GET /bookings/{booking_id}` (booking customer, provider, or administrator)
- `PATCH /bookings/{booking_id}/status` (authorized customer or provider)
- `PUT /bookings/{booking_id}/milestones` (assigned provider only)

The normal lifecycle is `Pending -> Confirmed -> Active -> Completed`. A customer may cancel an eligible booking, and the assigned provider may reject a Pending request. Completed, Cancelled, and Rejected are terminal states. Milestone allocations must total exactly 100 percent before work can start, and every milestone must be approved before a booking can be completed.

## Provider availability and response endpoints

- `GET /providers/me/availability`
- `PUT /providers/me/availability`
- `GET /providers/me/bookings`
- `POST /providers/me/bookings/{booking_id}/response`

Providers can block or reopen future dates from the React workspace. Booking creation rejects explicitly unavailable dates and dates already reserved by a nonterminal request. Providers can accept a Pending request, which moves it to Confirmed, or reject it with a required reason. Rejected and Cancelled requests release the date for a new request.

## Milestone submission, revision, and approval endpoints

- `POST /bookings/{booking_id}/milestones/{milestone_id}/submit` (assigned provider)
- `POST /bookings/{booking_id}/milestones/{milestone_id}/revision` (booking customer)
- `POST /bookings/{booking_id}/milestones/{milestone_id}/approve` (booking customer)

Providers may submit pending work and resubmit work after a revision request. Customers may request a revision only while work is submitted. Approval is idempotent: repeating the request returns the original simulated ledger release instead of creating a duplicate. The release amount is the booking total multiplied by the milestone allocation; the prototype records a 10% simulated commission and a payout equal to the release minus commission.

## Notifications and dashboards

- `GET /notifications`
- `POST /notifications/{notification_id}/read`
- `GET /dashboard`

Booking requests, provider responses, milestone submissions, revision requests, and milestone approvals create persistent notifications for the affected user. The customer and provider dashboards summarize booking status, pending milestone actions, unread notifications, and simulated release or payout totals.

## Dispute and review endpoints

- `POST /bookings/{booking_id}/milestones/{milestone_id}/disputes` (booking customer)
- `GET /admin/disputes` (administrator)
- `POST /admin/disputes/{dispute_id}/decision` (administrator)
- `POST /bookings/{booking_id}/reviews` (booking customer)
- `GET /providers/{provider_id}/reviews`
- `GET /commission/estimate?amount={amount}&category={category}`

A dispute can be opened only for submitted milestone work. Opening it changes the milestone to `Disputed`, so the existing approval guard blocks simulated release. An administrator records either a resume decision, returning the milestone to `Submitted`, or a revision decision, returning it to `RevisionReq`. Both parties receive the decision as an in-app notification.

A customer can review a booking only after it reaches `Completed`. The database and API both enforce one review per booking and ratings from one through five. Each accepted review recalculates the provider's displayed average rating.

Public service and provider responses include the active prospective commission rate, estimated commission, and estimated provider payout. The same effective commission rule is applied when a customer approves a milestone, keeping the estimate and simulated ledger release consistent. The React client displays these estimates and the provider's persisted completed-booking reviews.

## Week 11 verification

The API regression suite covers commission estimates, category-specific rules, ledger reconciliation, review eligibility, cross-account booking access, role restrictions, and missing, invalid, and expired tokens. The responsive client collapses filters, booking rows, actions, forms, notifications, and dashboard metrics for phone layouts. See `docs/api-browser-mobile-security-tests.md` for the browser and mobile scenario checklist.

## Final demonstration

The final demo uses the seeded accounts and scenarios above. See `docs/final-demo-runbook.md` for startup checks, the recommended presentation sequence, recovery steps, and the exact evidence to capture.

## Design traceability

See `docs/design-traceability.md`, `docs/database-model.md`, `docs/checkpoint-acceptance.md`, `docs/migrations-and-seed-data.md`, `docs/authentication-and-roles.md`, `docs/provider-approval-workflow.md`, `docs/customer-search-and-booking.md`, `docs/booking-state-and-milestones.md`, `docs/provider-availability-and-responses.md`, `docs/disputes-and-reviews.md`, `docs/api-browser-mobile-security-tests.md`, and `docs/final-demo-runbook.md`.
