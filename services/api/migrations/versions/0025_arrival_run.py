"""arrivals.run: the refresh run that brought a figure

Revision ID: 0025
Revises: 0024
Create Date: 2027-01-01 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0025"
down_revision: str | Sequence[str] | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("arrivals", sa.Column("run", sa.String(36), nullable=True))
    op.create_index("ix_arrivals_run", "arrivals", ["run"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_arrivals_run", "arrivals")
    op.drop_column("arrivals", "run")
