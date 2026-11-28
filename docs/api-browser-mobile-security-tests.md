# API, browser, mobile, and security verification

## Automated API coverage

Run from `backend` with `pytest`.

The suite verifies:

- prospective commission calculation and two-decimal rounding;
- category-specific rules overriding the general commission rule;
- estimate, commission, and provider payout reconciliation;
- the same active rate being used for the estimate and simulated ledger release;
- reviews being limited to the booking customer after completion;
- duplicate reviews and invalid ratings being rejected;
- unrelated customers being unable to open or review another customer's booking;
- providers and administrators being unable to submit customer reviews;
- non-administrators being unable to list or decide disputes; and
- missing, malformed, and expired bearer tokens returning `401`.

## Browser scenarios

Start the application with `docker compose up --build`, then complete these scenarios in Chrome or Edge:

1. Open the marketplace and confirm that each service displays its price, prospective commission rate, commission amount, and estimated provider payout.
2. Open a provider detail page and confirm that the same estimates appear for every package.
3. Confirm that the Customer Reviews section displays persisted ratings and comments, or the empty-state message when no completed-booking reviews exist.
4. Register a customer, sign in, and confirm that the role dashboard loads without console or network errors.
5. Complete a booking workflow and confirm that the Review action appears only after the booking reaches `Completed`.
6. Submit a review and confirm that the provider's average rating and public review list update.

## Mobile layout review

Repeat the public marketplace, provider detail, registration, dashboard, booking, milestone, and notification scenarios at widths of 390 px and 620 px.

Confirm that:

- the page has no horizontal scrolling;
- search filters use a single column;
- booking rows and dashboard metrics stack vertically;
- milestone and provider actions wrap without overlap;
- forms and notification actions use the available width; and
- service cards, reviews, and prospective commission text remain readable.

## Evidence to retain

Keep the pytest summary, React production-build summary, and desktop and mobile screenshots with the weekly status submission. Do not include passwords, tokens, or `.env` values in screenshots.
