"""added columns

Revision ID: a515b61bd72e
Revises: 3f971496252c
Create Date: 2026-04-29 19:22:42.141970

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a515b61bd72e'
down_revision: Union[str, Sequence[str], None] = '3f971496252c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("answers", sa.Column("author_id", sa.Integer(), nullable=False, server_default=sa.text("1")))
    op.add_column("answers", sa.Column("question_id", sa.Integer(), nullable=False, server_default=sa.text("1")))
    op.alter_column("answers", "question_id", server_default=None)
    op.alter_column("answers", "author_id", server_default=None)


def downgrade() -> None:
    op.drop_column("answers", "question_id")
    op.drop_column("answers", "author_id")
