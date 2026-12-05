from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.config import settings
from app.db import Base, SessionLocal, engine
from app.models import Administrator, Booking, BookingStatus, CommissionRule, Credential, Customer, LedgerTransaction, Milestone, MilestoneStatus, Notification, Provider, Review, Role, ServicePackage, UserAccount
from app.security import hash_password
from app.services import publish_provider
from app.time import utc_now


def account(db, email: str, password: str, role: Role) -> UserAccount:
    user = db.scalar(select(UserAccount).where(UserAccount.email == email))
    if user is None:
        user = UserAccount(email=email, password_hash=hash_password(password), role=role)
        db.add(user)
        db.flush()
    else:
        # A seed rerun intentionally restores the documented local demo login.
        user.password_hash = hash_password(password)
        user.role = role
        user.is_active = True
    return user


def seed() -> None:
    """Create a repeatable, presentation-ready local data set."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        provider_user = account(db, "maya.provider@example.test", settings.demo_provider_password, Role.PROVIDER)
        second_provider_user = account(db, "sam.provider@example.test", settings.demo_provider_password, Role.PROVIDER)
        pending_provider_user = account(db, "pending.provider@example.test", settings.demo_provider_password, Role.PROVIDER)
        customer_user = account(db, "jordan.customer@example.test", settings.demo_customer_password, Role.CUSTOMER)
        admin_user = account(db, "admin@skillbridge.test", settings.demo_admin_password, Role.ADMIN)

        provider = db.scalar(select(Provider).where(Provider.user_id == provider_user.id))
        if provider is None:
            provider = Provider(user_id=provider_user.id, first_name="Maya", last_name="Patel")
            db.add(provider)
        provider.bio = "UX designer focused on accessible product experiences."
        provider.portfolio_url = "https://example.test/maya"
        provider.rating = Decimal("5.0")

        second_provider = db.scalar(select(Provider).where(Provider.user_id == second_provider_user.id))
        if second_provider is None:
            second_provider = Provider(user_id=second_provider_user.id, first_name="Sam", last_name="Rivera")
            db.add(second_provider)
        second_provider.bio = "Career coach helping technology professionals prepare for interviews."
        second_provider.portfolio_url = "https://example.test/sam"
        second_provider.rating = Decimal("4.6")

        pending_provider = db.scalar(select(Provider).where(Provider.user_id == pending_provider_user.id))
        if pending_provider is None:
            pending_provider = Provider(user_id=pending_provider_user.id, first_name="Taylor", last_name="Pending")
            db.add(pending_provider)
        pending_provider.bio = "This pending profile must not appear in public search results."
        pending_provider.rating = Decimal("5.0")
        pending_provider.status = "Pending"
        pending_provider.published = False

        customer = db.scalar(select(Customer).where(Customer.user_id == customer_user.id))
        if customer is None:
            customer = Customer(user_id=customer_user.id, first_name="Jordan", last_name="Lee", phone="555-0100")
            db.add(customer)

        administrator = db.scalar(select(Administrator).where(Administrator.user_id == admin_user.id))
        if administrator is None:
            administrator = Administrator(user_id=admin_user.id, name="Avery Morgan", admin_role="PlatformAdmin")
            db.add(administrator)
        db.flush()

        if not db.scalar(select(CommissionRule.id).where(CommissionRule.administrator_id == administrator.id)):
            db.add(CommissionRule(administrator_id=administrator.id, rate=Decimal("10.00"), effective_date=date(2026, 1, 1), category=None))

        def credential(owner: Provider, kind: str, url: str) -> None:
            if not db.scalar(select(Credential.id).where(Credential.provider_id == owner.id, Credential.credential_type == kind)):
                db.add(Credential(provider_id=owner.id, credential_type=kind, document_url=url, status="Verified"))

        credential(provider, "Portfolio Review", "https://example.test/credential")
        credential(second_provider, "Coaching Certificate", "https://example.test/coaching-certificate")
        db.flush()
        publish_provider(db, provider)
        publish_provider(db, second_provider)

        def package(owner: Provider, category: str, title: str, description: str, price: str, days: int) -> ServicePackage:
            item = db.scalar(select(ServicePackage).where(ServicePackage.provider_id == owner.id, ServicePackage.title == title))
            if item is None:
                item = ServicePackage(provider_id=owner.id, category=category, title=title, description=description, price=Decimal(price), duration_days=days)
                db.add(item)
                db.flush()
            return item

        ux_review = package(provider, "Design", "Accessibility UX Review", "A structured accessibility review with prioritized recommendations.", "450.00", 7)
        package(provider, "Design", "Landing Page Critique", "A focused usability review for one landing page.", "175.00", 3)
        package(second_provider, "Career", "Technical Interview Coaching", "A mock interview and personalized feedback session.", "225.00", 2)
        resume_review = package(second_provider, "Career", "Resume Review", "A detailed review of one technical resume.", "95.00", 2)
        hidden = package(pending_provider, "Design", "Hidden Pending Service", "This package is intentionally excluded from search.", "50.00", 1)
        hidden.active = True

        pending_booking = db.scalar(select(Booking).where(Booking.customer_notes == "DEMO: pending provider response"))
        if pending_booking is None:
            pending_booking = Booking(customer_id=customer.id, provider_id=second_provider.id, package_id=resume_review.id, status=BookingStatus.PENDING, booking_date=date.today() + timedelta(days=3), total=resume_review.price, payment_held=True, customer_notes="DEMO: pending provider response")
            db.add(pending_booking)
            db.flush()

        active_booking = db.scalar(select(Booking).where(Booking.customer_notes == "DEMO: active milestone workflow"))
        if active_booking is None:
            active_booking = Booking(customer_id=customer.id, provider_id=provider.id, package_id=ux_review.id, status=BookingStatus.ACTIVE, booking_date=date.today() + timedelta(days=7), total=ux_review.price, payment_held=True, customer_notes="DEMO: active milestone workflow", provider_response_note="Accepted for the requested date", responded_at=utc_now())
            db.add(active_booking)
            db.flush()
            db.add_all([
                Milestone(booking_id=active_booking.id, sequence=1, description="Accessibility findings and prioritized issue list", status=MilestoneStatus.SUBMITTED, allocation_pct=Decimal("50.00"), deliverable_url="https://example.test/demo/findings", submission_notes="Initial findings are ready for customer review.", submission_count=1, submitted_at=utc_now()),
                Milestone(booking_id=active_booking.id, sequence=2, description="Final recommendations and implementation checklist", status=MilestoneStatus.PENDING, allocation_pct=Decimal("50.00")),
            ])

        completed_booking = db.scalar(select(Booking).where(Booking.customer_notes == "DEMO: completed reviewed booking"))
        if completed_booking is None:
            completed_booking = Booking(customer_id=customer.id, provider_id=provider.id, package_id=ux_review.id, status=BookingStatus.COMPLETED, booking_date=date.today() - timedelta(days=14), total=ux_review.price, payment_held=True, customer_notes="DEMO: completed reviewed booking", provider_response_note="Completed successfully", responded_at=utc_now())
            db.add(completed_booking)
            db.flush()
            completed_milestone = Milestone(booking_id=completed_booking.id, sequence=1, description="Completed accessibility assessment", status=MilestoneStatus.APPROVED, allocation_pct=Decimal("100.00"), deliverable_url="https://example.test/demo/final-report", submission_notes="Final report delivered.", submission_count=1, submitted_at=utc_now(), approved_at=utc_now())
            db.add(completed_milestone)
            db.flush()
            db.add(LedgerTransaction(booking_id=completed_booking.id, milestone_id=completed_milestone.id, provider_id=provider.id, customer_id=customer.id, transaction_type="MilestoneRelease", amount=Decimal("450.00"), commission_amount=Decimal("45.00"), payout_amount=Decimal("405.00"), status="SimulatedReleased"))
            db.add(Review(booking_id=completed_booking.id, customer_id=customer.id, provider_id=provider.id, rating=5, comment="Clear, actionable recommendations and excellent communication."))

        if not db.scalar(select(Notification.id).where(Notification.recipient_user_id == provider_user.id, Notification.title == "Demo milestone ready for review")):
            db.add(Notification(recipient_user_id=provider_user.id, notification_type="DemoReady", title="Demo milestone ready for review", message="The seeded active booking demonstrates milestone actions and notifications.", booking_id=active_booking.id))

        db.commit()


if __name__ == "__main__":
    seed()
