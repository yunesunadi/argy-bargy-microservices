from pydantic import BaseModel
from datetime import datetime
from typing import List

class QuestionBase(BaseModel):
  title: str
  body: str
  tags: List[int]


class QuestionCreate(QuestionBase):
  pass


class Question(QuestionBase):
  id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True
