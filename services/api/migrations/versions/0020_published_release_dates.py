"""published release dates: the dates a data supplier's own calendar gives (rule 9)

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-09 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0020"
down_revision: str | Sequence[str] | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "published_release_dates",
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("release_key", sa.String(length=200), nullable=False),
        sa.Column("release_date", sa.Date(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("source", "release_key", "release_date"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("published_release_dates")
