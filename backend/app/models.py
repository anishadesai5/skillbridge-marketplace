import enum
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey, Numeric, String, Text, UniqueConstraint, cast, func, select
from sqlalchemy.orm import column_property,  Mapped, mapped_column, relationship
from app.db import Base
from app.time import utc_now

class Role(str, enum.Enum): CUSTOMER="customer"; PROVIDER="provider"; ADMIN="administrator"
class BookingStatus(str, enum.Enum): PENDING="Pending"; CONFIRMED="Confirmed"; ACTIVE="Active"; COMPLETED="Completed"; CANCELLED="Cancelled"; REJECTED="Rejected"
class MilestoneStatus(str, enum.Enum): PENDING="Pending"; SUBMITTED="Submitted"; REVISION="RevisionReq"; DISPUTED="Disputed"; APPROVED="Approved"

class UserAccount(Base):
    __tablename__="user_account"
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[str]=mapped_column(String(255),unique=True,index=True)
    password_hash: Mapped[str]=mapped_column(String(255))
    role: Mapped[Role]=mapped_column(Enum(Role))
    is_active: Mapped[bool]=mapped_column(Boolean,default=True)

class Notification(Base):
    __tablename__="notification"
    __table_args__ = (CheckConstraint("booking_id IS NULL OR milestone_id IS NULL", name="ck_notification_single_target"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    recipient_user_id: Mapped[int]=mapped_column(ForeignKey("user_account.id"),index=True)
    notification_type: Mapped[str]=mapped_column(String(50),index=True)
    title: Mapped[str]=mapped_column(String(160))
    message: Mapped[str]=mapped_column(Text)
    direct_booking_id: Mapped[int|None] = mapped_column("booking_id", ForeignKey("booking.id"), nullable=True)
    milestone_id: Mapped[int|None]=mapped_column(ForeignKey("milestone.id"),nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime,default=utc_now,index=True)
    read_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True)

class Provider(Base):
    __tablename__="provider"; __table_args__=(CheckConstraint("baseline_rating >= 0 AND baseline_rating <= 5",name="ck_provider_rating"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("user_account.id"),unique=True)
    first_name: Mapped[str]=mapped_column(String(100)); last_name: Mapped[str]=mapped_column(String(100))
    status: Mapped[str]=mapped_column(String(30),default="Pending"); bio: Mapped[str|None]=mapped_column(Text)
    portfolio_url: Mapped[str|None]=mapped_column(String(500)); baseline_rating: Mapped[Decimal]=mapped_column(Numeric(2,1),default=0)
    published: Mapped[bool]=mapped_column(Boolean,default=False)
    credentials=relationship("Credential",cascade="all, delete-orphan"); packages=relationship("ServicePackage",cascade="all, delete-orphan"); availability=relationship("ProviderAvailability",cascade="all, delete-orphan")

class ProviderAvailability(Base):
    __tablename__="provider_availability"; __table_args__=(UniqueConstraint("provider_id","availability_date",name="uq_provider_availability_date"),)
    id: Mapped[int]=mapped_column(primary_key=True); provider_id: Mapped[int]=mapped_column(ForeignKey("provider.id")); availability_date: Mapped[date]=mapped_column(Date,index=True)
    available: Mapped[bool]=mapped_column(Boolean,default=False); note: Mapped[str|None]=mapped_column(String(500),nullable=True); updated_at: Mapped[datetime]=mapped_column(DateTime,default=utc_now,onupdate=utc_now)

class Credential(Base):
    __tablename__="credential"
    id: Mapped[int]=mapped_column(primary_key=True); provider_id: Mapped[int]=mapped_column(ForeignKey("provider.id"))
    credential_type: Mapped[str]=mapped_column(String(100)); document_url: Mapped[str]=mapped_column(String(500)); status: Mapped[str]=mapped_column(String(30),default="Pending")

class ServicePackage(Base):
    __tablename__="service_package"; __table_args__=(CheckConstraint("price > 0",name="ck_package_price_positive"),)
    id: Mapped[int]=mapped_column(primary_key=True); provider_id: Mapped[int]=mapped_column(ForeignKey("provider.id"))
    category: Mapped[str]=mapped_column(String(100),index=True); title: Mapped[str]=mapped_column(String(160)); description: Mapped[str]=mapped_column(Text)
    price: Mapped[Decimal]=mapped_column(Numeric(12,2)); duration_days: Mapped[int]=mapped_column(default=1); active: Mapped[bool]=mapped_column(Boolean,default=True)

class Customer(Base):
    __tablename__="customer"
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("user_account.id"),unique=True)
    first_name: Mapped[str]=mapped_column(String(100)); last_name: Mapped[str]=mapped_column(String(100)); phone: Mapped[str|None]=mapped_column(String(30)); status: Mapped[str]=mapped_column(String(30),default="Active")

class Booking(Base):
    __tablename__="booking"; __table_args__=(CheckConstraint("total > 0",name="ck_booking_total_positive"),)
    id: Mapped[int]=mapped_column(primary_key=True); customer_id: Mapped[int]=mapped_column(ForeignKey("customer.id")); package_id: Mapped[int]=mapped_column(ForeignKey("service_package.id"))
    status: Mapped[BookingStatus]=mapped_column(Enum(BookingStatus),default=BookingStatus.PENDING); booking_date: Mapped[date]=mapped_column(Date); payment_held: Mapped[bool]=mapped_column(Boolean,default=True); total: Mapped[Decimal]=mapped_column(Numeric(12,2))
    customer_notes: Mapped[str|None]=mapped_column(Text,nullable=True)
    provider_response_note: Mapped[str|None]=mapped_column(Text,nullable=True)
    responded_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime,default=utc_now)
    milestones=relationship("Milestone",cascade="all, delete-orphan")

