from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.user_client import fetch_user

router = APIRouter(prefix="/right_answers", tags=['Right Answers'])

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.RightAnswer)
def create_right_answer(answer_id: int, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  fetch_user(author_id)

  answer = db.query(models.Answer).filter(models.Answer.id == answer_id).first()
  if not answer:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Answer with id {answer_id} not found")

  right_answer = db.query(models.RightAnswer).filter(models.RightAnswer.answer_id == answer_id).first()
  if right_answer:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Right answer with id {answer_id} already exists")

  new_right_answer = models.RightAnswer(answer_id=answer_id, user_id=author_id)

  db.add(new_right_answer)
  db.commit()
  db.refresh(new_right_answer)

  return new_right_answer
