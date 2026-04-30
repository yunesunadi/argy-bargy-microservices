"""added column to tags table

Revision ID: 5b62899b6708
Revises: 94a82d82a2d9
Create Date: 2026-04-30 15:25:25.477293

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5b62899b6708'
down_revision: Union[str, Sequence[str], None] = '94a82d82a2d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tags",
        sa.Column("user_id", sa.Integer(), nullable=False, server_default=sa.text("1"))
    )
    op.alter_column("tags", "user_id", server_default=None)


def downgrade() -> None:
    op.drop_column("tags", "user_id")
