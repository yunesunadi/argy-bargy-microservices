from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.question_client import fetch_question

router = APIRouter(prefix="/right_answers", tags=['Right Answers'])

@router.get("/by_answer_ids", response_model=List[schemas.RightAnswer])
def get_right_answers_by_answer_ids(answer_ids: List[int] = Query(default=[]), db: Session = Depends(get_db)):
  if len(answer_ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="answer ids are required")

  right_answers = db.query(models.RightAnswer).filter(models.RightAnswer.answer_id.in_(answer_ids)).all()
  return right_answers

@router.get("/by_user_id", response_model=List[schemas.RightAnswer])
def get_right_answers_by_user_id(user_id: int, db: Session = Depends(get_db)):
  right_answers = db.query(models.RightAnswer).filter(models.RightAnswer.user_id == user_id).all()
  return right_answers

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.RightAnswer)
def create_right_answer(payload: schemas.RightAnswerCreate, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  answer_id = payload.answer_id

  answer = db.query(models.Answer).filter(models.Answer.id == answer_id).first()
  if not answer:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Answer with id {answer_id} not found")

  question = fetch_question(answer.question_id)
  if question["author_id"] != user_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the question's author can accept an answer")

  db.query(models.Answer).filter(models.Answer.question_id == answer.question_id).with_for_update().all()

  previous = (
    db.query(models.RightAnswer)
      .join(models.Answer, models.Answer.id == models.RightAnswer.answer_id)
      .filter(models.Answer.question_id == answer.question_id)
      .all()
  )

  if any(right_answer.answer_id == answer_id for right_answer in previous):
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Answer {answer_id} is already the accepted answer")

  if previous:
    db.query(models.RightAnswer).filter(models.RightAnswer.id.in_([r.id for r in previous])).delete(synchronize_session=False)

  new_right_answer = models.RightAnswer(answer_id=answer_id, user_id=user_id)

  db.add(new_right_answer)
  db.commit()
  db.refresh(new_right_answer)

  return new_right_answer

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_right_answer(id: int, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):

  right_answer = db.query(models.RightAnswer).filter(models.RightAnswer.id == id, models.RightAnswer.user_id == user_id).first()
  
  if not right_answer:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Right answer with id {id} and user id {user_id} does not exist")

  db.delete(right_answer)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)
