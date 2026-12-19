"""coverage declarations, break register and remediation records (rules 41, 42, 43)

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-19 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0021"
down_revision: str | Sequence[str] | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("macro_series") as batch:
        batch.add_column(sa.Column("declared_first", sa.Date(), nullable=True))
        batch.add_column(sa.Column("declared_last", sa.Date(), nullable=True))
        batch.add_column(sa.Column("declared_frequency", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("declaration_date", sa.Date(), nullable=True))
        batch.add_column(sa.Column("declaration_ref", sa.String(length=160), nullable=True))
    op.create_table(
        "series_breaks",
        sa.Column("series_id", sa.String(length=64), nullable=False),
        sa.Column("effective", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("adjustment_factor", sa.Float(), nullable=True),
        sa.Column("adjustment_applied", sa.String(length=16), nullable=False),
        sa.Column("difference", sa.Text(), nullable=False),
        sa.Column("registered_on", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("series_id", "effective"),
    )
    op.create_table(
        "remediation_records",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("series_id", sa.String(length=64), nullable=False),
        sa.Column("done_on", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("periods", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("catalog_version_before", sa.String(length=64), nullable=False),
        sa.Column("catalog_version_after", sa.String(length=64), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", "series_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("remediation_records")
    op.drop_table("series_breaks")
    with op.batch_alter_table("macro_series") as batch:
        for name in (
            "declaration_ref",
            "declaration_date",
            "declared_frequency",
            "declared_last",
            "declared_first",
        ):
            batch.drop_column(name)
