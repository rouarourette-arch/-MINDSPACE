"""Add task completed_at timestamp.

Revision ID: b7e2c1a4d6f9
Revises: 3832b3a71dd9
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7e2c1a4d6f9"
down_revision: Union[str, Sequence[str], None] = "3832b3a71dd9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("completed_at", sa.DateTime(), nullable=True))
    op.execute(
        sa.text(
            "UPDATE tasks SET completed_at = updated_at "
            "WHERE status = 'Completed' AND completed_at IS NULL"
        )
    )


def downgrade() -> None:
    op.drop_column("tasks", "completed_at")
