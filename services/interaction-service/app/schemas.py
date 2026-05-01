from pydantic import BaseModel
from datetime import datetime

from .enums import EntityType, VoteType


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
  entity: EntityType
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

class VoteBase(BaseModel):
  entity: EntityType
  entity_id: int
  type: VoteType

class VoteCreate(VoteBase):
  pass

class Vote(VoteBase):
  id: int
  user_id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True

class VoteInfo(BaseModel):
  upvotes_count: int
  downvotes_count: int

class BookmarkInfo(BaseModel):
  bookmarks_count: int
