from datetime import date, datetime
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload
from app.db import get_db
from app.models import Administrator, Booking, BookingStatus, Credential, Customer, Dispute, LedgerTransaction, Milestone, MilestoneStatus, Notification, Provider, ProviderAvailability, Review, Role, ServicePackage, UserAccount
from app.schemas import BookingCreate, BookingDetailOut, BookingOut, BookingTransitionRequest, CommissionEstimateOut, CredentialCreate, CredentialOut, DashboardSummary, DisputeCreate, DisputeDecision, DisputeOut, HealthOut, LoginRequest, MilestoneApprovalOut, MilestoneBatchCreate, MilestoneOut, MilestoneRevisionRequest, MilestoneSubmission, NotificationOut, PackageOut, ProviderAdminOut, ProviderAvailabilityOut, ProviderAvailabilityUpdate, ProviderBookingResponse, ProviderDecision, ProviderOut, ProviderProfileUpdate, RegisterRequest, ReviewCreate, ReviewOut, ServiceListingOut, TokenOut, UserOut
from app.security import create_access_token, get_current_user, hash_password, require_roles, verify_password
from app.services import approve_milestone, commission_estimate, create_booking, create_notification, current_commission_rate, publish_provider, replace_milestones, request_milestone_revision, submit_milestone, transition_booking

app=FastAPI(title="SkillBridge API",version="0.1.0",description="CS 701 prototype. All payment records are simulated.")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173"],allow_credentials=True,allow_methods=["*"],allow_headers=["*"])

@app.get("/health",response_model=HealthOut)
def health(db:Session=Depends(get_db)):
    db.execute(text("select 1"));return {"status":"ok","database":"connected","payment_mode":"simulated"}

def package_output(package:ServicePackage,db:Session)->PackageOut:
    rate,commission,payout=commission_estimate(db,package.price,package.category)
    return PackageOut.model_validate(package).model_copy(update={"commission_rate":rate,"estimated_commission":commission,"estimated_provider_payout":payout})

def public_provider(provider:Provider,db:Session)->ProviderOut:
    return ProviderOut(
        id=provider.id,first_name=provider.first_name,last_name=provider.last_name,
        bio=provider.bio,portfolio_url=provider.portfolio_url,rating=provider.rating,
        packages=[package_output(package,db) for package in provider.packages if package.active],
    )

@app.get("/providers",response_model=list[ProviderOut])
def providers(category:str|None=Query(default=None),db:Session=Depends(get_db)):
    result=db.scalars(select(Provider).where(Provider.published.is_(True),Provider.status=="Approved").options(selectinload(Provider.packages))).unique().all()
    if category:result=[p for p in result if any(x.active and x.category.lower()==category.strip().lower() for x in p.packages)]
    return [public_provider(provider,db) for provider in result]

@app.get("/providers/{provider_id:int}",response_model=ProviderOut)
def provider_detail(provider_id:int,db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.id==provider_id,Provider.published.is_(True),Provider.status=="Approved").options(selectinload(Provider.packages)))
    if not provider:raise HTTPException(404,"Provider not found")
    return public_provider(provider,db)

