from fastapi import BackgroundTasks, Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.question_client import question_exists, question_still_exists
from ..clients.interaction_client import cleanup_answer_interactions

router = APIRouter(prefix="/answers", tags=['Answers'])

@router.get("/", response_model=List[schemas.Answer])
def get_answers(
  db: Session = Depends(get_db),
  limit: Optional[int] = None,
  skip: Optional[int] = None,
  search: Optional[str] = "",
  question_id: int = None,
):
  if question_id is None:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="question id is required")

  answers = (
    db.query(models.Answer)
      .filter(models.Answer.body.ilike(f"%{search}%"))
      .filter(models.Answer.question_id == question_id)
      .order_by(models.Answer.created_at.desc())
      .limit(limit)
      .offset(skip)
      .all()
  )

  return answers

@router.get("/stats_by_question_ids", response_model=Dict[int, schemas.AnswerInfo])
def get_answers_stats_by_question_ids(
  db: Session = Depends(get_db),
  question_ids: List[int] = Query(default=[]),
):
  if len(question_ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="question ids are required")

  answers = db.query(models.Answer).filter(models.Answer.question_id.in_(question_ids)).all()
  right_answers = db.query(models.RightAnswer).all()

  response = {
    question_id: schemas.AnswerInfo(
      answers_count=len([answer for answer in answers if answer.question_id == question_id]),
      has_right_answer=len([right_answer for answer in answers if answer.question_id == question_id for right_answer in right_answers if right_answer.answer_id == answer.id]) > 0
    ) for question_id in question_ids
  }

  return response

@router.get("/question_ids_list", response_model=List[int])
def get_question_ids_list(db: Session = Depends(get_db)):
  answers = db.query(models.Answer).all()
  return [answer.question_id for answer in answers]

@router.get("/by_ids", response_model=List[schemas.Answer])
def get_answers_by_ids(
  ids: List[int] = Query(default=[]),
  db: Session = Depends(get_db)
):
  if not ids:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ids are required")

  answers = db.query(models.Answer).filter(models.Answer.id.in_(ids)).all()

  return answers

@router.get("/author/{author_id}", response_model=List[schemas.Answer])
def get_answers_by_author(author_id: int, db: Session = Depends(get_db)):
  answers = db.query(models.Answer).filter(models.Answer.author_id == author_id).order_by(models.Answer.created_at.desc()).all()

  return answers

@router.get("/{id}", response_model=schemas.Answer)
def get_answer(id: int, db: Session = Depends(get_db)):
  answer = db.query(models.Answer).filter(models.Answer.id == id).first()

  if not answer:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"answer with id: {id} was not found")

  return answer

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Answer)
def create_answer(answer: schemas.AnswerCreate, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  question_not_found = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Question with id {answer.question_id} does not exist")

  if not question_exists(answer.question_id):
    raise question_not_found

  new_answer = models.Answer(author_id=author_id, **answer.model_dump())

  db.add(new_answer)
  db.commit()
  db.refresh(new_answer)

  if not question_still_exists(answer.question_id):
    db.delete(new_answer)
    db.commit()
    raise question_not_found

  return new_answer

@router.put("/{id}", response_model=schemas.Answer)
def update_answer(id: int, updated_answer: schemas.AnswerUpdate, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  answer_query = db.query(models.Answer).filter(models.Answer.id == id)

  answer = answer_query.first()

  if answer == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"answer with id: {id} does not exist")

  if answer.author_id != author_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the author of this answer")

  answer_query.update(updated_answer.model_dump(), synchronize_session=False)

  db.commit()

  return answer_query.first()

@router.delete("/cleanup/by_question/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def cleanup_answers_by_question(question_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
  if question_exists(question_id):
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Question {question_id} still exists")

  answer_query = db.query(models.Answer).filter(models.Answer.question_id == question_id)
  answer_ids = [answer.id for answer in answer_query.all()]

  if answer_ids:
    db.query(models.RightAnswer).filter(models.RightAnswer.answer_id.in_(answer_ids)).delete(synchronize_session=False)
    answer_query.delete(synchronize_session=False)
    db.commit()
    background_tasks.add_task(cleanup_answer_interactions, answer_ids)

  return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_answer(id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  answer_query = db.query(models.Answer).filter(models.Answer.id == id)

  answer = answer_query.first()

  if answer == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"answer with id: {id} does not exist")

  if answer.author_id != author_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the author of this answer")

  answer_query.delete(synchronize_session=False)
  db.commit()

  background_tasks.add_task(cleanup_answer_interactions, [id])

  return Response(status_code=status.HTTP_204_NO_CONTENT)
