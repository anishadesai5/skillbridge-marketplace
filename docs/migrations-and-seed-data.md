# Migrations and Seed Data

## Apply the schema

From the `backend` directory:

```powershell
alembic upgrade head
python -m app.seed
```

The initial Alembic revision creates the SkillBridge tables and the constraints defined by the SQLAlchemy model. Important constraints include unique account email addresses, positive service prices and booking totals, provider ratings between zero and five, unique milestone sequence numbers per booking, milestone allocation limits, commission limits, and ledger reconciliation.

Revision `0003` adds provider availability records, booking response notes and timestamps, and the terminal Rejected booking status. Provider availability is unique by provider and date.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Customer | `jordan.customer@example.test` | `Customer123!` |
| Provider | `maya.provider@example.test` | `Provider123!` |
| Administrator | `admin@skillbridge.test` | `Admin123!` |

These credentials are only for the local academic demonstration. The seed process stores password hashes, not plaintext passwords.

The seeded providers have verified credentials and four public service packages. The seed also creates a pending booking, an active milestone workflow, and a completed reviewed booking with a reconciled simulated ledger release. Running the seed command again does not duplicate demonstration records and restores the configured local demo passwords.

Override the local credentials with `DEMO_CUSTOMER_PASSWORD`, `DEMO_PROVIDER_PASSWORD`, and `DEMO_ADMIN_PASSWORD`. Never reuse these academic demo credentials in a deployed environment.
