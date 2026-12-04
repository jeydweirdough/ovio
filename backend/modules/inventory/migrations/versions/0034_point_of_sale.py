"""The counter (point of sale) for shops (2026-12-04, owner: finish the Retail store kind).

nbin_pos_shifts: a cashier's drawer from opening to closing. nbin_pos_sales and nbin_pos_sale_lines: each sale at the
counter, paid on the spot. New tables only.

Revision ID: 0034
Revises: 0033
"""
import sqlalchemy as sa
from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "nbin_pos_shifts" not in tables:
        op.create_table(
            "nbin_pos_shifts",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("number", sa.String(30), nullable=False, unique=True),
            sa.Column("warehouse_id", sa.String(36), sa.ForeignKey("nbin_warehouses.id"), nullable=False, index=True),
            sa.Column("status", sa.String(10), nullable=False),
            sa.Column("opened_by_id", sa.String(36)),
            sa.Column("opened_by", sa.String(120), nullable=False),
            sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("opening_cash", sa.Integer(), nullable=False),
            sa.Column("closed_by", sa.String(120)),
            sa.Column("closed_at", sa.DateTime(timezone=True)),
            sa.Column("expected_cash", sa.Integer()),
            sa.Column("counted_cash", sa.Integer()),
            sa.Column("note", sa.String(300)),
            sa.CheckConstraint("status IN ('open', 'closed')", name="pos_shift_status"),
        )
    if "nbin_pos_sales" not in tables:
        op.create_table(
            "nbin_pos_sales",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("number", sa.String(30), nullable=False, unique=True),
            sa.Column("client_id", sa.String(36)),
            sa.Column("shift_id", sa.String(36), sa.ForeignKey("nbin_pos_shifts.id"), nullable=False, index=True),
            sa.Column("warehouse_id", sa.String(36), sa.ForeignKey("nbin_warehouses.id"), nullable=False, index=True),
            sa.Column("sold_at", sa.DateTime(timezone=True), nullable=False, index=True),
            sa.Column("cashier_id", sa.String(36)),
            sa.Column("cashier", sa.String(120), nullable=False),
            sa.Column("customer_name", sa.String(160)),
            sa.Column("customer_tin", sa.String(20)),
            *[sa.Column(c, sa.Integer(), nullable=False) for c in ("gross_centavos", "discount_centavos", "vat_centavos", "total_centavos",
                                                                    "cost_centavos", "tendered_centavos", "change_centavos")],
            sa.Column("payment_method", sa.String(10), nullable=False),
            sa.Column("payment_ref", sa.String(60)),
            sa.Column("status", sa.String(10), nullable=False),
            sa.Column("void_reason", sa.String(300)),
            sa.Column("voided_by", sa.String(120)),
            sa.Column("voided_at", sa.DateTime(timezone=True)),
            sa.CheckConstraint("status IN ('completed', 'voided')", name="pos_sale_status"),
            sa.CheckConstraint("payment_method IN ('cash', 'card', 'ewallet')", name="pos_sale_payment"),
        )
    if "nbin_pos_sale_lines" not in tables:
        op.create_table(
            "nbin_pos_sale_lines",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("sale_id", sa.String(36), sa.ForeignKey("nbin_pos_sales.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("position", sa.Integer(), nullable=False),
            sa.Column("product_id", sa.String(36), sa.ForeignKey("nbin_products.id"), nullable=False),
            sa.Column("sku", sa.String(40), nullable=False),
            sa.Column("name", sa.String(160), nullable=False),
            *[sa.Column(c, sa.Integer(), nullable=False) for c in ("quantity", "unit_price", "discount_centavos", "tax_rate_bp",
                                                                    "vat_centavos", "total_centavos", "unit_cost")],
        )


def downgrade() -> None:
    op.drop_table("nbin_pos_sale_lines")
    op.drop_table("nbin_pos_sales")
    op.drop_table("nbin_pos_shifts")
