# Disputes and completed-booking reviews

## Dispute workflow

1. The provider submits a milestone.
2. The booking customer opens a dispute and supplies a reason.
3. The API changes the milestone from `Submitted` to `Disputed`.
4. A disputed milestone cannot pass the approval guard, so no simulated ledger release is recorded.
5. An administrator reviews the open dispute and records a decision and resolution.
6. A `resume` decision restores `Submitted` so the customer can approve the work. A `revision` decision changes the milestone to `RevisionReq` so the provider can resubmit it.
7. The customer and provider receive an in-app decision notification.

Only the booking customer may open the dispute. A milestone may have only one dispute, and a resolved dispute cannot be decided twice.

## Review workflow

1. The booking must be in `Completed` status.
2. The booking customer submits a whole-number rating from one through five and an optional comment.
3. The API creates one review linked to the booking, customer, and provider.
4. The provider average is recalculated from all persisted reviews.
5. The provider receives an in-app notification.

The API rejects early reviews, reviews from unrelated customers, invalid ratings, and a second review for the same booking. Provider reviews are available through a public read endpoint.

## Verification

Automated tests cover the release block, administrator resume and revision decisions, role authorization, completion-only review eligibility, duplicate prevention, provider rating recalculation, and public review retrieval. The React client exposes a Dispute action for submitted milestones and a Review action for completed customer bookings.
