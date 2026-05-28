"""added author_id column

Revision ID: 94a82d82a2d9
Revises: 2f332ea44211
Create Date: 2026-04-28 18:45:55.223943

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '94a82d82a2d9'
down_revision: Union[str, Sequence[str], None] = '2f332ea44211'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "questions", 
        sa.Column("author_id", sa.Integer(), nullable=False, server_default=sa.text("1"))
    )
    op.alter_column("questions", "author_id", server_default=None)


def downgrade() -> None:
    op.drop_column("questions", "author_id")