@app.get("/services",response_model=list[ServiceListingOut])
def services(
    q:str|None=Query(default=None,max_length=100),
    category:str|None=Query(default=None,max_length=100),
    min_price:Decimal|None=Query(default=None,ge=0),
    max_price:Decimal|None=Query(default=None,ge=0),
    min_rating:Decimal|None=Query(default=None,ge=0,le=5),
    db:Session=Depends(get_db),
):
    if min_price is not None and max_price is not None and min_price>max_price:raise HTTPException(422,"Minimum price cannot exceed maximum price")
    statement=select(ServicePackage,Provider).join(Provider,Provider.id==ServicePackage.provider_id).where(ServicePackage.active.is_(True),Provider.published.is_(True),Provider.status=="Approved")
    if category:statement=statement.where(ServicePackage.category.ilike(category.strip()))
    if min_price is not None:statement=statement.where(ServicePackage.price>=min_price)
    if max_price is not None:statement=statement.where(ServicePackage.price<=max_price)
    if min_rating is not None:statement=statement.where(Provider.rating>=min_rating)
    rows=db.execute(statement.order_by(Provider.rating.desc(),ServicePackage.price.asc())).all()
    needle=q.strip().lower() if q else None
    listings=[]
    for package,provider in rows:
        if needle and needle not in f"{package.title} {package.description} {provider.first_name} {provider.last_name}".lower():continue
        rate,commission,payout=commission_estimate(db,package.price,package.category)
        listings.append(ServiceListingOut(package_id=package.id,provider_id=provider.id,provider_name=f"{provider.first_name} {provider.last_name}",provider_rating=provider.rating,category=package.category,title=package.title,description=package.description,price=package.price,duration_days=package.duration_days,commission_rate=rate,estimated_commission=commission,estimated_provider_payout=payout))
    return listings

@app.get("/commission/estimate",response_model=CommissionEstimateOut)
def estimate_commission(amount:Decimal=Query(gt=0),category:str|None=Query(default=None,max_length=100),db:Session=Depends(get_db)):
    rate,commission,payout=commission_estimate(db,amount,category)
    return {"amount":amount,"category":category,"commission_rate":rate,"commission_amount":commission,"provider_payout":payout}

@app.post("/auth/register",response_model=TokenOut,status_code=201)
def register(payload:RegisterRequest,db:Session=Depends(get_db)):
    email=payload.email.strip().lower()
    if payload.role==Role.ADMIN:raise HTTPException(403,"Administrator accounts cannot be self-registered")
    if db.scalar(select(UserAccount.id).where(UserAccount.email==email)):raise HTTPException(409,"Email is already registered")
    user=UserAccount(email=email,password_hash=hash_password(payload.password),role=payload.role)
    db.add(user);db.flush()
    if payload.role==Role.CUSTOMER:
        db.add(Customer(user_id=user.id,first_name=payload.first_name,last_name=payload.last_name))
    else:
        db.add(Provider(user_id=user.id,first_name=payload.first_name,last_name=payload.last_name,status="Pending",published=False))
    db.commit();db.refresh(user)
    return {"access_token":create_access_token(user),"user":user}

@app.post("/auth/login",response_model=TokenOut)
def login(payload:LoginRequest,db:Session=Depends(get_db)):
    user=db.scalar(select(UserAccount).where(UserAccount.email==payload.email.strip().lower()))
    if not user or not verify_password(payload.password,user.password_hash):raise HTTPException(401,"Invalid email or password")
    return {"access_token":create_access_token(user),"user":user}

@app.get("/auth/me",response_model=UserOut)
def me(user:UserAccount=Depends(get_current_user)):return user

@app.get("/providers/me",response_model=ProviderAdminOut)
def provider_me(user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.user_id==user.id).options(selectinload(Provider.credentials)))
    if not provider:raise HTTPException(404,"Provider profile not found")
    return provider

@app.put("/providers/me",response_model=ProviderAdminOut)
def update_provider(payload:ProviderProfileUpdate,user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.user_id==user.id).options(selectinload(Provider.credentials)))
    if not provider:raise HTTPException(404,"Provider profile not found")
    for field,value in payload.model_dump().items():setattr(provider,field,value)
    provider.status="Pending";provider.published=False
    db.commit();db.refresh(provider);return provider

@app.post("/providers/me/credentials",response_model=CredentialOut,status_code=201)
def add_credential(payload:CredentialCreate,user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.user_id==user.id))
    credential=Credential(provider_id=provider.id,credential_type=payload.credential_type,document_url=payload.document_url,status="Pending")
    provider.status="Pending";provider.published=False
    db.add(credential);db.commit();db.refresh(credential);return credential

