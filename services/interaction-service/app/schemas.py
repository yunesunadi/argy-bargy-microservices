from pydantic import BaseModel
from datetime import datetime

class BookmarkBase(BaseModel):
  question_id: int

class BookmarkCreate(BookmarkBase):
  pass

class Bookmark(BookmarkBase):
  id: int
  user_id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True
