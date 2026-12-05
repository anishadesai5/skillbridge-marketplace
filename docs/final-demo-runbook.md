# SkillBridge final demonstration runbook

## Pre-demo checklist

1. Copy `.env.example` to `.env` and set a local random `JWT_SECRET`.
2. Run `docker compose down`, then `docker compose up --build`.
3. Confirm `http://localhost:8000/health` reports `database: connected` and `payment_mode: simulated`.
4. Confirm `http://localhost:5173` shows four services from two approved providers.
5. Run `pytest` from `backend` and `npm run build` from `frontend`.
6. Open the final slides and keep this runbook nearby as a recovery reference.

## Demo logins

| Role | Email | Password |
|---|---|---|
| Customer | `jordan.customer@example.test` | `Customer123!` |
| Provider | `maya.provider@example.test` | `Provider123!` |
| Administrator | `admin@skillbridge.test` | `Admin123!` |

These are local academic demo credentials. Environment variables can override all three passwords.

## Recommended eight-minute sequence

1. **Public marketplace:** filter the approved listings and open Maya Patel's provider details. Point out the rating, persisted review, prospective commission, and estimated provider payout.
2. **Customer dashboard:** sign in as Jordan and show total bookings, unread notifications, the active workflow, and the completed reviewed booking.
3. **Milestone controls:** open the active booking. Show the submitted milestone's approve, revision, and dispute actions and the pending second milestone.
4. **Provider workspace:** sign in as Maya. Show availability management, milestone submission, and dashboard totals.
5. **Business controls:** explain that provider approval, role authorization, availability conflicts, booking transitions, milestone allocation, duplicate release prevention, disputes, and review eligibility are enforced by the API and database.
6. **Verification:** finish with the passing test/build results and the GitHub commit used for the presentation.

## Recovery plan

- If data was changed during rehearsal, rerun `python -m app.seed`; the operation is idempotent and restores the documented logins.
- If a token expires, sign out and sign in again.
- If the web client cannot reach the API, verify `VITE_API_BASE_URL=http://localhost:8000` and check `/health` first.
- If Docker data is unusable, run `docker compose down -v` only when it is safe to discard the local demo database, then rebuild and reseed.

## Evidence to capture

- Public marketplace and provider details
- Customer dashboard and active milestone workflow
- Provider workspace and availability
- Completed booking, review, and simulated ledger totals
- `pytest` result and React production-build result
- Final Git commit URL
