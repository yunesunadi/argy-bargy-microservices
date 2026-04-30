from sqlalchemy import Column, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.sqltypes import TIMESTAMP

from .database import Base


class Question(Base):
  __tablename__ = "questions"

  id = Column(Integer, primary_key=True, nullable=False)
  title = Column(Text, nullable=False)
  body = Column(Text, nullable=False)
  tags = Column(ARRAY(Integer), nullable=False)
  author_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))

class Tag(Base):
  __tablename__ = "tags"

  id = Column(Integer, primary_key=True, nullable=False)
  name = Column(Text, nullable=False)
  description = Column(Text, nullable=False)
  user_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))
