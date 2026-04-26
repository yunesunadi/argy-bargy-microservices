from fastapi import FastAPI, Response, status, HTTPException, Depends, APIRouter
from sqlalchemy.orm import Session
from typing import List, Optional
from sqlalchemy import func
from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/answers", tags=['Answers'])

@router.get("/", response_model=List[schemas.Answer])
def get_answers(db: Session = Depends(get_db), limit: int = 10, skip: int = 0, search: Optional[str] = ""):
  answers = db.query(models.Answer).filter(models.Answer.body.contains(search)).limit(limit).offset(skip).all()
  return answers


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Answer)
def create_answer(answer: schemas.AnswerCreate, db: Session = Depends(get_db)):
  new_answer = models.Answer(**answer.model_dump())

  db.add(new_answer)
  db.commit()
  db.refresh(new_answer)

  return new_answer


@router.get("/{id}", response_model=schemas.Answer)
def get_answer(id: int, db: Session = Depends(get_db)):
  answer = db.query(models.Answer).filter(models.Answer.id == id).first()

  if not answer:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"answer with id: {id} was not found")

  return answer

@router.put("/{id}", response_model=schemas.Answer)
def update_answer(id: int, updated_answer: schemas.AnswerUpdate, db: Session = Depends(get_db)):
  answer_query = db.query(models.Answer).filter(models.Answer.id == id)

  answer = answer_query.first()

  if answer == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"answer with id: {id} does not exist")

  answer_query.update(updated_answer.model_dump(), synchronize_session=False)

  db.commit()

  return answer_query.first()


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_answer(id: int, db: Session = Depends(get_db)):
  answer_query = db.query(models.Answer).filter(models.Answer.id == id)

  answer = answer_query.first()

  if answer == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"answer with id: {id} does not exist")

  answer_query.delete(synchronize_session=False)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)