class Milestone(Base):
    __tablename__="milestone"; __table_args__=(UniqueConstraint("booking_id","sequence",name="uq_milestone_booking_sequence"),CheckConstraint("allocation_pct > 0 AND allocation_pct <= 100",name="ck_milestone_allocation"))
    id: Mapped[int]=mapped_column(primary_key=True); booking_id: Mapped[int]=mapped_column(ForeignKey("booking.id")); sequence: Mapped[int]=mapped_column(); description: Mapped[str]=mapped_column(Text)
    status: Mapped[MilestoneStatus]=mapped_column(Enum(MilestoneStatus),default=MilestoneStatus.PENDING); deliverable_url: Mapped[str|None]=mapped_column(String(500)); submission_notes: Mapped[str|None]=mapped_column(Text); revision_reason: Mapped[str|None]=mapped_column(Text); submission_count: Mapped[int]=mapped_column(default=0); submitted_at: Mapped[datetime|None]=mapped_column(DateTime); approved_at: Mapped[datetime|None]=mapped_column(DateTime); allocation_pct: Mapped[Decimal]=mapped_column(Numeric(5,2))

class LedgerTransaction(Base):
    __tablename__="ledger_transaction"; __table_args__=(CheckConstraint("amount >= 0 AND commission_amount >= 0 AND commission_amount <= amount",name="ck_release_amounts"),UniqueConstraint("milestone_id","transaction_type",name="uq_milestone_transaction_type"))
    id: Mapped[int]=mapped_column(primary_key=True); milestone_id: Mapped[int]=mapped_column(ForeignKey("milestone.id"))
    transaction_type: Mapped[str]=mapped_column(String(30)); amount: Mapped[Decimal]=mapped_column(Numeric(12,2)); commission_amount: Mapped[Decimal]=mapped_column(Numeric(12,2)); created_at: Mapped[datetime]=mapped_column(DateTime,default=utc_now); status: Mapped[str]=mapped_column(String(30),default="Simulated")

class BookingLedgerTransaction(Base):
    """Historical booking-level events, independent of milestone releases."""

    __tablename__ = "booking_ledger_transaction"
    __table_args__ = (
        CheckConstraint(
            "amount >= 0 AND commission_amount >= 0 AND commission_amount <= amount",
            name="ck_booking_ledger_amounts",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("booking.id"))
    transaction_type: Mapped[str] = mapped_column(String(30))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    commission_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    status: Mapped[str] = mapped_column(String(30), default="Simulated")


class Administrator(Base):
    __tablename__="administrator"
    id: Mapped[int]=mapped_column(primary_key=True); user_id: Mapped[int]=mapped_column(ForeignKey("user_account.id"),unique=True); name: Mapped[str]=mapped_column(String(150)); admin_role: Mapped[str]=mapped_column(String(50),default="PlatformAdmin")

class Dispute(Base):
    __tablename__="dispute"; __table_args__=(UniqueConstraint("milestone_id",name="uq_dispute_milestone"),)
    id: Mapped[int]=mapped_column(primary_key=True); milestone_id: Mapped[int]=mapped_column(ForeignKey("milestone.id")); administrator_id: Mapped[int|None]=mapped_column(ForeignKey("administrator.id"),nullable=True); reason: Mapped[str]=mapped_column(Text); status: Mapped[str]=mapped_column(String(30),default="Open"); created_at: Mapped[datetime]=mapped_column(DateTime,default=utc_now); decided_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True); resolution: Mapped[str|None]=mapped_column(Text)

