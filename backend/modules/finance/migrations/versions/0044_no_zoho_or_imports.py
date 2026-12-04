"""No Zoho and no 2MG history imports (2026-12-04, owner: "Remove all those 2MG data").

Drops the Zoho link's tables (connection, runtime, saved source documents and runs, deliveries and their
events and links) and the import tables made for 2MG's Zoho and Oojeema history (matching, rules, runs,
records, links, imported expenses and their lines). Bills, vouchers, invoices and journal entries stay; the
journal entries of imported expenses stay in the books. Bills' and vouchers' zoho_ref/oojeema_ref stay as
plain reference text. In place.

Revision ID: 0044
Revises: 0043
"""
import sqlalchemy as sa
from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None

# Children before the tables they point at.
GONE = (
    "nbfi_zoho_delivery_events", "nbfi_zoho_links", "nbfi_zoho_deliveries", "nbfi_zoho_connections", "nbfi_zoho_runtime",
    "nbfi_zoho_source_documents", "nbfi_zoho_source_runs",
    "nbfi_import_links", "nbfi_imported_expense_lines", "nbfi_imported_expenses", "nbfi_import_records",
    "nbfi_import_rules", "nbfi_import_matches", "nbfi_import_runs",
)


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    for table in GONE:
        if table in tables:
            op.drop_table(table)


def downgrade() -> None:
    raise RuntimeError("Zoho and the 2MG history imports were removed on purpose (0044); restore from a backup to go back.")
