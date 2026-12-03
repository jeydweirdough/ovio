"""Kinds of business and feature switches (2026-12-04, owner: Ovio for any business, with presets).

nbpl_companies.business_kind: the preset picked at set-up (services/business_kinds.py; "general" when none).
nbpl_companies.features: the switches the company changed itself ({"field_sales": false}); the rest follow its kind.

Companies already here are pharmaceutical (Getmeds and its sister companies), so they start as
"pharma_distribution": every feature they use today stays on. Added in place.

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
    inspector = sa.inspect(op.get_bind())
    columns = {c["name"] for c in inspector.get_columns("nbpl_companies")}
    if "business_kind" not in columns:
        op.add_column("nbpl_companies", sa.Column("business_kind", sa.String(40), nullable=False, server_default="general"))
        op.execute("UPDATE nbpl_companies SET business_kind = 'pharma_distribution'")
    if "features" not in columns:
        op.add_column("nbpl_companies", sa.Column("features", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("nbpl_companies") as batch:
        batch.drop_column("features")
        batch.drop_column("business_kind")
