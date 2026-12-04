"""No "2MG sales" field (2026-12-04, owner: "Remove all those 2MG data").

Deletes the customer form field x_2mg_sales and its value on every customer; the trade profile now ranks
customers on what the company itself billed them. In place.

Revision ID: 0088
Revises: 0087
"""
import json

import sqlalchemy as sa
from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None

KEY = "x_2mg_sales"


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "nbcm_form_fields" in tables:
        bind.execute(sa.text("DELETE FROM nbcm_form_fields WHERE entity = 'company' AND key = :key"), {"key": KEY})
    if "nbcm_companies" in tables:
        for cid, extra in bind.execute(sa.text("SELECT id, extra FROM nbcm_companies WHERE extra IS NOT NULL")).all():
            values = json.loads(extra) if isinstance(extra, str) else extra
            if isinstance(values, dict) and KEY in values:
                values.pop(KEY)
                bind.execute(sa.text("UPDATE nbcm_companies SET extra = :extra WHERE id = :id"), {"extra": json.dumps(values), "id": cid})


def downgrade() -> None:
    pass  # nothing to put back: the field can be added again under Settings → Forms
