"""unique votes and bookmarks per user

Revision ID: a351169f596d
Revises: ca8db2e835e9
Create Date: 2026-11-29 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a351169f596d'
down_revision: Union[str, Sequence[str], None] = 'ca8db2e835e9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Remove existing duplicates, keeping the oldest row of each group.
    op.execute("""
        DELETE FROM votes v
        USING votes older
        WHERE v.entity = older.entity
          AND v.entity_id = older.entity_id
          AND v.user_id = older.user_id
          AND v.id > older.id
    """)
    op.execute("""
        DELETE FROM bookmarks b
        USING bookmarks older
        WHERE b.question_id = older.question_id
          AND b.user_id = older.user_id
          AND b.id > older.id
    """)

    op.create_unique_constraint('uq_votes_entity_entity_id_user_id', 'votes', ['entity', 'entity_id', 'user_id'])
    op.create_unique_constraint('uq_bookmarks_question_id_user_id', 'bookmarks', ['question_id', 'user_id'])


def downgrade() -> None:
    op.drop_constraint('uq_bookmarks_question_id_user_id', 'bookmarks', type_='unique')
    op.drop_constraint('uq_votes_entity_entity_id_user_id', 'votes', type_='unique')
