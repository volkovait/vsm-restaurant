"""Initial tables

Revision ID: 0b0e5546f5b3
Revises: 5ad79c711b2f
Create Date: 2026-01-23 03:10:39.568017

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '0b0e5546f5b3'
down_revision: Union[str, Sequence[str], None] = '5ad79c711b2f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
