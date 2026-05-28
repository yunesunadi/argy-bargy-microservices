from fastapi import FastAPI, Response, status, HTTPException, Depends, APIRouter
from sqlalchemy.orm import Session
from typing import List, Optional
from sqlalchemy import func
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.user_client import fetch_user

router = APIRouter(prefix="/tags", tags=['Tags'])

@router.get("/", response_model=List[schemas.Tag])
def get_tags(
  db: Session = Depends(get_db), 
  limit: Optional[int] = None, 
  skip: Optional[int] = None, 
  search: Optional[str] = ""
):
  tags = (
    db.query(models.Tag)
      .filter(models.Tag.name.ilike(f"%{search}%"))
      .order_by(models.Tag.created_at.desc())
      .limit(limit)
      .offset(skip)
      .all()
  )
  return tags


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Tag)
def create_tag(tag: schemas.TagCreate, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  fetch_user(user_id)
  new_tag = models.Tag(user_id=user_id, **tag.model_dump())

  db.add(new_tag)
  db.commit()
  db.refresh(new_tag)

  return new_tag


@router.get("/{id}", response_model=schemas.Tag)
def get_tag(id: int, db: Session = Depends(get_db)):
  tag = db.query(models.Tag).filter(models.Tag.id == id).first()

  if not tag:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"tag with id: {id} was not found")

  return tag

@router.put("/{id}", response_model=schemas.Tag)
def update_tag(id: int, updated_tag: schemas.TagUpdate, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  fetch_user(user_id)
  tag_query = db.query(models.Tag).filter(models.Tag.id == id)

  tag = tag_query.first()

  if tag == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"tag with id: {id} does not exist")

  if tag.user_id != user_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the owner of this tag")

  tag_query.update(updated_tag.model_dump(), synchronize_session=False)

  db.commit()

  return tag_query.first()

def get_tags_for_question(question: models.Question, db: Session) -> List[schemas.TagInfo]:
  ids = list(question.tags) if question.tags is not None else []

  if not ids:
    return []
  
  tags = db.query(models.Tag).filter(models.Tag.id.in_(ids)).all()

  result = []
  
  for tag in tags:
    result.append(schemas.TagInfo(
      id=tag.id,
      name=tag.name,
      description=tag.description,
    ))
  
  return result
