from sqlalchemy import Column, Integer, ForeignKey, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.sqltypes import TIMESTAMP

from .database import Base

class Answer(Base):
  __tablename__ = "answers"

  id = Column(Integer, primary_key=True, nullable=False)
  body = Column(Text, nullable=False)
  question_id = Column(Integer, nullable=False)
  author_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))


class RightAnswer(Base):
  __tablename__ = "right_answers"

  id = Column(Integer, primary_key=True, nullable=False)
  answer_id = Column(Integer, ForeignKey("answers.id", ondelete="CASCADE"), nullable=False, unique=True)
  user_id = Column(Integer, nullable=False)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))