@app.get("/providers/me/availability",response_model=list[ProviderAvailabilityOut])
def provider_availability(user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.user_id==user.id))
    if not provider:raise HTTPException(404,"Provider profile not found")
    return db.scalars(select(ProviderAvailability).where(ProviderAvailability.provider_id==provider.id,ProviderAvailability.availability_date>=date.today()).order_by(ProviderAvailability.availability_date)).all()

@app.put("/providers/me/availability",response_model=ProviderAvailabilityOut)
def update_provider_availability(payload:ProviderAvailabilityUpdate,user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    if payload.availability_date<date.today():raise HTTPException(422,"Availability date cannot be in the past")
    provider=db.scalar(select(Provider).where(Provider.user_id==user.id))
    if not provider:raise HTTPException(404,"Provider profile not found")
    entry=db.scalar(select(ProviderAvailability).where(ProviderAvailability.provider_id==provider.id,ProviderAvailability.availability_date==payload.availability_date))
    if entry:
        entry.available=payload.available;entry.note=payload.note
    else:
        entry=ProviderAvailability(provider_id=provider.id,availability_date=payload.availability_date,available=payload.available,note=payload.note)
        db.add(entry)
    db.commit();db.refresh(entry);return entry

@app.get("/admin/providers/pending",response_model=list[ProviderAdminOut])
def pending_providers(user:UserAccount=Depends(require_roles(Role.ADMIN)),db:Session=Depends(get_db)):
    return db.scalars(select(Provider).where(Provider.status=="Pending").options(selectinload(Provider.credentials))).unique().all()

@app.post("/admin/providers/{provider_id}/decision",response_model=ProviderAdminOut)
def decide_provider(provider_id:int,payload:ProviderDecision,user:UserAccount=Depends(require_roles(Role.ADMIN)),db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.id==provider_id).options(selectinload(Provider.credentials)))
    if not provider:raise HTTPException(404,"Provider profile not found")
    if payload.decision=="approve":
        for credential in provider.credentials:credential.status="Verified"
        db.flush()
        try:publish_provider(db,provider)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    else:
        provider.status="Rejected";provider.published=False
        for credential in provider.credentials:
            if credential.status=="Pending":credential.status="Rejected"
    db.commit();db.refresh(provider);return provider

@app.post("/bookings",response_model=BookingOut,status_code=201)
def bookings(payload:BookingCreate,user:UserAccount=Depends(require_roles(Role.CUSTOMER)),db:Session=Depends(get_db)):
    customer=db.scalar(select(Customer).where(Customer.user_id==user.id))
    if not customer:raise HTTPException(404,"Customer profile not found")
    package=db.get(ServicePackage,payload.package_id)
    if not package:raise HTTPException(404,"Service package not found")
    try:booking=create_booking(db,customer.id,package,payload.booking_date,payload.customer_notes)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    provider=db.get(Provider,package.provider_id)
    create_notification(db,provider.user_id,"BookingRequested","New booking request",f"Booking #{booking.id} was requested for {booking.booking_date}.",booking_id=booking.id)
    db.commit();db.refresh(booking);return booking

@app.get("/customers/me/bookings",response_model=list[BookingOut])
def customer_bookings(user:UserAccount=Depends(require_roles(Role.CUSTOMER)),db:Session=Depends(get_db)):
    customer=db.scalar(select(Customer).where(Customer.user_id==user.id))
    if not customer:raise HTTPException(404,"Customer profile not found")
    return db.scalars(select(Booking).where(Booking.customer_id==customer.id).order_by(Booking.created_at.desc())).all()

@app.get("/providers/me/bookings",response_model=list[BookingOut])
def provider_bookings(user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.user_id==user.id))
    if not provider:raise HTTPException(404,"Provider profile not found")
    return db.scalars(select(Booking).where(Booking.provider_id==provider.id).order_by(Booking.booking_date,Booking.created_at.desc())).all()