class Review(Base):
    __tablename__="review"; __table_args__=(UniqueConstraint("booking_id",name="uq_review_booking"),CheckConstraint("rating >= 1 AND rating <= 5",name="ck_review_rating"))
    id: Mapped[int]=mapped_column(primary_key=True); booking_id: Mapped[int]=mapped_column(ForeignKey("booking.id")); rating: Mapped[int]=mapped_column(); comment: Mapped[str|None]=mapped_column(Text,nullable=True); created_at: Mapped[datetime]=mapped_column(DateTime,default=utc_now)

class CommissionRule(Base):
    __tablename__="commission_rule"; __table_args__=(CheckConstraint("rate > 0 AND rate < 100",name="ck_commission_rate"),)
    id: Mapped[int]=mapped_column(primary_key=True); administrator_id: Mapped[int]=mapped_column(ForeignKey("administrator.id")); rate: Mapped[Decimal]=mapped_column(Numeric(5,2)); effective_date: Mapped[date]=mapped_column(Date); category: Mapped[str|None]=mapped_column(String(100))

class AdminAuditLog(Base):
    __tablename__="admin_audit_log"
    id: Mapped[int]=mapped_column(primary_key=True); administrator_id: Mapped[int]=mapped_column(ForeignKey("administrator.id")); action: Mapped[str]=mapped_column(String(120)); target: Mapped[str]=mapped_column(String(160)); created_at: Mapped[datetime]=mapped_column(DateTime,default=utc_now); outcome: Mapped[str]=mapped_column(String(80))


# Preserve API fields while deriving them from their owning records.
Booking.provider_id = column_property(
    select(ServicePackage.provider_id).where(ServicePackage.id == Booking.package_id)
    .correlate_except(ServicePackage).scalar_subquery()
)
for model in (LedgerTransaction, Notification, Dispute):
    source_booking_id = (
        select(Milestone.booking_id).where(Milestone.id == model.milestone_id)
        .correlate_except(Milestone).scalar_subquery()
    )
    if model is Notification:
        model.booking_id = column_property(func.coalesce(model.direct_booking_id, source_booking_id))
    elif model is LedgerTransaction:
        model.booking_id = column_property(source_booking_id)

for model in (LedgerTransaction, Dispute, Review):
    booking_id = (
        select(Milestone.booking_id).where(Milestone.id == model.milestone_id)
        .correlate_except(Milestone).scalar_subquery()
        if model is Dispute else model.booking_id
    )
    model.customer_id = column_property(
        select(Booking.customer_id).where(Booking.id == booking_id)
        .correlate_except(Booking).scalar_subquery()
    )

for model in (LedgerTransaction, Review):
    model.provider_id = column_property(
        select(ServicePackage.provider_id).join(Booking, Booking.package_id == ServicePackage.id)
        .where(Booking.id == model.booking_id)
        .correlate_except(Booking, ServicePackage).scalar_subquery()
    )

LedgerTransaction.payout_amount = column_property(
    LedgerTransaction.amount - LedgerTransaction.commission_amount
)
BookingLedgerTransaction.payout_amount = column_property(
    BookingLedgerTransaction.amount - BookingLedgerTransaction.commission_amount
)
Provider.rating = column_property(
    func.coalesce(
        select(cast(func.round(cast(func.avg(Review.rating), Numeric), 1), Numeric(2, 1)))
        .join(Booking, Booking.id == Review.booking_id)
        .join(ServicePackage, ServicePackage.id == Booking.package_id)
        .where(ServicePackage.provider_id == Provider.id)
        .correlate_except(Review, Booking, ServicePackage).scalar_subquery(),
        Provider.baseline_rating,
    )
)
