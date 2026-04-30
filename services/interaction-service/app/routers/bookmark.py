from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.user_client import fetch_user

router = APIRouter(prefix="/bookmarks", tags=['Bookmarks'])

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Bookmark)
def create_bookmark(question_id: int, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  fetch_user(user_id)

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
