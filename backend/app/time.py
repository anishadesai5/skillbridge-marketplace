from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return naive UTC for the application's timezone-neutral DateTime columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
