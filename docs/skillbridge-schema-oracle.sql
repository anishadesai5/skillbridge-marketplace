
CREATE TABLE user_account (
	id INTEGER NOT NULL, 
	email VARCHAR2(255 CHAR) NOT NULL, 
	password_hash VARCHAR2(255 CHAR) NOT NULL, 
	role VARCHAR(8 CHAR) NOT NULL, 
	is_active SMALLINT NOT NULL, 
	PRIMARY KEY (id)
)

;

CREATE TABLE administrator (
	id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	name VARCHAR2(150 CHAR) NOT NULL, 
	admin_role VARCHAR2(50 CHAR) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES user_account (id)
)

;

CREATE TABLE customer (
	id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	first_name VARCHAR2(100 CHAR) NOT NULL, 
	last_name VARCHAR2(100 CHAR) NOT NULL, 
	phone VARCHAR2(30 CHAR), 
	status VARCHAR2(30 CHAR) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES user_account (id)
)

;

CREATE TABLE provider (
	id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	first_name VARCHAR2(100 CHAR) NOT NULL, 
	last_name VARCHAR2(100 CHAR) NOT NULL, 
	status VARCHAR2(30 CHAR) NOT NULL, 
	bio CLOB, 
	portfolio_url VARCHAR2(500 CHAR), 
	baseline_rating NUMERIC(2, 1) NOT NULL, 
	published SMALLINT NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_provider_rating CHECK (baseline_rating >= 0 AND baseline_rating <= 5), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES user_account (id)
)

;

CREATE TABLE admin_audit_log (
	id INTEGER NOT NULL, 
	administrator_id INTEGER NOT NULL, 
	action VARCHAR2(120 CHAR) NOT NULL, 
	target VARCHAR2(160 CHAR) NOT NULL, 
	created_at DATE NOT NULL, 
	outcome VARCHAR2(80 CHAR) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(administrator_id) REFERENCES administrator (id)
)

;

CREATE TABLE commission_rule (
	id INTEGER NOT NULL, 
	administrator_id INTEGER NOT NULL, 
	rate NUMERIC(5, 2) NOT NULL, 
	effective_date DATE NOT NULL, 
	category VARCHAR2(100 CHAR), 
	PRIMARY KEY (id), 
	CONSTRAINT ck_commission_rate CHECK (rate > 0 AND rate < 100), 
	FOREIGN KEY(administrator_id) REFERENCES administrator (id)
)

;

CREATE TABLE credential (
	id INTEGER NOT NULL, 
	provider_id INTEGER NOT NULL, 
	credential_type VARCHAR2(100 CHAR) NOT NULL, 
	document_url VARCHAR2(500 CHAR) NOT NULL, 
	status VARCHAR2(30 CHAR) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(provider_id) REFERENCES provider (id)
)

;

CREATE TABLE provider_availability (
	id INTEGER NOT NULL, 
	provider_id INTEGER NOT NULL, 
	availability_date DATE NOT NULL, 
	available SMALLINT NOT NULL, 
	note VARCHAR2(500 CHAR), 
	updated_at DATE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_provider_availability_date UNIQUE (provider_id, availability_date), 
	FOREIGN KEY(provider_id) REFERENCES provider (id)
)

;

CREATE TABLE service_package (
	id INTEGER NOT NULL, 
	provider_id INTEGER NOT NULL, 
	category VARCHAR2(100 CHAR) NOT NULL, 
	title VARCHAR2(160 CHAR) NOT NULL, 
	description CLOB NOT NULL, 
	price NUMERIC(12, 2) NOT NULL, 
	duration_days INTEGER NOT NULL, 
	active SMALLINT NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_package_price_positive CHECK (price > 0), 
	FOREIGN KEY(provider_id) REFERENCES provider (id)
)

;

CREATE TABLE booking (
	id INTEGER NOT NULL, 
	customer_id INTEGER NOT NULL, 
	package_id INTEGER NOT NULL, 
	status VARCHAR(9 CHAR) NOT NULL, 
	booking_date DATE NOT NULL, 
	payment_held SMALLINT NOT NULL, 
	total NUMERIC(12, 2) NOT NULL, 
	customer_notes CLOB, 
	provider_response_note CLOB, 
	responded_at DATE, 
	created_at DATE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_booking_total_positive CHECK (total > 0), 
	FOREIGN KEY(customer_id) REFERENCES customer (id), 
	FOREIGN KEY(package_id) REFERENCES service_package (id)
)

