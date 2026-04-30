from sqlalchemy import Column, Integer, ForeignKey, Text, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.sqltypes import TIMESTAMP

from .database import Base

class Bookmark(Base):
  __tablename__ = "bookmarks"

  id = Column(Integer, primary_key=True, nullable=False)
  question_id = Column(Integer, nullable=False)
  user_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))

class Comment(Base):
  __tablename__ = "comments"

  id = Column(Integer, primary_key=True, nullable=False)
  body = Column(Text, nullable=False)
  entity = Column(String, nullable=False)
  entity_id = Column(Integer, nullable=False)
  author_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))
