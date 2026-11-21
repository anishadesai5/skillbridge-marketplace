"""Add dispute ownership, decisions, and completed-booking reviews.

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-20
"""

from alembic import op
import sqlalchemy as sa

revision="0006"
down_revision="0005"
branch_labels=None
depends_on=None

def upgrade()->None:
    op.add_column("dispute",sa.Column("customer_id",sa.Integer(),sa.ForeignKey("customer.id"),nullable=True))
    op.add_column("dispute",sa.Column("decided_at",sa.DateTime(),nullable=True))
    op.create_unique_constraint("uq_dispute_milestone","dispute",["milestone_id"])
    op.create_table("review",
        sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("booking_id",sa.Integer(),sa.ForeignKey("booking.id"),nullable=False),
        sa.Column("customer_id",sa.Integer(),sa.ForeignKey("customer.id"),nullable=False),
        sa.Column("provider_id",sa.Integer(),sa.ForeignKey("provider.id"),nullable=False),
        sa.Column("rating",sa.Integer(),nullable=False),
        sa.Column("comment",sa.Text(),nullable=True),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.UniqueConstraint("booking_id",name="uq_review_booking"),
        sa.CheckConstraint("rating >= 1 AND rating <= 5",name="ck_review_rating"),
    )

def downgrade()->None:
    op.drop_table("review")
    op.drop_constraint("uq_dispute_milestone","dispute",type_="unique")
    op.drop_column("dispute","decided_at")
    op.drop_column("dispute","customer_id")
