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

class CommentBase(BaseModel):
  body: str
  entity: str
  entity_id: int

class CommentCreate(CommentBase):
  pass

class CommentUpdate(BaseModel):
  body: str

class Comment(CommentBase):
  id: int
  author_id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True
