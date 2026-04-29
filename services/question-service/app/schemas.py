from pydantic import BaseModel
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

class TagUpdate(TagBase):
  pass

class Tag(TagBase):
  id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True

class Answer(BaseModel):
  id: int
  body: str
  question_id: int
  author_id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True

class Question(QuestionBase):
  id: int
  author_id: int
  answers: List[Answer]
  tags: List[Tag]
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True
