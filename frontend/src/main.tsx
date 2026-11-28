import React, { FormEvent, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type User = { id: number; email: string; role: "customer" | "provider" | "administrator" };
type Package = { id: number; provider_id: number; category: string; title: string; description: string; price: string; duration_days: number; commission_rate: string; estimated_commission: string; estimated_provider_payout: string };
type Provider = { id: number; first_name: string; last_name: string; bio?: string; portfolio_url?: string; rating: string; packages: Package[] };
type Listing = { package_id: number; provider_id: number; provider_name: string; provider_rating: string; category: string; title: string; description: string; price: string; duration_days: number; commission_rate: string; estimated_commission: string; estimated_provider_payout: string };
type Review = { id: number; booking_id: number; provider_id: number; rating: number; comment?: string; created_at: string };
type Booking = { id: number; provider_id: number; package_id: number; status: string; booking_date: string; total: string; customer_notes?: string; provider_response_note?: string; responded_at?: string };
type Availability = { id: number; provider_id: number; availability_date: string; available: boolean; note?: string };
type Milestone = { id: number; booking_id: number; sequence: number; description: string; status: string; allocation_pct: string; deliverable_url?: string; submission_notes?: string; revision_reason?: string; submission_count: number };
type BookingDetail = Booking & { milestones: Milestone[] };
type Notification = { id: number; notification_type: string; title: string; message: string; booking_id?: number; milestone_id?: number; created_at: string; read_at?: string };
type Dashboard = { role: User["role"]; total_bookings: number; pending_bookings: number; active_bookings: number; pending_milestone_actions: number; unread_notifications: number; simulated_released_total: string };

const apiBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

function App() {
  const [token, setToken] = useState(localStorage.getItem("skillbridge_token") || "");
  const [user, setUser] = useState<User | null>(null);
  const [listings, setListings] = useState<Listing[]>([]);
  const [selected, setSelected] = useState<Provider | null>(null);
  const [providerReviews, setProviderReviews] = useState<Review[]>([]);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [providerBookings, setProviderBookings] = useState<Booking[]>([]);
  const [availability, setAvailability] = useState<Availability[]>([]);
  const [selectedBooking, setSelectedBooking] = useState<BookingDetail | null>(null);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [message, setMessage] = useState("Loading available services…");
  const [bookingMessage, setBookingMessage] = useState("");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authError, setAuthError] = useState("");

  async function loadListings(params = "") {
    setMessage("Searching available services…");
    try {
      const response = await fetch(`${apiBase}/services${params}`);
      if (!response.ok) throw new Error((await response.json()).detail || "Search failed");
      const data = await response.json();
      setListings(data); setMessage(data.length ? "" : "No services match those filters.");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Start the API to view services."); }
  }

  async function loadBookings(activeToken = token) {
    if (!activeToken) return;
    const response = await fetch(`${apiBase}/customers/me/bookings`, { headers: { Authorization: `Bearer ${activeToken}` } });
    if (response.ok) setBookings(await response.json());
  }

  async function loadProviderWorkspace(activeToken = token) {
    if (!activeToken) return;
    const headers = { Authorization: `Bearer ${activeToken}` };
    const [bookingResponse, availabilityResponse] = await Promise.all([
      fetch(`${apiBase}/providers/me/bookings`, { headers }),
      fetch(`${apiBase}/providers/me/availability`, { headers }),
    ]);
    if (bookingResponse.ok) setProviderBookings(await bookingResponse.json());
    if (availabilityResponse.ok) setAvailability(await availabilityResponse.json());
  }

  async function loadPortal(activeToken = token) {
    if (!activeToken) return;
    const headers = { Authorization: `Bearer ${activeToken}` };
    const [dashboardResponse, notificationResponse] = await Promise.all([
      fetch(`${apiBase}/dashboard`, { headers }),
      fetch(`${apiBase}/notifications`, { headers }),
    ]);
    if (dashboardResponse.ok) setDashboard(await dashboardResponse.json());
    if (notificationResponse.ok) setNotifications(await notificationResponse.json());
  }

  useEffect(() => { loadListings(); }, []);
  useEffect(() => {
    if (!token) { setUser(null); setBookings([]); setProviderBookings([]); setAvailability([]); setDashboard(null); setNotifications([]); return; }
    fetch(`${apiBase}/auth/me`, { headers: { Authorization: `Bearer ${token}` } })
      .then((response) => response.ok ? response.json() : Promise.reject())
      .then((currentUser) => { setUser(currentUser); loadPortal(token); if (currentUser.role === "customer") loadBookings(token); if (currentUser.role === "provider") loadProviderWorkspace(token); })
      .catch(() => { localStorage.removeItem("skillbridge_token"); setToken(""); });
  }, [token]);

  async function submitAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setAuthError("");
    const data = new FormData(event.currentTarget);
    const payload: Record<string, string> = { email: String(data.get("email")), password: String(data.get("password")) };
    if (authMode === "register") Object.assign(payload, { role: String(data.get("role")), first_name: String(data.get("first_name")), last_name: String(data.get("last_name")) });
    const response = await fetch(`${apiBase}/auth/${authMode}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    if (!response.ok) { const body = await response.json(); setAuthError(body.detail || "Request failed"); return; }
    const body = await response.json(); localStorage.setItem("skillbridge_token", body.access_token); setToken(body.access_token); setUser(body.user);
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget); const params = new URLSearchParams();
    for (const key of ["q", "category", "min_price", "max_price", "min_rating"]) { const value = String(data.get(key) || "").trim(); if (value) params.set(key, value); }
    loadListings(params.size ? `?${params}` : "");
  }

  async function viewProvider(providerId: number) {
    const [providerResponse, reviewResponse] = await Promise.all([fetch(`${apiBase}/providers/${providerId}`), fetch(`${apiBase}/providers/${providerId}/reviews`)]);
    if (providerResponse.ok) { setSelected(await providerResponse.json()); setProviderReviews(reviewResponse.ok ? await reviewResponse.json() : []); setBookingMessage(""); setTimeout(() => document.getElementById("provider-detail")?.scrollIntoView({ behavior: "smooth" }), 0); }
  }

  async function submitBooking(event: FormEvent<HTMLFormElement>, packageId: number) {
    event.preventDefault(); setBookingMessage("");
    const data = new FormData(event.currentTarget);
    const response = await fetch(`${apiBase}/bookings`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ package_id: packageId, booking_date: data.get("booking_date"), customer_notes: data.get("customer_notes") || null }) });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Booking request failed."); return; }
    setBookingMessage(`Booking request #${body.id} was saved with Pending status.`); await loadBookings(); await loadPortal();
  }

  async function respondToBooking(bookingId: number, decision: "accept" | "reject") {
    const reason = decision === "reject" ? window.prompt("Why are you rejecting this request?") : "Accepted by provider";
    if (decision === "reject" && !reason) return;
    const response = await fetch(`${apiBase}/providers/me/bookings/${bookingId}/response`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ decision, reason }) });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Unable to update booking."); return; }
    setBookingMessage(`Booking #${bookingId} was ${decision === "accept" ? "accepted" : "rejected"}.`);
    await loadProviderWorkspace(); await loadPortal();
  }

  async function updateAvailability(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBookingMessage("");
    const data = new FormData(event.currentTarget);
    const response = await fetch(`${apiBase}/providers/me/availability`, { method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ availability_date: data.get("availability_date"), available: false, note: data.get("note") || null }) });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Unable to update availability."); return; }
    setBookingMessage(`${body.availability_date} is now blocked.`); event.currentTarget.reset(); await loadProviderWorkspace();
  }

  async function reopenDate(availabilityDate: string) {
    const response = await fetch(`${apiBase}/providers/me/availability`, { method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ availability_date: availabilityDate, available: true, note: "Available" }) });
    if (response.ok) { setBookingMessage(`${availabilityDate} is available again.`); await loadProviderWorkspace(); }
  }

  async function viewBooking(bookingId: number) {
    const response = await fetch(`${apiBase}/bookings/${bookingId}`, { headers: { Authorization: `Bearer ${token}` } });
    if (response.ok) setSelectedBooking(await response.json());
  }

  async function submitMilestone(bookingId: number, milestoneId: number) {
    const deliverableUrl = window.prompt("Deliverable URL");
    if (!deliverableUrl) return;
    const notes = window.prompt("Submission notes (optional)") || null;
    const response = await fetch(`${apiBase}/bookings/${bookingId}/milestones/${milestoneId}/submit`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ deliverable_url: deliverableUrl, notes }) });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Unable to submit milestone."); return; }
    setBookingMessage(`Milestone ${body.sequence} submitted for customer review.`); await viewBooking(bookingId); await loadPortal();
  }

  async function requestRevision(bookingId: number, milestoneId: number) {
    const reason = window.prompt("Describe the required revision");
    if (!reason) return;
    const response = await fetch(`${apiBase}/bookings/${bookingId}/milestones/${milestoneId}/revision`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ reason }) });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Unable to request revision."); return; }
    setBookingMessage("Revision requested from the provider."); await viewBooking(bookingId); await loadPortal();
  }

  async function approveMilestone(bookingId: number, milestoneId: number) {
    const response = await fetch(`${apiBase}/bookings/${bookingId}/milestones/${milestoneId}/approve`, { method: "POST", headers: { Authorization: `Bearer ${token}` } });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Unable to approve milestone."); return; }
    setBookingMessage(`Milestone approved. Simulated payout: $${Number(body.ledger.payout_amount).toFixed(2)}.`); await viewBooking(bookingId); await loadPortal();
  }

  async function openDispute(bookingId: number, milestoneId: number) {
    const reason = window.prompt("Explain why this milestone is disputed");
    if (!reason) return;
    const response = await fetch(`${apiBase}/bookings/${bookingId}/milestones/${milestoneId}/disputes`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ reason }) });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Unable to open dispute."); return; }
    setBookingMessage("Dispute opened. Simulated release is blocked pending an administrator decision."); await viewBooking(bookingId); await loadPortal();
  }

  async function submitReview(bookingId: number) {
    const ratingText = window.prompt("Rating from 1 to 5");
    if (!ratingText) return;
    const rating = Number(ratingText);
    if (!Number.isInteger(rating) || rating < 1 || rating > 5) { setBookingMessage("Rating must be a whole number from 1 to 5."); return; }
    const comment = window.prompt("Review comment (optional)") || null;
    const response = await fetch(`${apiBase}/bookings/${bookingId}/reviews`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ rating, comment }) });
    const body = await response.json();
    if (!response.ok) { setBookingMessage(body.detail || "Unable to submit review."); return; }
    setBookingMessage(`Review saved with ${rating} star${rating === 1 ? "" : "s"}.`); await loadPortal();
  }

  async function markNotificationRead(notificationId: number) {
    const response = await fetch(`${apiBase}/notifications/${notificationId}/read`, { method: "POST", headers: { Authorization: `Bearer ${token}` } });
    if (response.ok) await loadPortal();
  }

  function logout() { localStorage.removeItem("skillbridge_token"); setToken(""); setUser(null); setSelected(null); }

  return (
    <main>
      <header><span className="eyebrow">SKILLBRIDGE</span><h1>Find trusted independent expertise.</h1><p>Search approved providers, compare fixed-price services, and submit a booking request in one place.</p>{user && <div className="session"><span>{user.email} · {user.role}</span><button type="button" onClick={logout}>Sign out</button></div>}</header>
      {!user && <section className="auth"><div className="auth-card"><h2>{authMode === "login" ? "Sign in" : "Create account"}</h2><form onSubmit={submitAuth}>{authMode === "register" && <><div className="row"><input name="first_name" placeholder="First name" required/><input name="last_name" placeholder="Last name" required/></div><select name="role" defaultValue="customer"><option value="customer">Customer</option><option value="provider">Provider</option></select></>}<input name="email" type="email" placeholder="Email" required/><input name="password" type="password" placeholder="Password" minLength={8} required/><button type="submit">{authMode === "login" ? "Sign in" : "Register"}</button></form>{authError && <p className="error">{authError}</p>}<button className="link" type="button" onClick={() => setAuthMode(authMode === "login" ? "register" : "login")}>{authMode === "login" ? "Create an account" : "Already have an account"}</button></div></section>}
      {user && <section className="role-banner"><strong>{user.role === "customer" ? "Customer marketplace" : user.role === "provider" ? "Provider workspace" : "Administrator workspace"}</strong><span>{user.role === "customer" ? "Search approved services and request a booking below." : "Use the API dashboard for role-specific management functions."}</span></section>}
      {user && dashboard && <section className="dashboard"><div className="section-title"><h2>{user.role === "provider" ? "Provider dashboard" : user.role === "customer" ? "Customer dashboard" : "Platform dashboard"}</h2><span>{dashboard.unread_notifications} unread notification(s)</span></div><div className="metric-grid"><div><strong>{dashboard.total_bookings}</strong><span>Total bookings</span></div><div><strong>{dashboard.pending_bookings}</strong><span>Pending</span></div><div><strong>{dashboard.active_bookings}</strong><span>Active</span></div><div><strong>{dashboard.pending_milestone_actions}</strong><span>Milestone actions</span></div><div><strong>${Number(dashboard.simulated_released_total).toFixed(2)}</strong><span>{user.role === "provider" ? "Simulated payout" : "Simulated released"}</span></div></div><div className="section-title notification-title"><h3>Notifications</h3><span>Newest first</span></div>{notifications.length === 0 ? <p className="notice">No notifications yet.</p> : <div className="notification-list">{notifications.slice(0, 8).map((item) => <div className={item.read_at ? "notification read" : "notification"} key={item.id}><div><strong>{item.title}</strong><p>{item.message}</p><small>{new Date(item.created_at).toLocaleString()}</small></div>{!item.read_at && <button type="button" onClick={() => markNotificationRead(item.id)}>Mark read</button>}</div>)}</div>}</section>}
      <section aria-label="Service marketplace">
        <div className="section-title"><h2>Search services</h2><span>Only approved providers and active packages appear.</span></div>
        <form className="filters" onSubmit={search}><input name="q" placeholder="Keyword or provider"/><select name="category" defaultValue=""><option value="">All categories</option><option>Design</option><option>Career</option></select><input name="min_price" type="number" min="0" step="1" placeholder="Min price"/><input name="max_price" type="number" min="0" step="1" placeholder="Max price"/><select name="min_rating" defaultValue=""><option value="">Any rating</option><option value="4">4+ stars</option><option value="4.5">4.5+ stars</option></select><button type="submit">Search</button></form>
        {message && <p className="notice">{message}</p>}
        <div className="grid">{listings.map((item) => <article key={item.package_id}><div className="avatar">{item.provider_name.split(" ").map((name) => name[0]).join("")}</div><div><span className="tag">{item.category}</span><h3>{item.title}</h3><p>{item.description}</p><p className="provider">{item.provider_name} · ★ {item.provider_rating}</p><p className="commission">Prospective {item.commission_rate}% commission: ${Number(item.estimated_commission).toFixed(2)} · Provider payout: ${Number(item.estimated_provider_payout).toFixed(2)}</p></div><footer><strong>${Number(item.price).toFixed(2)}</strong><span>{item.duration_days} days</span><button type="button" onClick={() => viewProvider(item.provider_id)}>View provider</button></footer></article>)}</div>
      </section>
      {selected && <section id="provider-detail" className="detail"><div className="section-title"><div><span className="tag">APPROVED PROVIDER</span><h2>{selected.first_name} {selected.last_name}</h2></div><button className="secondary" type="button" onClick={() => setSelected(null)}>Close</button></div><p>{selected.bio}</p><p>★ {selected.rating} rating</p><div className="packages">{selected.packages.map((pkg) => <div className="package" key={pkg.id}><div><h3>{pkg.title}</h3><p>{pkg.description}</p><strong>${Number(pkg.price).toFixed(2)} · {pkg.duration_days} days</strong><p className="commission">Prospective commission: {pkg.commission_rate}% (${Number(pkg.estimated_commission).toFixed(2)})<br/>Estimated provider payout: ${Number(pkg.estimated_provider_payout).toFixed(2)}</p></div>{user?.role === "customer" ? <form className="booking-form" onSubmit={(event) => submitBooking(event, pkg.id)}><label>Requested date<input name="booking_date" type="date" min={new Date().toISOString().slice(0,10)} required/></label><label>Notes<textarea name="customer_notes" maxLength={2000} placeholder="Describe what you need (optional)"/></label><button type="submit">Request booking</button></form> : <p className="notice">Sign in as a customer to request this service.</p>}</div>)}</div><div className="review-list"><h3>Customer reviews</h3>{providerReviews.length === 0 ? <p className="notice">No completed-booking reviews yet.</p> : providerReviews.map((review) => <blockquote key={review.id}><strong>{"★".repeat(review.rating)}{"☆".repeat(5-review.rating)}</strong><p>{review.comment || "Rating submitted without a comment."}</p><small>{new Date(review.created_at).toLocaleDateString()}</small></blockquote>)}</div>{bookingMessage && <p className={bookingMessage.includes("saved") ? "success" : "error"}>{bookingMessage}</p>}</section>}
      {user?.role === "customer" && <section><div className="section-title"><h2>My bookings</h2><span>Saved booking requests</span></div>{bookingMessage && <p className="success">{bookingMessage}</p>}{bookings.length === 0 ? <p className="notice">No booking requests yet.</p> : <div className="booking-list">{bookings.map((booking) => <div className="booking-row" key={booking.id}><strong>Request #{booking.id}</strong><span>{booking.booking_date}</span><span>${Number(booking.total).toFixed(2)}</span><span className="status">{booking.status}</span><div className="response-actions"><button type="button" onClick={() => viewBooking(booking.id)}>Milestones</button>{booking.status === "Completed" && <button className="secondary" type="button" onClick={() => submitReview(booking.id)}>Review</button>}</div></div>)}</div>}</section>}
      {user?.role === "provider" && <section className="provider-workspace"><div className="section-title"><div><span className="tag">PROVIDER WORKSPACE</span><h2>Booking requests and availability</h2></div><span>Respond to customers and prevent scheduling conflicts.</span></div>{bookingMessage && <p className="success">{bookingMessage}</p>}<div className="workspace-grid"><div><h3>Booking requests</h3>{providerBookings.length === 0 ? <p className="notice">No booking requests yet.</p> : <div className="provider-bookings">{providerBookings.map((booking) => <div className="provider-booking" key={booking.id}><div><strong>Request #{booking.id}</strong><p>{booking.booking_date} · ${Number(booking.total).toFixed(2)}</p>{booking.customer_notes && <p>{booking.customer_notes}</p>}{booking.provider_response_note && <p className="response-note">Response: {booking.provider_response_note}</p>}</div><div className="response-actions"><span className="status">{booking.status}</span>{booking.status === "Pending" && <><button type="button" onClick={() => respondToBooking(booking.id, "accept")}>Accept</button><button className="danger" type="button" onClick={() => respondToBooking(booking.id, "reject")}>Reject</button></>}<button className="secondary" type="button" onClick={() => viewBooking(booking.id)}>Milestones</button></div></div>)}</div>}</div><div className="availability-panel"><h3>Blocked dates</h3><form className="availability-form" onSubmit={updateAvailability}><label>Date<input name="availability_date" type="date" min={new Date().toISOString().slice(0,10)} required/></label><label>Reason<input name="note" maxLength={500} placeholder="Optional note"/></label><button type="submit">Block date</button></form>{availability.filter((item) => !item.available).length === 0 ? <p className="notice">No upcoming dates are blocked.</p> : <div className="availability-list">{availability.filter((item) => !item.available).map((item) => <div key={item.id}><span><strong>{item.availability_date}</strong>{item.note ? ` · ${item.note}` : ""}</span><button className="secondary" type="button" onClick={() => reopenDate(item.availability_date)}>Make available</button></div>)}</div>}</div></div></section>}
      {selectedBooking && <section className="detail"><div className="section-title"><div><span className="tag">BOOKING #{selectedBooking.id}</span><h2>Milestone review</h2></div><button className="secondary" type="button" onClick={() => setSelectedBooking(null)}>Close</button></div>{bookingMessage && <p className="success">{bookingMessage}</p>}{selectedBooking.milestones.length === 0 ? <p className="notice">No milestones have been created yet.</p> : <div className="packages">{selectedBooking.milestones.map((milestone) => <div className="package" key={milestone.id}><div><h3>{milestone.sequence}. {milestone.description}</h3><p><span className="status">{milestone.status}</span> · {milestone.allocation_pct}% · {milestone.submission_count} submission(s)</p>{milestone.deliverable_url && <p><a href={milestone.deliverable_url} target="_blank" rel="noreferrer">Open submitted work</a></p>}{milestone.submission_notes && <p>Provider notes: {milestone.submission_notes}</p>}{milestone.revision_reason && <p className="response-note">Revision request: {milestone.revision_reason}</p>}</div><div className="response-actions">{user?.role === "provider" && ["Pending", "RevisionReq"].includes(milestone.status) && <button type="button" onClick={() => submitMilestone(selectedBooking.id, milestone.id)}>{milestone.status === "RevisionReq" ? "Resubmit work" : "Submit work"}</button>}{user?.role === "customer" && milestone.status === "Submitted" && <><button type="button" onClick={() => approveMilestone(selectedBooking.id, milestone.id)}>Approve</button><button className="secondary" type="button" onClick={() => requestRevision(selectedBooking.id, milestone.id)}>Request revision</button><button className="danger" type="button" onClick={() => openDispute(selectedBooking.id, milestone.id)}>Dispute</button></>}</div></div>)}</div>}</section>}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<React.StrictMode><App /></React.StrictMode>);
