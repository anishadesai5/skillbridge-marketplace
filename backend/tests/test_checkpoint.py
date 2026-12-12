from datetime import date, timedelta


def create_test_booking(client,customer_headers):
    package_id=client.get("/services").json()[0]["package_id"]
    response=client.post("/bookings",headers=customer_headers,json={"package_id":package_id,"booking_date":str(date.today()+timedelta(days=3)),"customer_notes":"Checkpoint booking"})
    assert response.status_code==201
    return response.json()


def create_active_booking_with_milestone(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    milestones=client.put(f"/bookings/{booking['id']}/milestones",headers=provider_headers,json={"milestones":[{"sequence":1,"description":"Complete service","allocation_pct":"100.00"}]})
    assert milestones.status_code==200
    assert client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Confirmed"}).status_code==200
    assert client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Active"}).status_code==200
    return booking,milestones.json()[0]


def test_health_confirms_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected", "payment_mode": "simulated"}


def test_customer_can_discover_published_provider(client):
    response = client.get("/providers", params={"category": "Design"})
    assert response.status_code == 200
    providers = response.json()
    assert providers[0]["first_name"] == "Maya"
    assert providers[0]["packages"][0]["title"] == "UX Review"


def test_customer_can_create_booking_with_simulated_payment_hold(client,customer_headers):
    providers = client.get("/providers").json()
    package_id = providers[0]["packages"][0]["id"]
    response = client.post(
        "/bookings",
        json={
            "package_id": package_id,
            "booking_date": str(date.today() + timedelta(days=3)),
            "customer_notes": "Please focus on keyboard navigation.",
        },headers=customer_headers,
    )
    assert response.status_code == 201
    assert response.json()["payment_held"] is True
    assert response.json()["status"] == "Pending"
    assert response.json()["total"] == "450.00"
    assert response.json()["customer_notes"] == "Please focus on keyboard navigation."


def test_booking_rejects_past_date(client,customer_headers):
    providers = client.get("/providers").json()
    response = client.post(
        "/bookings",
        json={
            "package_id": providers[0]["packages"][0]["id"],
            "booking_date": str(date.today() - timedelta(days=1)),
        },headers=customer_headers,
    )
    assert response.status_code == 422
    assert "past" in response.json()["detail"]


def test_customer_registration_returns_token(client):
    response=client.post("/auth/register",json={"email":"new.customer@example.test","password":"Customer456!","role":"customer","first_name":"New","last_name":"Customer"})
    assert response.status_code==201
    assert response.json()["user"]["role"]=="customer"
    assert response.json()["access_token"]


def test_login_rejects_bad_password(client):
    response=client.post("/auth/login",json={"email":"customer@example.test","password":"wrong-password"})
    assert response.status_code==401


def test_provider_cannot_access_admin_route(client,provider_headers):
    response=client.get("/admin/providers/pending",headers=provider_headers)
    assert response.status_code==403


def test_admin_can_approve_pending_provider(client,admin_headers):
    registration=client.post("/auth/register",json={"email":"pending.provider@example.test","password":"Provider456!","role":"provider","first_name":"Pending","last_name":"Provider"})
    provider_token=registration.json()["access_token"]
    profile=client.get("/providers/me",headers={"Authorization":f"Bearer {provider_token}"}).json()
    client.post("/providers/me/credentials",headers={"Authorization":f"Bearer {provider_token}"},json={"credential_type":"Certificate","document_url":"https://example.test/certificate"})
    response=client.post(f"/admin/providers/{profile['id']}/decision",headers=admin_headers,json={"decision":"approve"})
    assert response.status_code==200
    assert response.json()["published"] is True
    assert response.json()["status"]=="Approved"


def test_service_search_supports_keyword_price_and_rating_filters(client):
    response=client.get("/services",params={"q":"accessibility","category":"Design","min_price":"400","max_price":"500","min_rating":"4.5"})
    assert response.status_code==200
    assert len(response.json())==1
    assert response.json()[0]["title"]=="UX Review"


def test_service_search_rejects_reversed_price_range(client):
    response=client.get("/services",params={"min_price":"500","max_price":"100"})
    assert response.status_code==422
    assert "Minimum price" in response.json()["detail"]


def test_unapproved_provider_is_excluded_from_search(client):
    from app.models import Provider, Role, ServicePackage, UserAccount
    from app.security import hash_password
    from conftest import TestingSession
    with TestingSession() as db:
        user=UserAccount(email="hidden@example.test",password_hash=hash_password("Provider123!"),role=Role.PROVIDER)
        db.add(user);db.flush()
        provider=Provider(user_id=user.id,first_name="Hidden",last_name="Provider",status="Pending",published=False,baseline_rating=5)
        db.add(provider);db.flush()
        db.add(ServicePackage(provider_id=provider.id,category="Design",title="Hidden service",description="Must not be public",price=10,duration_days=1))
        db.commit()
    response=client.get("/services",params={"q":"Hidden"})
    assert response.status_code==200
    assert response.json()==[]


def test_provider_detail_returns_only_public_active_packages(client):
    provider=client.get("/providers").json()[0]
    response=client.get(f"/providers/{provider['id']}")
    assert response.status_code==200
    assert response.json()["first_name"]=="Maya"
    assert all(package["title"]!="Inactive" for package in response.json()["packages"])


def test_missing_provider_detail_returns_404(client):
    assert client.get("/providers/99999").status_code==404


def test_customer_can_retrieve_persisted_booking(client,customer_headers):
    package_id=client.get("/services").json()[0]["package_id"]
    created=client.post("/bookings",headers=customer_headers,json={"package_id":package_id,"booking_date":str(date.today()+timedelta(days=2)),"customer_notes":"Morning preferred"})
    response=client.get("/customers/me/bookings",headers=customer_headers)
    assert response.status_code==200
    assert response.json()[0]["id"]==created.json()["id"]
    assert response.json()[0]["status"]=="Pending"


def test_provider_cannot_create_or_view_customer_bookings(client,provider_headers):
    package_id=client.get("/services").json()[0]["package_id"]
    payload={"package_id":package_id,"booking_date":str(date.today()+timedelta(days=2))}
    assert client.post("/bookings",headers=provider_headers,json=payload).status_code==403
    assert client.get("/customers/me/bookings",headers=provider_headers).status_code==403


def test_provider_can_confirm_pending_booking(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    response=client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Confirmed"})
    assert response.status_code==200
    assert response.json()["status"]=="Confirmed"


def test_booking_rejects_skipped_status_transition(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    response=client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Active"})
    assert response.status_code==422
    assert "Invalid transition" in response.json()["detail"]


def test_customer_can_cancel_but_cannot_confirm_booking(client,customer_headers):
    booking=create_test_booking(client,customer_headers)
    forbidden=client.patch(f"/bookings/{booking['id']}/status",headers=customer_headers,json={"status":"Confirmed"})
    assert forbidden.status_code==403
    cancelled=client.patch(f"/bookings/{booking['id']}/status",headers=customer_headers,json={"status":"Cancelled"})
    assert cancelled.status_code==200
    assert cancelled.json()["status"]=="Cancelled"


def test_provider_can_persist_milestones_totaling_100(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    response=client.put(f"/bookings/{booking['id']}/milestones",headers=provider_headers,json={"milestones":[
        {"sequence":1,"description":"Research and requirements","allocation_pct":"40.00"},
        {"sequence":2,"description":"Final delivery","allocation_pct":"60.00"},
    ]})
    assert response.status_code==200
    assert [item["sequence"] for item in response.json()]==[1,2]
    assert sum(float(item["allocation_pct"]) for item in response.json())==100
    detail=client.get(f"/bookings/{booking['id']}",headers=customer_headers)
    assert len(detail.json()["milestones"])==2


def test_milestone_batch_rejects_invalid_allocation_total(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    response=client.put(f"/bookings/{booking['id']}/milestones",headers=provider_headers,json={"milestones":[
        {"sequence":1,"description":"First delivery","allocation_pct":"40.00"},
        {"sequence":2,"description":"Second delivery","allocation_pct":"50.00"},
    ]})
    assert response.status_code==422
    detail=client.get(f"/bookings/{booking['id']}",headers=customer_headers)
    assert detail.json()["milestones"]==[]


def test_milestone_batch_rejects_duplicate_sequences(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    response=client.put(f"/bookings/{booking['id']}/milestones",headers=provider_headers,json={"milestones":[
        {"sequence":1,"description":"First delivery","allocation_pct":"50.00"},
        {"sequence":1,"description":"Second delivery","allocation_pct":"50.00"},
    ]})
    assert response.status_code==422
    assert "unique" in str(response.json()).lower()


def test_booking_requires_valid_milestones_before_work_starts(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Confirmed"})
    response=client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Active"})
    assert response.status_code==422
    assert "needs milestones" in response.json()["detail"]


def test_booking_can_start_with_valid_milestones(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    milestones={"milestones":[{"sequence":1,"description":"Complete service","allocation_pct":"100.00"}]}
    assert client.put(f"/bookings/{booking['id']}/milestones",headers=provider_headers,json=milestones).status_code==200
    assert client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Confirmed"}).status_code==200
    response=client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Active"})
    assert response.status_code==200
    assert response.json()["status"]=="Active"


def test_booking_requires_all_milestones_approved_before_completion(client,customer_headers,provider_headers):
    from app.models import Milestone, MilestoneStatus
    from conftest import TestingSession

    booking=create_test_booking(client,customer_headers)
    milestones={"milestones":[{"sequence":1,"description":"Complete service","allocation_pct":"100.00"}]}
    client.put(f"/bookings/{booking['id']}/milestones",headers=provider_headers,json=milestones)
    client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Confirmed"})
    client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Active"})

    blocked=client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Completed"})
    assert blocked.status_code==422
    assert "approved" in blocked.json()["detail"].lower()

    with TestingSession() as db:
        milestone=db.query(Milestone).filter(Milestone.booking_id==booking["id"]).one()
        milestone.status=MilestoneStatus.APPROVED
        db.commit()

    completed=client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Completed"})
    assert completed.status_code==200
    assert completed.json()["status"]=="Completed"


def test_provider_can_block_date_and_customer_sees_conflict(client,customer_headers,provider_headers):
    blocked_date=date.today()+timedelta(days=8)
    update=client.put("/providers/me/availability",headers=provider_headers,json={"availability_date":str(blocked_date),"available":False,"note":"Conference"})
    assert update.status_code==200
    assert update.json()["available"] is False
    calendar=client.get("/providers/me/availability",headers=provider_headers)
    assert calendar.status_code==200
    assert calendar.json()[0]["note"]=="Conference"

    package_id=client.get("/services").json()[0]["package_id"]
    response=client.post("/bookings",headers=customer_headers,json={"package_id":package_id,"booking_date":str(blocked_date)})
    assert response.status_code==422
    assert "unavailable" in response.json()["detail"].lower()


def test_booking_rejects_provider_date_conflict(client,customer_headers):
    package_id=client.get("/services").json()[0]["package_id"]
    booking_date=date.today()+timedelta(days=9)
    payload={"package_id":package_id,"booking_date":str(booking_date)}
    assert client.post("/bookings",headers=customer_headers,json=payload).status_code==201
    conflict=client.post("/bookings",headers=customer_headers,json=payload)
    assert conflict.status_code==422
    assert "already has a booking" in conflict.json()["detail"]


def test_provider_can_list_and_accept_pending_booking(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    inbox=client.get("/providers/me/bookings",headers=provider_headers)
    assert inbox.status_code==200
    assert inbox.json()[0]["id"]==booking["id"]

    response=client.post(f"/providers/me/bookings/{booking['id']}/response",headers=provider_headers,json={"decision":"accept","reason":"Available for the requested date"})
    assert response.status_code==200
    assert response.json()["status"]=="Confirmed"
    assert response.json()["provider_response_note"]=="Available for the requested date"
    assert response.json()["responded_at"] is not None


def test_provider_can_reject_and_date_becomes_bookable(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    response=client.post(f"/providers/me/bookings/{booking['id']}/response",headers=provider_headers,json={"decision":"reject","reason":"Already committed elsewhere"})
    assert response.status_code==200
    assert response.json()["status"]=="Rejected"
    assert response.json()["provider_response_note"]=="Already committed elsewhere"

    replacement=client.post("/bookings",headers=customer_headers,json={"package_id":booking["package_id"],"booking_date":booking["booking_date"]})
    assert replacement.status_code==201


def test_provider_rejection_requires_reason(client,customer_headers,provider_headers):
    booking=create_test_booking(client,customer_headers)
    response=client.post(f"/providers/me/bookings/{booking['id']}/response",headers=provider_headers,json={"decision":"reject"})
    assert response.status_code==422
    assert "reason" in response.json()["detail"].lower()


def test_other_provider_cannot_respond_to_booking(client,customer_headers):
    booking=create_test_booking(client,customer_headers)
    registration=client.post("/auth/register",json={"email":"other.provider@example.test","password":"Provider456!","role":"provider","first_name":"Other","last_name":"Provider"})
    headers={"Authorization":f"Bearer {registration.json()['access_token']}"}
    response=client.post(f"/providers/me/bookings/{booking['id']}/response",headers=headers,json={"decision":"accept"})
    assert response.status_code==403


def test_provider_submits_customer_requests_revision_and_provider_resubmits(client,customer_headers,provider_headers):
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    submitted=client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/work/v1","notes":"First delivery"})
    assert submitted.status_code==200
    assert submitted.json()["status"]=="Submitted"
    assert submitted.json()["submission_count"]==1

    revision=client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/revision",headers=customer_headers,json={"reason":"Please include the mobile layout"})
    assert revision.status_code==200
    assert revision.json()["status"]=="RevisionReq"
    assert revision.json()["revision_reason"]=="Please include the mobile layout"

    resubmitted=client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/work/v2","notes":"Mobile layout added"})
    assert resubmitted.status_code==200
    assert resubmitted.json()["status"]=="Submitted"
    assert resubmitted.json()["submission_count"]==2
    assert resubmitted.json()["deliverable_url"].endswith("/v2")


def test_customer_approval_is_idempotent_and_ledger_reconciles(client,customer_headers,provider_headers):
    from app.models import LedgerTransaction
    from conftest import TestingSession

    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/final"})
    endpoint=f"/bookings/{booking['id']}/milestones/{milestone['id']}/approve"
    first=client.post(endpoint,headers=customer_headers)
    second=client.post(endpoint,headers=customer_headers)

    assert first.status_code==200
    assert second.status_code==200
    assert first.json()["already_approved"] is False
    assert second.json()["already_approved"] is True
    assert first.json()["ledger"]["id"]==second.json()["ledger"]["id"]
    ledger=first.json()["ledger"]
    assert float(ledger["amount"])==450.00
    assert float(ledger["commission_amount"])==45.00
    assert float(ledger["payout_amount"])==405.00
    assert float(ledger["amount"])-float(ledger["commission_amount"])==float(ledger["payout_amount"])
    with TestingSession() as db:
        assert db.query(LedgerTransaction).filter(LedgerTransaction.milestone_id==milestone["id"]).count()==1


def test_only_assigned_parties_can_submit_or_review_milestone(client,customer_headers,provider_headers):
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    assert client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=customer_headers,json={"deliverable_url":"https://example.test/work"}).status_code==403
    assert client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/revision",headers=provider_headers,json={"reason":"Not allowed"}).status_code==403
    assert client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/approve",headers=provider_headers).status_code==403


def test_workflow_creates_role_specific_notifications(client,customer_headers,provider_headers):
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    provider_feed=client.get("/notifications",headers=provider_headers)
    assert provider_feed.status_code==200
    assert any(item["notification_type"]=="BookingRequested" for item in provider_feed.json())

    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/work"})
    customer_feed=client.get("/notifications",headers=customer_headers)
    assert any(item["notification_type"]=="MilestoneSubmitted" for item in customer_feed.json())

    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/revision",headers=customer_headers,json={"reason":"Please update the layout"})
    provider_feed=client.get("/notifications",headers=provider_headers)
    assert any(item["notification_type"]=="RevisionRequested" for item in provider_feed.json())


def test_notification_can_be_marked_read_only_by_recipient(client,customer_headers,provider_headers):
    create_test_booking(client,customer_headers)
    notification=client.get("/notifications",headers=provider_headers).json()[0]
    assert client.post(f"/notifications/{notification['id']}/read",headers=customer_headers).status_code==403
    marked=client.post(f"/notifications/{notification['id']}/read",headers=provider_headers)
    assert marked.status_code==200
    assert marked.json()["read_at"] is not None
    assert client.get("/notifications",headers=provider_headers,params={"unread_only":True}).json()==[]


def test_dashboards_summarize_actions_notifications_and_simulated_release(client,customer_headers,provider_headers):
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/final"})
    before=client.get("/dashboard",headers=customer_headers)
    assert before.status_code==200
    assert before.json()["pending_milestone_actions"]==1
    assert before.json()["unread_notifications"]>=1

    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/approve",headers=customer_headers)
    customer_dashboard=client.get("/dashboard",headers=customer_headers).json()
    provider_dashboard=client.get("/dashboard",headers=provider_headers).json()
    assert customer_dashboard["pending_milestone_actions"]==0
    assert float(customer_dashboard["simulated_released_total"])==450.00
    assert float(provider_dashboard["simulated_released_total"])==405.00
    assert provider_dashboard["unread_notifications"]>=2


def test_customer_dispute_blocks_approval_and_admin_can_resume_review(client,customer_headers,provider_headers,admin_headers):
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/work"})
    opened=client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/disputes",headers=customer_headers,json={"reason":"The submitted work does not match the agreed scope"})
    assert opened.status_code==201
    assert opened.json()["status"]=="Open"
    blocked=client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/approve",headers=customer_headers)
    assert blocked.status_code==422
    assert "submitted" in blocked.json()["detail"].lower()
    decision=client.post(f"/admin/disputes/{opened.json()['id']}/decision",headers=admin_headers,json={"decision":"resume","resolution":"The submission is within the agreed scope"})
    assert decision.status_code==200
    assert decision.json()["status"]=="Resolved"
    detail=client.get(f"/bookings/{booking['id']}",headers=customer_headers).json()
    assert detail["milestones"][0]["status"]=="Submitted"


def test_admin_can_require_revision_after_dispute(client,customer_headers,provider_headers,admin_headers):
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/work"})
    opened=client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/disputes",headers=customer_headers,json={"reason":"A required deliverable is missing"}).json()
    decision=client.post(f"/admin/disputes/{opened['id']}/decision",headers=admin_headers,json={"decision":"revision","resolution":"Provider must add the missing deliverable"})
    assert decision.status_code==200
    detail=client.get(f"/bookings/{booking['id']}",headers=provider_headers).json()
    assert detail["milestones"][0]["status"]=="RevisionReq"


def test_review_is_limited_to_completed_booking_and_updates_provider_rating(client,customer_headers,provider_headers):
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    early=client.post(f"/bookings/{booking['id']}/reviews",headers=customer_headers,json={"rating":5,"comment":"Too early"})
    assert early.status_code==422
    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/final"})
    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/approve",headers=customer_headers)
    assert client.patch(f"/bookings/{booking['id']}/status",headers=provider_headers,json={"status":"Completed"}).status_code==200
    review=client.post(f"/bookings/{booking['id']}/reviews",headers=customer_headers,json={"rating":5,"comment":"Excellent work"})
    assert review.status_code==201
    assert review.json()["rating"]==5
    duplicate=client.post(f"/bookings/{booking['id']}/reviews",headers=customer_headers,json={"rating":4})
    assert duplicate.status_code==409
    provider=client.get(f"/providers/{booking['provider_id']}").json()
    assert float(provider["rating"])==5.0
    reviews=client.get(f"/providers/{booking['provider_id']}/reviews")
    assert reviews.status_code==200
    assert reviews.json()[0]["comment"]=="Excellent work"


def test_prospective_commission_is_displayed_and_reconciles(client):
    estimate=client.get("/commission/estimate",params={"amount":"450.00","category":"Design"})
    assert estimate.status_code==200
    assert estimate.json()=={"amount":"450.00","category":"Design","commission_rate":"10.00","commission_amount":"45.00","provider_payout":"405.00"}
    listing=client.get("/services").json()[0]
    assert listing["commission_rate"]=="10.00"
    assert listing["estimated_commission"]=="45.00"
    assert listing["estimated_provider_payout"]=="405.00"
    provider=client.get(f"/providers/{listing['provider_id']}").json()
    assert provider["packages"][0]["estimated_provider_payout"]=="405.00"


def test_category_commission_rule_controls_estimate_and_release(client,customer_headers,provider_headers):
    from app.models import CommissionRule
    from conftest import TestingSession
    with TestingSession() as db:
        admin=db.query(CommissionRule).first().administrator_id
        db.add(CommissionRule(administrator_id=admin,rate="12.50",effective_date=date.today(),category="Design"))
        db.commit()
    estimate=client.get("/commission/estimate",params={"amount":"450.00","category":"Design"}).json()
    assert estimate["commission_rate"]=="12.50"
    assert estimate["commission_amount"]=="56.25"
    assert estimate["provider_payout"]=="393.75"
    booking,milestone=create_active_booking_with_milestone(client,customer_headers,provider_headers)
    client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/submit",headers=provider_headers,json={"deliverable_url":"https://example.test/final"})
    ledger=client.post(f"/bookings/{booking['id']}/milestones/{milestone['id']}/approve",headers=customer_headers).json()["ledger"]
    assert ledger["commission_amount"]=="56.25"
    assert ledger["payout_amount"]=="393.75"


def test_commission_estimate_rejects_nonpositive_amount(client):
    assert client.get("/commission/estimate",params={"amount":"0"}).status_code==422
    assert client.get("/commission/estimate",params={"amount":"-1"}).status_code==422


def test_review_route_rejects_provider_and_administrator(client,provider_headers,admin_headers):
    assert client.post("/bookings/1/reviews",headers=provider_headers,json={"rating":5}).status_code==403
    assert client.post("/bookings/1/reviews",headers=admin_headers,json={"rating":5}).status_code==403


def test_other_customer_cannot_open_booking_or_submit_review(client,customer_headers):
    booking=create_test_booking(client,customer_headers)
    registration=client.post("/auth/register",json={"email":"other.customer@example.test","password":"Customer456!","role":"customer","first_name":"Other","last_name":"Customer"})
    headers={"Authorization":f"Bearer {registration.json()['access_token']}"}
    assert client.get(f"/bookings/{booking['id']}",headers=headers).status_code==403
    assert client.post(f"/bookings/{booking['id']}/reviews",headers=headers,json={"rating":5}).status_code==403


def test_non_admin_cannot_list_or_decide_disputes(client,customer_headers,provider_headers):
    assert client.get("/admin/disputes",headers=customer_headers).status_code==403
    assert client.post("/admin/disputes/1/decision",headers=provider_headers,json={"decision":"resume","resolution":"Not permitted"}).status_code==403


def test_missing_invalid_and_expired_tokens_are_rejected(client):
    import jwt
    from datetime import datetime,timezone,timedelta
    from app.config import settings
    assert client.get("/dashboard").status_code==401
    assert client.get("/dashboard",headers={"Authorization":"Bearer invalid-token"}).status_code==401
    expired=jwt.encode({"sub":"1","role":"customer","iat":datetime.now(timezone.utc)-timedelta(hours=2),"exp":datetime.now(timezone.utc)-timedelta(hours=1)},settings.jwt_secret,algorithm="HS256")
    response=client.get("/dashboard",headers={"Authorization":f"Bearer {expired}"})
    assert response.status_code==401
    assert "expired" in response.json()["detail"].lower()