;

CREATE TABLE booking_ledger_transaction (
	id INTEGER NOT NULL, 
	booking_id INTEGER NOT NULL, 
	transaction_type VARCHAR2(30 CHAR) NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	commission_amount NUMERIC(12, 2) NOT NULL, 
	created_at DATE NOT NULL, 
	status VARCHAR2(30 CHAR) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_booking_ledger_amounts CHECK (amount >= 0 AND commission_amount >= 0 AND commission_amount <= amount), 
	FOREIGN KEY(booking_id) REFERENCES booking (id)
)

;

CREATE TABLE milestone (
	id INTEGER NOT NULL, 
	booking_id INTEGER NOT NULL, 
	sequence INTEGER NOT NULL, 
	description CLOB NOT NULL, 
	status VARCHAR(9 CHAR) NOT NULL, 
	deliverable_url VARCHAR2(500 CHAR), 
	submission_notes CLOB, 
	revision_reason CLOB, 
	submission_count INTEGER NOT NULL, 
	submitted_at DATE, 
	approved_at DATE, 
	allocation_pct NUMERIC(5, 2) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_milestone_booking_sequence UNIQUE (booking_id, sequence), 
	CONSTRAINT ck_milestone_allocation CHECK (allocation_pct > 0 AND allocation_pct <= 100), 
	FOREIGN KEY(booking_id) REFERENCES booking (id)
)

;

CREATE TABLE review (
	id INTEGER NOT NULL, 
	booking_id INTEGER NOT NULL, 
	rating INTEGER NOT NULL, 
	"comment" CLOB, 
	created_at DATE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_review_booking UNIQUE (booking_id), 
	CONSTRAINT ck_review_rating CHECK (rating >= 1 AND rating <= 5), 
	FOREIGN KEY(booking_id) REFERENCES booking (id)
)

;

CREATE TABLE dispute (
	id INTEGER NOT NULL, 
	milestone_id INTEGER NOT NULL, 
	administrator_id INTEGER, 
	reason CLOB NOT NULL, 
	status VARCHAR2(30 CHAR) NOT NULL, 
	created_at DATE NOT NULL, 
	decided_at DATE, 
	resolution CLOB, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_dispute_milestone UNIQUE (milestone_id), 
	FOREIGN KEY(milestone_id) REFERENCES milestone (id), 
	FOREIGN KEY(administrator_id) REFERENCES administrator (id)
)

;

CREATE TABLE ledger_transaction (
	id INTEGER NOT NULL, 
	milestone_id INTEGER NOT NULL, 
	transaction_type VARCHAR2(30 CHAR) NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	commission_amount NUMERIC(12, 2) NOT NULL, 
	created_at DATE NOT NULL, 
	status VARCHAR2(30 CHAR) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_release_amounts CHECK (amount >= 0 AND commission_amount >= 0 AND commission_amount <= amount), 
	CONSTRAINT uq_milestone_transaction_type UNIQUE (milestone_id, transaction_type), 
	FOREIGN KEY(milestone_id) REFERENCES milestone (id)
)

;

CREATE TABLE notification (
	id INTEGER NOT NULL, 
	recipient_user_id INTEGER NOT NULL, 
	notification_type VARCHAR2(50 CHAR) NOT NULL, 
	title VARCHAR2(160 CHAR) NOT NULL, 
	message CLOB NOT NULL, 
	booking_id INTEGER, 
	milestone_id INTEGER, 
	created_at DATE NOT NULL, 
	read_at DATE, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_notification_single_target CHECK (booking_id IS NULL OR milestone_id IS NULL), 
	FOREIGN KEY(recipient_user_id) REFERENCES user_account (id), 
	FOREIGN KEY(booking_id) REFERENCES booking (id), 
	FOREIGN KEY(milestone_id) REFERENCES milestone (id)
)

;
