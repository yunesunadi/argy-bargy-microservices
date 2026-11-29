from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..enums import EntityType
from ..clients.content_client import ensure_entity_exists, entity_still_exists, entity_not_found

router = APIRouter(prefix="/comments", tags=['Comments'])

@router.get("/", response_model=List[schemas.Comment])
def get_comments(
  db: Session = Depends(get_db),
  limit: Optional[int] = None,
  skip: Optional[int] = None,
  entity: EntityType = None,
  entity_ids: List[int] = Query(default=[])
):
  if entity is None or len(entity_ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="entity or entity_ids are missing")
  
  comments = (
    db.query(models.Comment)
      .filter(models.Comment.entity == entity, models.Comment.entity_id.in_(entity_ids))
      .order_by(models.Comment.created_at.desc())
      .limit(limit)
      .offset(skip)
      .all()
  )

  return comments

@router.get("/entity_and_user_id", response_model=List[schemas.Comment])
def get_comment_by_entity_and_user_id(entity: EntityType, user_id: int, db: Session = Depends(get_db)):
  comments = db.query(models.Comment).filter(models.Comment.entity == entity, models.Comment.author_id == user_id).all()
  return comments

@router.get("/{id}", response_model=schemas.Comment)
def get_comment(id: int, db: Session = Depends(get_db)):
  comment = db.query(models.Comment).filter(models.Comment.id == id).first()

  if not comment:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"comment with id: {id} was not found")

  return comment

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Comment)
def create_comment(comment: schemas.CommentCreate, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  ensure_entity_exists(comment.entity, comment.entity_id)

  new_comment = models.Comment(author_id=author_id, **comment.model_dump())

  db.add(new_comment)
  db.commit()
  db.refresh(new_comment)

  if not entity_still_exists(comment.entity, comment.entity_id):
    db.delete(new_comment)
    db.commit()
    raise entity_not_found(comment.entity, comment.entity_id)

  return new_comment

@router.put("/{id}", response_model=schemas.Comment)
def update_comment(id: int, updated_comment: schemas.CommentUpdate, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  comment_query = db.query(models.Comment).filter(models.Comment.id == id)
  comment = comment_query.first()

  if comment == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"comment with id: {id} does not exist")

  if comment.author_id != author_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the author of this comment")

  comment_query.update(updated_comment.model_dump(), synchronize_session=False)

  db.commit()

  return comment_query.first()


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(id: int, db: Session = Depends(get_db), author_id: int = Depends(get_current_user_id)):
  comment_query = db.query(models.Comment).filter(models.Comment.id == id)

  comment = comment_query.first()

  if comment == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"comment with id: {id} does not exist")

  if comment.author_id != author_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the author of this comment")

  comment_query.delete(synchronize_session=False)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)
