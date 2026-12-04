"""No company review (2026-12-04, owner: "Clean 2MG"): Finance uses its accounts and suppliers as they are.

Drops the review tables made by 0039 (verified-for-2MG marks and 2MG's supplier reconciliation rows; nothing
else points at them) and renames the company key on received purchases and vendor links from '2mg' to
'books' (these books). Accounts, suppliers, bills and entries are untouched. In place.

Revision ID: 0043
Revises: 0042
"""
import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None

REVIEW = ("nbfi_company_scope_reviews", "nbfi_company_review_rows", "nbfi_company_review_batches")


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    for table in REVIEW:
        if table in tables:
            op.drop_table(table)
    for table in ("nbfi_purchase_intakes", "nbfi_purchase_supplier_links"):
        if table in tables:
            op.execute(f"UPDATE {table} SET company = 'books' WHERE company = '2mg'")


def downgrade() -> None:
    raise RuntimeError("The company review was removed on purpose (0043); restore from a backup to go back.")
