from pydantic import BaseModel
from datetime import datetime

class AnswerBase(BaseModel):
  body: str
  question_id: int

class AnswerCreate(AnswerBase):
  pass

class AnswerUpdate(AnswerBase):
  pass

class Answer(AnswerBase):
  id: int
  author_id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True

class AnswerInfo(BaseModel):
  question_id: int
  answers_count: int
  has_right_answer: bool

class RightAnswerCreate(BaseModel):
  answer_id: int

class RightAnswer(RightAnswerCreate):
  id: int
  user_id: int
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True