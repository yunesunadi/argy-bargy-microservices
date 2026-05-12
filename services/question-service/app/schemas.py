from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import List

class QuestionBase(BaseModel):
  title: str
  body: str
  tags: List[int]


class QuestionCreate(QuestionBase):
  pass

class QuestionUpdate(QuestionBase):
  pass

class TagBase(BaseModel):
  name: str
  description: str

class TagCreate(TagBase):
  pass

class TagUpdate(BaseModel):
  description: str

class TagInfo(BaseModel):
  id: int
  name: str
  description: str


class Tag(TagBase):
  id: int
  user_id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True

class Question(QuestionBase):
  id: int
  author_id: int
  tags: List[TagInfo]
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True

class QuestionResponse(QuestionBase):
  id: int
  author_id: int
  tags: List[int]
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True