@app.post("/providers/me/bookings/{booking_id}/response",response_model=BookingOut)
def respond_to_booking(booking_id:int,payload:ProviderBookingResponse,user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    provider=db.scalar(select(Provider).where(Provider.user_id==user.id))
    if not provider:raise HTTPException(404,"Provider profile not found")
    booking=db.get(Booking,booking_id)
    if not booking:raise HTTPException(404,"Booking not found")
    if booking.provider_id!=provider.id:raise HTTPException(403,"Account does not have access to this booking")
    if payload.decision=="reject" and not payload.reason:raise HTTPException(422,"A rejection reason is required")
    new_status=BookingStatus.CONFIRMED if payload.decision=="accept" else BookingStatus.REJECTED
    try:transition_booking(booking,new_status)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    booking.provider_response_note=payload.reason
    booking.responded_at=datetime.utcnow()
    customer=db.get(Customer,booking.customer_id)
    response_label="accepted" if payload.decision=="accept" else "rejected"
    create_notification(db,customer.user_id,"BookingResponse",f"Booking {response_label}",f"The provider {response_label} booking #{booking.id}.",booking_id=booking.id)
    db.commit();db.refresh(booking);return booking

def booking_with_milestones(db:Session,booking_id:int)->Booking:
    booking=db.scalar(select(Booking).where(Booking.id==booking_id).options(selectinload(Booking.milestones)))
    if not booking:raise HTTPException(404,"Booking not found")
    return booking

def authorize_booking(user:UserAccount,booking:Booking,db:Session)->None:
    if user.role==Role.ADMIN:return
    if user.role==Role.CUSTOMER:
        customer=db.scalar(select(Customer).where(Customer.user_id==user.id))
        if customer and booking.customer_id==customer.id:return
    if user.role==Role.PROVIDER:
        provider=db.scalar(select(Provider).where(Provider.user_id==user.id))
        if provider and booking.provider_id==provider.id:return
    raise HTTPException(403,"Account does not have access to this booking")

@app.get("/bookings/{booking_id}",response_model=BookingDetailOut)
def booking_detail(booking_id:int,user:UserAccount=Depends(require_roles(Role.CUSTOMER,Role.PROVIDER,Role.ADMIN)),db:Session=Depends(get_db)):
    booking=booking_with_milestones(db,booking_id)
    authorize_booking(user,booking,db)
    return booking

@app.patch("/bookings/{booking_id}/status",response_model=BookingDetailOut)
def update_booking_status(booking_id:int,payload:BookingTransitionRequest,user:UserAccount=Depends(require_roles(Role.CUSTOMER,Role.PROVIDER)),db:Session=Depends(get_db)):
    booking=booking_with_milestones(db,booking_id)
    authorize_booking(user,booking,db)
    provider_targets={BookingStatus.CONFIRMED,BookingStatus.ACTIVE,BookingStatus.COMPLETED,BookingStatus.REJECTED}
    if user.role==Role.PROVIDER and payload.status not in provider_targets:
        raise HTTPException(403,"Providers may confirm, start, or complete their bookings")
    if user.role==Role.CUSTOMER and payload.status!=BookingStatus.CANCELLED:
        raise HTTPException(403,"Customers may only cancel their bookings")
    try:transition_booking(booking,payload.status)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    if user.role==Role.PROVIDER and payload.status in {BookingStatus.CONFIRMED,BookingStatus.REJECTED}:booking.responded_at=datetime.utcnow()
    db.commit();db.refresh(booking);return booking

@app.put("/bookings/{booking_id}/milestones",response_model=list[MilestoneOut])
def put_booking_milestones(booking_id:int,payload:MilestoneBatchCreate,user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    booking=booking_with_milestones(db,booking_id)
    authorize_booking(user,booking,db)
    try:milestones=replace_milestones(db,booking,[item.model_dump() for item in payload.milestones])
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    db.commit()
    for milestone in milestones:db.refresh(milestone)
    return milestones

def milestone_for_booking(db:Session,booking_id:int,milestone_id:int)->tuple[Booking,Milestone]:
    booking=booking_with_milestones(db,booking_id)
    milestone=next((item for item in booking.milestones if item.id==milestone_id),None)
    if not milestone:raise HTTPException(404,"Milestone not found for this booking")
    return booking,milestone

@app.post("/bookings/{booking_id}/milestones/{milestone_id}/submit",response_model=MilestoneOut)
def submit_booking_milestone(booking_id:int,milestone_id:int,payload:MilestoneSubmission,user:UserAccount=Depends(require_roles(Role.PROVIDER)),db:Session=Depends(get_db)):
    booking,milestone=milestone_for_booking(db,booking_id,milestone_id)
    authorize_booking(user,booking,db)
    if booking.status!=BookingStatus.ACTIVE:raise HTTPException(422,"Milestone work can only be submitted for an active booking")
    try:submit_milestone(milestone,payload.deliverable_url,payload.notes)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    customer=db.get(Customer,booking.customer_id)
    create_notification(db,customer.user_id,"MilestoneSubmitted","Milestone ready for review",f"Milestone {milestone.sequence} for booking #{booking.id} was submitted.",booking_id=booking.id,milestone_id=milestone.id)
    db.commit();db.refresh(milestone);return milestone

@app.post("/bookings/{booking_id}/milestones/{milestone_id}/revision",response_model=MilestoneOut)
def revise_booking_milestone(booking_id:int,milestone_id:int,payload:MilestoneRevisionRequest,user:UserAccount=Depends(require_roles(Role.CUSTOMER)),db:Session=Depends(get_db)):
    booking,milestone=milestone_for_booking(db,booking_id,milestone_id)
    authorize_booking(user,booking,db)
    try:request_milestone_revision(milestone,payload.reason)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    provider=db.get(Provider,booking.provider_id)
    create_notification(db,provider.user_id,"RevisionRequested","Milestone revision requested",f"The customer requested changes to milestone {milestone.sequence} for booking #{booking.id}.",booking_id=booking.id,milestone_id=milestone.id)
    db.commit();db.refresh(milestone);return milestone

@app.post("/bookings/{booking_id}/milestones/{milestone_id}/approve",response_model=MilestoneApprovalOut)
def approve_booking_milestone(booking_id:int,milestone_id:int,user:UserAccount=Depends(require_roles(Role.CUSTOMER)),db:Session=Depends(get_db)):
    booking,milestone=milestone_for_booking(db,booking_id,milestone_id)
    authorize_booking(user,booking,db)
    package=db.get(ServicePackage,booking.package_id)
    try:ledger,already_approved=approve_milestone(db,booking,milestone,current_commission_rate(db,package.category))
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    if not already_approved:
        provider=db.get(Provider,booking.provider_id)
        create_notification(db,provider.user_id,"MilestoneApproved","Milestone approved",f"Milestone {milestone.sequence} for booking #{booking.id} was approved. Simulated payout: ${ledger.payout_amount}.",booking_id=booking.id,milestone_id=milestone.id)
    db.commit();db.refresh(milestone);db.refresh(ledger)
    return {"milestone":milestone,"ledger":ledger,"already_approved":already_approved}

@app.get("/notifications",response_model=list[NotificationOut])
def notifications(unread_only:bool=Query(default=False),user:UserAccount=Depends(get_current_user),db:Session=Depends(get_db)):
    statement=select(Notification).where(Notification.recipient_user_id==user.id)
    if unread_only:statement=statement.where(Notification.read_at.is_(None))
    return db.scalars(statement.order_by(Notification.created_at.desc(),Notification.id.desc())).all()

@app.post("/notifications/{notification_id}/read",response_model=NotificationOut)
def mark_notification_read(notification_id:int,user:UserAccount=Depends(get_current_user),db:Session=Depends(get_db)):
    notification=db.get(Notification,notification_id)
    if not notification:raise HTTPException(404,"Notification not found")
    if notification.recipient_user_id!=user.id:raise HTTPException(403,"Account does not have access to this notification")
    if notification.read_at is None:notification.read_at=datetime.utcnow()
    db.commit();db.refresh(notification);return notification

def dashboard_for_user(user:UserAccount,db:Session)->DashboardSummary:
    if user.role==Role.CUSTOMER:
        customer=db.scalar(select(Customer).where(Customer.user_id==user.id))
        bookings=db.scalars(select(Booking).where(Booking.customer_id==customer.id).options(selectinload(Booking.milestones))).unique().all()
        pending_actions=sum(1 for booking in bookings for milestone in booking.milestones if milestone.status==MilestoneStatus.SUBMITTED)
        released=sum((transaction.amount for transaction in db.scalars(select(LedgerTransaction).where(LedgerTransaction.customer_id==customer.id)).all()),Decimal("0"))
    elif user.role==Role.PROVIDER:
        provider=db.scalar(select(Provider).where(Provider.user_id==user.id))
        bookings=db.scalars(select(Booking).where(Booking.provider_id==provider.id).options(selectinload(Booking.milestones))).unique().all()
        pending_actions=sum(1 for booking in bookings for milestone in booking.milestones if milestone.status in {MilestoneStatus.PENDING,MilestoneStatus.REVISION})
        released=sum((transaction.payout_amount for transaction in db.scalars(select(LedgerTransaction).where(LedgerTransaction.provider_id==provider.id)).all()),Decimal("0"))
    else:
        bookings=db.scalars(select(Booking).options(selectinload(Booking.milestones))).unique().all()
        pending_actions=0
        released=sum((transaction.amount for transaction in db.scalars(select(LedgerTransaction)).all()),Decimal("0"))
    unread=len(db.scalars(select(Notification).where(Notification.recipient_user_id==user.id,Notification.read_at.is_(None))).all())
    return DashboardSummary(role=user.role,total_bookings=len(bookings),pending_bookings=sum(1 for booking in bookings if booking.status==BookingStatus.PENDING),active_bookings=sum(1 for booking in bookings if booking.status in {BookingStatus.CONFIRMED,BookingStatus.ACTIVE}),pending_milestone_actions=pending_actions,unread_notifications=unread,simulated_released_total=released)

@app.get("/dashboard",response_model=DashboardSummary)
def dashboard(user:UserAccount=Depends(get_current_user),db:Session=Depends(get_db)):
    return dashboard_for_user(user,db)

@app.post("/bookings/{booking_id}/milestones/{milestone_id}/disputes",response_model=DisputeOut,status_code=201)
def create_milestone_dispute(booking_id:int,milestone_id:int,payload:DisputeCreate,user:UserAccount=Depends(require_roles(Role.CUSTOMER)),db:Session=Depends(get_db)):
    booking,milestone=milestone_for_booking(db,booking_id,milestone_id)
    authorize_booking(user,booking,db)
    if milestone.status!=MilestoneStatus.SUBMITTED:raise HTTPException(422,"Only submitted work can be disputed")
    if db.scalar(select(Dispute.id).where(Dispute.milestone_id==milestone.id)):raise HTTPException(409,"A dispute already exists for this milestone")
    customer=db.scalar(select(Customer).where(Customer.user_id==user.id))
    dispute=Dispute(milestone_id=milestone.id,customer_id=customer.id,reason=payload.reason,status="Open")
    milestone.status=MilestoneStatus.DISPUTED
    provider=db.get(Provider,booking.provider_id)
    create_notification(db,provider.user_id,"DisputeOpened","Milestone dispute opened",f"The customer disputed milestone {milestone.sequence} for booking #{booking.id}. Simulated release is blocked.",booking_id=booking.id,milestone_id=milestone.id)
    db.add(dispute);db.commit();db.refresh(dispute);return dispute

@app.get("/admin/disputes",response_model=list[DisputeOut])
def admin_disputes(status:str|None=Query(default=None),user:UserAccount=Depends(require_roles(Role.ADMIN)),db:Session=Depends(get_db)):
    statement=select(Dispute)
    if status:statement=statement.where(Dispute.status==status)
    return db.scalars(statement.order_by(Dispute.created_at.desc())).all()

@app.post("/admin/disputes/{dispute_id}/decision",response_model=DisputeOut)
def decide_dispute(dispute_id:int,payload:DisputeDecision,user:UserAccount=Depends(require_roles(Role.ADMIN)),db:Session=Depends(get_db)):
    dispute=db.get(Dispute,dispute_id)
    if not dispute:raise HTTPException(404,"Dispute not found")
    if dispute.status!="Open":raise HTTPException(409,"Dispute is already resolved")
    milestone=db.get(Milestone,dispute.milestone_id)
    booking=db.get(Booking,milestone.booking_id)
    admin=db.scalar(select(Administrator).where(Administrator.user_id==user.id))
    dispute.administrator_id=admin.id;dispute.resolution=payload.resolution;dispute.decided_at=datetime.utcnow();dispute.status="Resolved"
    milestone.status=MilestoneStatus.SUBMITTED if payload.decision=="resume" else MilestoneStatus.REVISION
    customer=db.get(Customer,booking.customer_id);provider=db.get(Provider,booking.provider_id)
    message=f"The dispute for milestone {milestone.sequence} on booking #{booking.id} was resolved: {payload.resolution}"
    create_notification(db,customer.user_id,"DisputeResolved","Dispute decision recorded",message,booking_id=booking.id,milestone_id=milestone.id)
    create_notification(db,provider.user_id,"DisputeResolved","Dispute decision recorded",message,booking_id=booking.id,milestone_id=milestone.id)
    db.commit();db.refresh(dispute);return dispute

@app.post("/bookings/{booking_id}/reviews",response_model=ReviewOut,status_code=201)
def create_review(booking_id:int,payload:ReviewCreate,user:UserAccount=Depends(require_roles(Role.CUSTOMER)),db:Session=Depends(get_db)):
    booking=db.get(Booking,booking_id)
    if not booking:raise HTTPException(404,"Booking not found")
    authorize_booking(user,booking,db)
    if booking.status!=BookingStatus.COMPLETED:raise HTTPException(422,"A review can only be submitted after booking completion")
    if db.scalar(select(Review.id).where(Review.booking_id==booking.id)):raise HTTPException(409,"This booking already has a review")
    customer=db.scalar(select(Customer).where(Customer.user_id==user.id))
    review=Review(booking_id=booking.id,customer_id=customer.id,provider_id=booking.provider_id,rating=payload.rating,comment=payload.comment)
    db.add(review);db.flush()
    ratings=db.scalars(select(Review.rating).where(Review.provider_id==booking.provider_id)).all()
    provider=db.get(Provider,booking.provider_id)
    provider.rating=(Decimal(sum(ratings))/Decimal(len(ratings))).quantize(Decimal("0.1"))
    create_notification(db,provider.user_id,"ReviewReceived","New customer review",f"Booking #{booking.id} received a {payload.rating}-star review.",booking_id=booking.id)
    db.commit();db.refresh(review);return review

@app.get("/providers/{provider_id:int}/reviews",response_model=list[ReviewOut])
def provider_reviews(provider_id:int,db:Session=Depends(get_db)):
    if not db.get(Provider,provider_id):raise HTTPException(404,"Provider not found")
    return db.scalars(select(Review).where(Review.provider_id==provider_id).order_by(Review.created_at.desc())).all()
