from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.user_client import fetch_user

router = APIRouter(prefix="/bookmarks", tags=['Bookmarks'])

@router.get("/stats_by_question_ids", response_model=Dict[int, schemas.BookmarkInfo])
def get_bookmarks_stats_by_question_ids(question_ids: List[int] = Query(default=[]), db: Session = Depends(get_db)):

  if len(question_ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="question ids are required")

  bookmarks = db.query(models.Bookmark).filter(models.Bookmark.question_id.in_(question_ids)).all()

  response = {
    question_id: schemas.BookmarkInfo(
      bookmarks_count=len([bookmark for bookmark in bookmarks if bookmark.question_id == question_id])
    ) for question_id in question_ids
  }

  return response

@router.get("/question_and_user_id", response_model=Optional[schemas.Bookmark])
def get_bookmark_by_question_and_user_id(question_id: int, user_id: int, db: Session = Depends(get_db)):
  fetch_user(user_id)
  bookmark = db.query(models.Bookmark).filter(models.Bookmark.question_id == question_id, models.Bookmark.user_id == user_id).first()
  return bookmark

@router.get("/by_user_id", response_model=List[schemas.Bookmark])
def get_bookmark_by_user_id(user_id: int, db: Session = Depends(get_db)):
  bookmarks = db.query(models.Bookmark).filter(models.Bookmark.user_id == user_id).all()
  return bookmarks

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Bookmark)
def create_bookmark(payload: schemas.BookmarkCreate, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  fetch_user(user_id)
  question_id = payload.question_id

  bookmark = db.query(models.Bookmark).filter(models.Bookmark.question_id == question_id, models.Bookmark.user_id == user_id).first()

  if bookmark:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Bookmark with question id {question_id} and user id {user_id} already exists")

  new_bookmark = models.Bookmark(question_id=question_id, user_id=user_id)

  db.add(new_bookmark)
  db.commit()
  db.refresh(new_bookmark)

  return new_bookmark

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bookmark(id: int, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  fetch_user(user_id)

  bookmark = db.query(models.Bookmark).filter(models.Bookmark.id == id, models.Bookmark.user_id == user_id).first()
  
  if not bookmark:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Bookmark with id {id} and user id {user_id} does not exist")

  if bookmark.user_id != user_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the owner of this bookmark")

  db.delete(bookmark)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)
