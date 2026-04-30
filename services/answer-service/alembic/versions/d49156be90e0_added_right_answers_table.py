"""added right_answers table

Revision ID: d49156be90e0
Revises: a515b61bd72e
Create Date: 2026-04-30 14:32:08.989368

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd49156be90e0'
down_revision: Union[str, Sequence[str], None] = 'a515b61bd72e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'right_answers', 
        sa.Column('id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('answer_id', sa.Integer(), nullable=False, unique=True),
        sa.ForeignKeyConstraint(['answer_id'], ['answers.id'], ondelete='CASCADE'),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('NOW()')),
    )


def downgrade() -> None:
    op.drop_table('right_answers')
