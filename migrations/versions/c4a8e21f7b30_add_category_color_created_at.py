"""Add category color and created_at.

Revision ID: c4a8e21f7b30
Revises: b7e2c1a4d6f9
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4a8e21f7b30"
down_revision: Union[str, Sequence[str], None] = "b7e2c1a4d6f9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "categories",
        sa.Column(
            "color",
            sa.String(length=7),
            nullable=False,
            server_default=sa.text("'#7a6249'"),
        ),
    )
    op.add_column(
        "categories",
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )


def downgrade() -> None:
    op.drop_column("categories", "created_at")
    op.drop_column("categories", "color")
