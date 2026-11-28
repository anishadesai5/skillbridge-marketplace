from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.models import BookingStatus, MilestoneStatus, Role

class PackageOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int; provider_id:int; category:str; title:str; description:str; price:Decimal; duration_days:int
    commission_rate:Decimal=Decimal("0")
    estimated_commission:Decimal=Decimal("0")
    estimated_provider_payout:Decimal=Decimal("0")

class ProviderOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int; first_name:str; last_name:str; bio:str|None; portfolio_url:str|None; rating:Decimal; packages:list[PackageOut]=[]

class ServiceListingOut(BaseModel):
    package_id:int
    provider_id:int
    provider_name:str
    provider_rating:Decimal
    category:str
    title:str
    description:str
    price:Decimal
    duration_days:int
    commission_rate:Decimal
    estimated_commission:Decimal
    estimated_provider_payout:Decimal

class CommissionEstimateOut(BaseModel):
    amount:Decimal
    category:str|None
    commission_rate:Decimal
    commission_amount:Decimal
    provider_payout:Decimal

class BookingCreate(BaseModel):
    package_id:int
    booking_date:date
    customer_notes:str|None=Field(default=None,max_length=2000)

class BookingOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int; customer_id:int; provider_id:int; package_id:int; status:str; booking_date:date; payment_held:bool; total:Decimal; customer_notes:str|None; provider_response_note:str|None; responded_at:datetime|None; created_at:datetime

class BookingTransitionRequest(BaseModel):
    status:BookingStatus

class ProviderBookingResponse(BaseModel):
    decision:str=Field(pattern="^(accept|reject)$")
    reason:str|None=Field(default=None,max_length=1000)

class ProviderAvailabilityUpdate(BaseModel):
    availability_date:date
    available:bool=False
    note:str|None=Field(default=None,max_length=500)

class ProviderAvailabilityOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    provider_id:int
    availability_date:date
    available:bool
    note:str|None
    updated_at:datetime

class MilestoneCreate(BaseModel):
    sequence:int=Field(gt=0)
    description:str=Field(min_length=3,max_length=4000)
    allocation_pct:Decimal=Field(gt=0,le=100,decimal_places=2)

class MilestoneBatchCreate(BaseModel):
    milestones:list[MilestoneCreate]=Field(min_length=1,max_length=20)

    @model_validator(mode="after")
    def validate_batch(self):
        sequences=[item.sequence for item in self.milestones]
        if len(sequences)!=len(set(sequences)):
            raise ValueError("Milestone sequences must be unique within a booking")
        total=sum((item.allocation_pct for item in self.milestones),Decimal("0"))
        if total!=Decimal("100"):
            raise ValueError("Milestone allocations must total 100 percent")
        return self

class MilestoneOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    booking_id:int
    sequence:int
    description:str
    status:MilestoneStatus
    allocation_pct:Decimal
    deliverable_url:str|None
    submission_notes:str|None
    revision_reason:str|None
    submission_count:int
    submitted_at:datetime|None
    approved_at:datetime|None

class MilestoneSubmission(BaseModel):
    deliverable_url:str=Field(min_length=5,max_length=500)
    notes:str|None=Field(default=None,max_length=4000)

class MilestoneRevisionRequest(BaseModel):
    reason:str=Field(min_length=3,max_length=4000)

class LedgerOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    booking_id:int
    milestone_id:int|None
    provider_id:int
    customer_id:int
    transaction_type:str
    amount:Decimal
    commission_amount:Decimal
    payout_amount:Decimal
    created_at:datetime
    status:str

class MilestoneApprovalOut(BaseModel):
    milestone:MilestoneOut
    ledger:LedgerOut
    already_approved:bool

class NotificationOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    notification_type:str
    title:str
    message:str
    booking_id:int|None
    milestone_id:int|None
    created_at:datetime
    read_at:datetime|None

class DashboardSummary(BaseModel):
    role:Role
    total_bookings:int
    pending_bookings:int
    active_bookings:int
    pending_milestone_actions:int
    unread_notifications:int
    simulated_released_total:Decimal

class DisputeCreate(BaseModel):
    reason:str=Field(min_length=5,max_length=4000)

class DisputeDecision(BaseModel):
    decision:str=Field(pattern="^(resume|revision)$")
    resolution:str=Field(min_length=5,max_length=4000)

class DisputeOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int; milestone_id:int; customer_id:int; administrator_id:int|None; reason:str; status:str; created_at:datetime; decided_at:datetime|None; resolution:str|None

class ReviewCreate(BaseModel):
    rating:int=Field(ge=1,le=5)
    comment:str|None=Field(default=None,max_length=4000)

class ReviewOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int; booking_id:int; customer_id:int; provider_id:int; rating:int; comment:str|None; created_at:datetime

class BookingDetailOut(BookingOut):
    milestones:list[MilestoneOut]=[]

class HealthOut(BaseModel):
    status:str; database:str; payment_mode:str

class RegisterRequest(BaseModel):
    email:str=Field(min_length=5,max_length=255)
    password:str=Field(min_length=8,max_length=128)
    role:Role
    first_name:str=Field(min_length=1,max_length=100)
    last_name:str=Field(min_length=1,max_length=100)

class LoginRequest(BaseModel):
    email:str
    password:str

class UserOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    email:str
    role:Role
    is_active:bool

class TokenOut(BaseModel):
    access_token:str
    token_type:str="bearer"
    user:UserOut

class ProviderProfileUpdate(BaseModel):
    first_name:str=Field(min_length=1,max_length=100)
    last_name:str=Field(min_length=1,max_length=100)
    bio:str|None=Field(default=None,max_length=4000)
    portfolio_url:str|None=Field(default=None,max_length=500)

class CredentialCreate(BaseModel):
    credential_type:str=Field(min_length=2,max_length=100)
    document_url:str=Field(min_length=5,max_length=500)

class CredentialOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    provider_id:int
    credential_type:str
    document_url:str
    status:str

class ProviderAdminOut(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id:int
    first_name:str
    last_name:str
    status:str
    published:bool
    bio:str|None
    portfolio_url:str|None
    credentials:list[CredentialOut]=[]

class ProviderDecision(BaseModel):
    decision:str=Field(pattern="^(approve|reject)$")
    reason:str|None=Field(default=None,max_length=1000)
