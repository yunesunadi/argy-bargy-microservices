from fastapi import BackgroundTasks, Query, Response, status, HTTPException, Depends, APIRouter
from sqlalchemy.orm import Session
from typing import List, Optional
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.cleanup_client import cleanup_question_data
from ..routers.tag import get_tags_for_question

router = APIRouter(prefix="/questions", tags=['Questions'])

@router.get("/", response_model=List[schemas.Question])
def get_questions(
  db: Session = Depends(get_db), 
  limit: Optional[int] = None, 
  skip: Optional[int] = None, 
  search: Optional[str] = ""
):
  questions = (
    db.query(models.Question)
      .filter(models.Question.title.ilike(f"%{search}%"))
      .order_by(models.Question.created_at.desc())
      .limit(limit)
      .offset(skip)
      .all()
  )

  for question in questions:
    question.tags = get_tags_for_question(question, db)

  return questions

@router.get("/count")
def get_questions_count(
  db: Session = Depends(get_db),
  search: Optional[str] = "",
):
  return (
    db.query(models.Question)
      .filter(models.Question.title.ilike(f"%{search}%"))
      .count()
  )

@router.get("/by_ids", response_model=List[schemas.Question])
def get_questions_by_ids(
  ids: List[int] = Query(default=[]),
  db: Session = Depends(get_db)
):
  if not ids:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ids are required")

  questions = db.query(models.Question).filter(models.Question.id.in_(ids)).all()

  for question in questions:
    question.tags = get_tags_for_question(question, db)

  return questions

@router.get("/unanswered", response_model=List[schemas.Question])
def get_unanswered_questions(
  db: Session = Depends(get_db), 
  limit: Optional[int] = None, 
  skip: Optional[int] = None, 
  search: Optional[str] = "",
  ids: List[int] = Query(default=[])
):
  if len(ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ids are required")

  questions = (
    db.query(models.Question)
      .filter(models.Question.title.ilike(f"%{search}%"))
      .filter(models.Question.id.in_(ids))
      .order_by(models.Question.created_at.desc())
      .limit(limit)
      .offset(skip)
      .all()
  )

  for question in questions:
    question.tags = get_tags_for_question(question, db)

  return questions

@router.get("/unanswered/count")
def get_unanswered_questions_count(
  db: Session = Depends(get_db),
  search: Optional[str] = "",
  ids: List[int] = Query(default=[]),
):
  if len(ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ids are required")

  return (
    db.query(models.Question)
      .filter(models.Question.title.ilike(f"%{search}%"))
      .filter(models.Question.id.in_(ids))
      .count()
  )

@router.get("/tagged/{tag_id}", response_model=List[schemas.Question])
def get_questions_tagged(tag_id: int, db: Session = Depends(get_db)):
  questions = db.query(models.Question).filter(models.Question.tags.contains([tag_id])).order_by(models.Question.created_at.desc()).all()

  for question in questions:
    question.tags = get_tags_for_question(question, db)

  return questions

@router.get("/author/{author_id}", response_model=List[schemas.Question])
def get_questions_by_author(author_id: int, db: Session = Depends(get_db)):
  questions = db.query(models.Question).filter(models.Question.author_id == author_id).order_by(models.Question.created_at.desc()).all()
  
  for question in questions:
    question.tags = get_tags_for_question(question, db)

  return questions

@router.get("/{id}", response_model=schemas.Question)
def get_question(id: int, db: Session = Depends(get_db)):
  question = db.query(models.Question).filter(models.Question.id == id).first()

  if not question:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"question with id: {id} was not found")

  question.tags = get_tags_for_question(question, db)

  return question

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.QuestionResponse)
def create_question(question: schemas.QuestionCreate, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  new_question = models.Question(author_id=author_id, **question.model_dump())

  db.add(new_question)
  db.commit()
  db.refresh(new_question)

  return new_question

@router.put("/{id}", response_model=schemas.QuestionResponse)
def update_question(id: int, updated_question: schemas.QuestionUpdate, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  question_query = db.query(models.Question).filter(models.Question.id == id)

  question = question_query.first()

  if question == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"question with id: {id} does not exist")

  if question.author_id != author_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the author of this question")

  question_query.update(updated_question.model_dump(), synchronize_session=False)

  db.commit()

  return question_query.first()


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  question_query = db.query(models.Question).filter(models.Question.id == id)

  question = question_query.first()

  if question == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"question with id: {id} does not exist")

  if question.author_id != author_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the author of this question")

  question_query.delete(synchronize_session=False)
  db.commit()

  background_tasks.add_task(cleanup_question_data, id)

  return Response(status_code=status.HTTP_204_NO_CONTENT)
