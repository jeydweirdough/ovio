"""The service kinds (2026-12-04, owner: finish them): hotel rooms and stays, students and enrollments, projects with
time and bills, and loans. New tables only.

Revision ID: 0090
Revises: 0089
"""
import sqlalchemy as sa
from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None


def billed() -> list:
    return [sa.Column("number", sa.String(30), nullable=False, unique=True), sa.Column("customer_name", sa.String(160), nullable=False),
            sa.Column("phone", sa.String(40)), sa.Column("lines", sa.JSON(), nullable=False), sa.Column("total_centavos", sa.Integer(), nullable=False),
            sa.Column("payments", sa.JSON(), nullable=False), sa.Column("paid_centavos", sa.Integer(), nullable=False),
            sa.Column("created_by", sa.String(120), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False)]


def upgrade() -> None:
    have = set(sa.inspect(op.get_bind()).get_table_names())
    ident = lambda: sa.Column("id", sa.String(36), primary_key=True)  # noqa: E731
    if "nbcm_rooms" not in have:
        op.create_table("nbcm_rooms", ident(), sa.Column("name", sa.String(60), nullable=False, unique=True), sa.Column("room_type", sa.String(60), nullable=False),
                        sa.Column("rate_centavos", sa.Integer(), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False))
    if "nbcm_stays" not in have:
        op.create_table("nbcm_stays", ident(), *billed(), sa.Column("room_id", sa.String(36), sa.ForeignKey("nbcm_rooms.id"), nullable=False, index=True),
                        sa.Column("arrives_on", sa.Date(), nullable=False, index=True), sa.Column("leaves_on", sa.Date(), nullable=False, index=True),
                        sa.Column("guests", sa.Integer(), nullable=False), sa.Column("status", sa.String(12), nullable=False),
                        sa.CheckConstraint("status IN ('booked', 'checked_in', 'checked_out', 'cancelled')", name="stay_status"))
    if "nbcm_students" not in have:
        op.create_table("nbcm_students", ident(), sa.Column("number", sa.String(30), nullable=False, unique=True), sa.Column("name", sa.String(160), nullable=False, index=True),
                        sa.Column("level", sa.String(60)), sa.Column("guardian", sa.String(160)), sa.Column("phone", sa.String(40)), sa.Column("email", sa.String(160)),
                        sa.Column("is_active", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    if "nbcm_enrollments" not in have:
        op.create_table("nbcm_enrollments", ident(), *billed(), sa.Column("student_id", sa.String(36), sa.ForeignKey("nbcm_students.id"), nullable=False, index=True),
                        sa.Column("term", sa.String(40), nullable=False), sa.Column("program", sa.String(120), nullable=False), sa.Column("status", sa.String(10), nullable=False),
                        sa.CheckConstraint("status IN ('enrolled', 'withdrawn')", name="enrollment_status"),
                        sa.UniqueConstraint("student_id", "term", "program", name="enrollment_once"))
    if "nbcm_projects" not in have:
        op.create_table("nbcm_projects", ident(), sa.Column("number", sa.String(30), nullable=False, unique=True),
                        sa.Column("company_id", sa.String(36), sa.ForeignKey("nbcm_companies.id", ondelete="SET NULL"), index=True),
                        sa.Column("client_name", sa.String(160), nullable=False), sa.Column("name", sa.String(160), nullable=False),
                        sa.Column("billing", sa.String(10), nullable=False), sa.Column("rate_centavos", sa.Integer(), nullable=False),
                        sa.Column("status", sa.String(10), nullable=False), sa.Column("created_by", sa.String(120), nullable=False),
                        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                        sa.CheckConstraint("billing IN ('hourly', 'retainer', 'fixed')", name="project_billing"),
                        sa.CheckConstraint("status IN ('active', 'done')", name="project_status"))
    if "nbcm_time_entries" not in have:
        op.create_table("nbcm_time_entries", ident(), sa.Column("project_id", sa.String(36), sa.ForeignKey("nbcm_projects.id", ondelete="CASCADE"), nullable=False, index=True),
                        sa.Column("user_id", sa.String(36), sa.ForeignKey("nbcm_users.id", ondelete="SET NULL"), index=True), sa.Column("person", sa.String(120), nullable=False),
                        sa.Column("worked_on", sa.Date(), nullable=False, index=True), sa.Column("minutes", sa.Integer(), nullable=False),
                        sa.Column("note", sa.String(300)), sa.Column("bill_id", sa.String(36), index=True))
    if "nbcm_project_bills" not in have:
        op.create_table("nbcm_project_bills", ident(), *billed(), sa.Column("project_id", sa.String(36), sa.ForeignKey("nbcm_projects.id"), nullable=False, index=True),
                        sa.Column("billed_on", sa.Date(), nullable=False))
    if "nbcm_loans" not in have:
        op.create_table("nbcm_loans", ident(), sa.Column("number", sa.String(30), nullable=False, unique=True),
                        sa.Column("company_id", sa.String(36), sa.ForeignKey("nbcm_companies.id", ondelete="SET NULL"), index=True),
                        sa.Column("borrower", sa.String(160), nullable=False, index=True), sa.Column("phone", sa.String(40)),
                        *[sa.Column(c, sa.Integer(), nullable=False) for c in ("principal_centavos", "monthly_rate_bp", "term_months", "paid_principal_centavos", "paid_interest_centavos")],
                        sa.Column("method", sa.String(12), nullable=False), sa.Column("status", sa.String(10), nullable=False),
                        sa.Column("released_on", sa.Date()), sa.Column("release_method", sa.String(10)),
                        sa.Column("schedule", sa.JSON(), nullable=False), sa.Column("payments", sa.JSON(), nullable=False),
                        sa.Column("created_by", sa.String(120), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                        sa.CheckConstraint("method IN ('flat', 'diminishing')", name="loan_method"),
                        sa.CheckConstraint("status IN ('applied', 'released', 'closed', 'cancelled')", name="loan_status"))


def downgrade() -> None:
    for t in ("nbcm_loans", "nbcm_project_bills", "nbcm_time_entries", "nbcm_projects", "nbcm_enrollments", "nbcm_students", "nbcm_stays", "nbcm_rooms"):
        op.drop_table(t)
