from sqlalchemy import Column, Integer, ForeignKey, Text, String, Enum, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.sqltypes import TIMESTAMP

from .database import Base
from .enums import EntityType, VoteType


class Bookmark(Base):
  __tablename__ = "bookmarks"
  __table_args__ = (UniqueConstraint("question_id", "user_id", name="uq_bookmarks_question_id_user_id"),)

  id = Column(Integer, primary_key=True, nullable=False)
  question_id = Column(Integer, nullable=False)
  user_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))

class Comment(Base):
  __tablename__ = "comments"

  id = Column(Integer, primary_key=True, nullable=False)
  body = Column(Text, nullable=False)
  entity = Column(Enum(EntityType, name='entity_type'), nullable=False)
  entity_id = Column(Integer, nullable=False)
  author_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))

class Vote(Base):
  __tablename__ = "votes"
  __table_args__ = (UniqueConstraint("entity", "entity_id", "user_id", name="uq_votes_entity_entity_id_user_id"),)

  id = Column(Integer, primary_key=True, nullable=False)
  entity = Column(Enum(EntityType, name='entity_type'), nullable=False)
  entity_id = Column(Integer, nullable=False)
  type = Column(Enum(VoteType, name='vote_type'), nullable=False)
  user_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))
