"""Service work (2026-12-04, owner: finish the service kinds): appointments and job orders. New tables only.

Revision ID: 0089
Revises: 0088
"""
import sqlalchemy as sa
from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "nbcm_appointments" not in tables:
        op.create_table(
            "nbcm_appointments",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("number", sa.String(30), nullable=False, unique=True),
            sa.Column("company_id", sa.String(36), sa.ForeignKey("nbcm_companies.id", ondelete="SET NULL"), index=True),
            sa.Column("customer_name", sa.String(160), nullable=False),
            sa.Column("phone", sa.String(40)),
            sa.Column("service", sa.String(200), nullable=False),
            sa.Column("with_id", sa.String(36), sa.ForeignKey("nbcm_users.id", ondelete="SET NULL"), index=True),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False, index=True),
            sa.Column("minutes", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(10), nullable=False),
            sa.Column("notes", sa.String(500)),
            sa.Column("job_id", sa.String(36)),
            sa.Column("created_by", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("status IN ('booked', 'arrived', 'done', 'no_show', 'cancelled')", name="appointment_status"),
        )
    if "nbcm_job_orders" not in tables:
        op.create_table(
            "nbcm_job_orders",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("number", sa.String(30), nullable=False, unique=True),
            sa.Column("company_id", sa.String(36), sa.ForeignKey("nbcm_companies.id", ondelete="SET NULL"), index=True),
            sa.Column("customer_name", sa.String(160), nullable=False),
            sa.Column("phone", sa.String(40)),
            sa.Column("subject", sa.String(200), nullable=False),
            sa.Column("problem", sa.String(1000)),
            sa.Column("status", sa.String(12), nullable=False),
            sa.Column("assigned_id", sa.String(36), sa.ForeignKey("nbcm_users.id", ondelete="SET NULL"), index=True),
            sa.Column("promised_on", sa.Date()),
            sa.Column("lines", sa.JSON(), nullable=False),
            sa.Column("total_centavos", sa.Integer(), nullable=False),
            sa.Column("payments", sa.JSON(), nullable=False),
            sa.Column("paid_centavos", sa.Integer(), nullable=False),
            sa.Column("appointment_id", sa.String(36)),
            sa.Column("released_at", sa.DateTime(timezone=True)),
            sa.Column("created_by", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("status IN ('received', 'in_progress', 'ready', 'released', 'cancelled')", name="job_order_status"),
        )


def downgrade() -> None:
    op.drop_table("nbcm_job_orders")
    op.drop_table("nbcm_appointments")
