"""added users table

Revision ID: dd243757d29d
Revises: 
Create Date: 2026-04-27 22:29:31.204006

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'dd243757d29d'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'users', 
        sa.Column('id', sa.Integer(), nullable=False, primary_key=True),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=False, unique=True),
        sa.Column('password', sa.String(), nullable=False),
        sa.Column('location', sa.String(), nullable=True),
        sa.Column('position', sa.String(), nullable=True),
        sa.Column('about_me', sa.Text(), nullable=True),
        sa.Column('website', sa.String(), nullable=True),
        sa.Column('x', sa.String(), nullable=True),
        sa.Column('github', sa.String(), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=False, server_default=sa.text('NOW()')),
    )
    pass


def downgrade() -> None:
    op.drop_table('users')
    pass
