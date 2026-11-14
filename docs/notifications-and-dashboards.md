# In-app notifications and dashboards

This increment implements the Task 19 functionality scheduled for November 9 through November 17.

## Notification events

- A booking request notifies the assigned provider.
- An acceptance or rejection notifies the customer.
- A milestone submission notifies the customer.
- A revision request notifies the provider.
- A milestone approval notifies the provider once, even if the approval request repeats.

Users can list their own notifications, filter for unread items, and mark an item as read. Authorization prevents one user from opening or updating another user's notification.

## Dashboard summaries

The shared dashboard endpoint returns role-specific totals for bookings, pending bookings, active work, milestone actions, unread notifications, and simulated releases. Customer totals use the simulated released amount. Provider totals use the simulated payout after commission.
