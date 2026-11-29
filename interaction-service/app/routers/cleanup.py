from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from typing import List
from .. import models
from ..database import get_db
from ..enums import EntityType
from ..clients.content_client import question_exists, existing_answer_ids

router = APIRouter(prefix="/cleanup", tags=['Cleanup'])

@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def cleanup_question(question_id: int, db: Session = Depends(get_db)):
  if question_exists(question_id):
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Question {question_id} still exists")

  db.query(models.Comment).filter(models.Comment.entity == EntityType.QUESTION, models.Comment.entity_id == question_id).delete(synchronize_session=False)
  db.query(models.Vote).filter(models.Vote.entity == EntityType.QUESTION, models.Vote.entity_id == question_id).delete(synchronize_session=False)
  db.query(models.Bookmark).filter(models.Bookmark.question_id == question_id).delete(synchronize_session=False)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.delete("/answers", status_code=status.HTTP_204_NO_CONTENT)
def cleanup_answers(ids: List[int] = Query(default=[]), db: Session = Depends(get_db)):
  if len(ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="answer ids are required")

  still_existing = existing_answer_ids(ids)
  if still_existing:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Answers {still_existing} still exist")

  db.query(models.Comment).filter(models.Comment.entity == EntityType.ANSWER, models.Comment.entity_id.in_(ids)).delete(synchronize_session=False)
  db.query(models.Vote).filter(models.Vote.entity == EntityType.ANSWER, models.Vote.entity_id.in_(ids)).delete(synchronize_session=False)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)
