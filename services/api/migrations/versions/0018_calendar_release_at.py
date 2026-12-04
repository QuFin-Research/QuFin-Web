"""economic calendar: the release moment in UTC, the publisher's zone and where the hour came from

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-04 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0018"
down_revision: str | Sequence[str] | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("fact_economic_calendar") as batch:
        batch.add_column(sa.Column("release_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("time_zone", sa.String(length=40), nullable=True))
        batch.add_column(sa.Column("time_source", sa.String(length=120), nullable=True))
        batch.create_index("ix_calendar_release_at", ["release_at"])


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("fact_economic_calendar") as batch:
        batch.drop_index("ix_calendar_release_at")
        batch.drop_column("time_source")
        batch.drop_column("time_zone")
        batch.drop_column("release_at")
