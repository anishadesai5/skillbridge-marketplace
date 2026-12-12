"""Normalize ownership and derived financial and review fields."""

from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    checks = {
        "booking provider": """
            SELECT b.id FROM booking b JOIN service_package p ON p.id=b.package_id
            WHERE b.provider_id<>p.provider_id
        """,
        "review participants": """
            SELECT r.id FROM review r JOIN booking b ON b.id=r.booking_id
            WHERE r.provider_id<>b.provider_id OR r.customer_id<>b.customer_id
        """,
        "dispute customer": """
            SELECT d.id FROM dispute d JOIN milestone m ON m.id=d.milestone_id
            JOIN booking b ON b.id=m.booking_id WHERE d.customer_id<>b.customer_id
        """,
        "ledger ownership": """
            SELECT l.id FROM ledger_transaction l JOIN booking b ON b.id=l.booking_id
            LEFT JOIN milestone m ON m.id=l.milestone_id
            WHERE l.provider_id<>b.provider_id OR l.customer_id<>b.customer_id
                OR (l.milestone_id IS NOT NULL AND m.booking_id<>b.id)
        """,
        "notification booking": """
            SELECT n.id FROM notification n JOIN milestone m ON m.id=n.milestone_id
            WHERE n.booking_id<>m.booking_id
        """,
    }
    for label, query in checks.items():
        if bind.execute(sa.text(query)).first() is not None:
            raise RuntimeError(f"Resolve inconsistent {label} references before upgrading")

    op.create_table(
        "booking_ledger_transaction",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("booking_id", sa.Integer(), sa.ForeignKey("booking.id"), nullable=False),
        sa.Column("transaction_type", sa.String(30), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("commission_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.CheckConstraint(
            "amount >= 0 AND commission_amount >= 0 AND commission_amount <= amount",
            name="ck_booking_ledger_amounts",
        ),
    )
    op.execute("""
        INSERT INTO booking_ledger_transaction
            (id, booking_id, transaction_type, amount, commission_amount, created_at, status)
        SELECT id, booking_id, transaction_type, amount, commission_amount, created_at, status
        FROM ledger_transaction WHERE milestone_id IS NULL
    """)
    if bind.dialect.name == "postgresql":
        op.execute("""
            SELECT setval(pg_get_serial_sequence('booking_ledger_transaction', 'id'),
                COALESCE(MAX(id), 1), MAX(id) IS NOT NULL)
            FROM booking_ledger_transaction
        """)
    op.execute("DELETE FROM ledger_transaction WHERE milestone_id IS NULL")
    op.drop_constraint("ck_ledger_reconciles", "ledger_transaction", type_="check")
    op.drop_constraint("ck_ledger_nonnegative", "ledger_transaction", type_="check")
    op.create_check_constraint(
        "ck_release_amounts", "ledger_transaction",
        "amount >= 0 AND commission_amount >= 0 AND commission_amount <= amount",
    )
    op.alter_column("ledger_transaction", "milestone_id", existing_type=sa.Integer(), nullable=False)
    for column in ("booking_id", "provider_id", "customer_id", "payout_amount"):
        op.drop_column("ledger_transaction", column)
    op.drop_column("booking", "provider_id")
    op.drop_column("review", "provider_id")
    op.drop_column("review", "customer_id")
    op.drop_column("dispute", "customer_id")
    op.execute("UPDATE notification SET booking_id=NULL WHERE milestone_id IS NOT NULL")
    op.create_check_constraint(
        "ck_notification_single_target", "notification", "booking_id IS NULL OR milestone_id IS NULL"
    )
    op.alter_column("provider", "rating", new_column_name="baseline_rating", existing_type=sa.Numeric(2, 1))
    op.execute("""
        UPDATE provider SET baseline_rating=0 WHERE EXISTS (
            SELECT 1 FROM review r JOIN booking b ON b.id=r.booking_id
            JOIN service_package p ON p.id=b.package_id WHERE p.provider_id=provider.id
        )
    """)


def downgrade() -> None:
    raise NotImplementedError("Restore a pre-0007 backup to return to the redundant schema")

