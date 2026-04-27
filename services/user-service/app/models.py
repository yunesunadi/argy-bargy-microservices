from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.sql.expression import text
from sqlalchemy.sql.sqltypes import TIMESTAMP

from .database import Base

class User(Base):
  __tablename__ = "users"

  id = Column(Integer, primary_key=True, nullable=False)
  name = Column(String, nullable=False)
  email = Column(String, nullable=False, unique=True)
  password = Column(String, nullable=False)
  location = Column(String, nullable=True)
  position = Column(String, nullable=True)
  about_me = Column(Text, nullable=True)
  website = Column(String, nullable=True)
  x = Column(String, nullable=True)
  github = Column(String, nullable=True)
  created_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'))
  updated_at = Column(TIMESTAMP(timezone=True), nullable=False, server_default=text('now()'), onupdate=text('now()'))
