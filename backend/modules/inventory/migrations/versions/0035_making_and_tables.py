"""Making things and table orders (2026-12-04, owner: finish Manufacturing and Food and beverage): bills of materials
(also a kitchen's recipes), production orders, and a restaurant's table orders. New tables only.

Revision ID: 0035
Revises: 0034
"""
import sqlalchemy as sa
from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    have = set(sa.inspect(op.get_bind()).get_table_names())
    if "nbin_boms" not in have:
        op.create_table("nbin_boms", sa.Column("id", sa.String(36), primary_key=True),
                        sa.Column("product_id", sa.String(36), sa.ForeignKey("nbin_products.id"), nullable=False, index=True),
                        sa.Column("kind", sa.String(12), nullable=False), sa.Column("makes", sa.Integer(), nullable=False),
                        sa.Column("is_active", sa.Boolean(), nullable=False), sa.Column("note", sa.String(300)),
                        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                        sa.CheckConstraint("kind IN ('production', 'recipe')", name="bom_kind"))
    if "nbin_bom_lines" not in have:
        op.create_table("nbin_bom_lines", sa.Column("id", sa.String(36), primary_key=True),
                        sa.Column("bom_id", sa.String(36), sa.ForeignKey("nbin_boms.id", ondelete="CASCADE"), nullable=False, index=True),
                        sa.Column("position", sa.Integer(), nullable=False), sa.Column("component_id", sa.String(36), sa.ForeignKey("nbin_products.id"), nullable=False),
                        sa.Column("quantity", sa.Integer(), nullable=False))
    if "nbin_production_orders" not in have:
        op.create_table("nbin_production_orders", sa.Column("id", sa.String(36), primary_key=True),
                        sa.Column("number", sa.String(30), nullable=False, unique=True),
                        sa.Column("bom_id", sa.String(36), sa.ForeignKey("nbin_boms.id"), nullable=False, index=True),
                        sa.Column("product_id", sa.String(36), sa.ForeignKey("nbin_products.id"), nullable=False, index=True),
                        sa.Column("warehouse_id", sa.String(36), sa.ForeignKey("nbin_warehouses.id"), nullable=False, index=True),
                        sa.Column("quantity", sa.Integer(), nullable=False), sa.Column("status", sa.String(10), nullable=False),
                        sa.Column("planned_on", sa.Date()), sa.Column("cost_centavos", sa.Integer(), nullable=False),
                        sa.Column("created_by", sa.String(120), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
                        sa.Column("done_by", sa.String(120)), sa.Column("done_at", sa.DateTime(timezone=True)), sa.Column("note", sa.String(300)),
                        sa.CheckConstraint("status IN ('draft', 'done', 'cancelled')", name="production_status"))
    if "nbin_pos_tabs" not in have:
        op.create_table("nbin_pos_tabs", sa.Column("id", sa.String(36), primary_key=True),
                        sa.Column("shift_id", sa.String(36), sa.ForeignKey("nbin_pos_shifts.id"), nullable=False, index=True),
                        sa.Column("table_name", sa.String(40), nullable=False), sa.Column("guests", sa.Integer(), nullable=False),
                        sa.Column("status", sa.String(10), nullable=False), sa.Column("lines", sa.JSON(), nullable=False),
                        sa.Column("sale_id", sa.String(36)), sa.Column("opened_by", sa.String(120), nullable=False),
                        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
                        sa.CheckConstraint("status IN ('open', 'paid', 'cancelled')", name="pos_tab_status"))


def downgrade() -> None:
    for t in ("nbin_pos_tabs", "nbin_production_orders", "nbin_bom_lines", "nbin_boms"):
        op.drop_table(t)
