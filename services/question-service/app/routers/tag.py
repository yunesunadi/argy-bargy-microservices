from fastapi import FastAPI, Response, status, HTTPException, Depends, APIRouter
from sqlalchemy.orm import Session
from typing import List, Optional
from sqlalchemy import func
from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/tags", tags=['Tags'])

@router.get("/", response_model=List[schemas.Tag])
def get_tags(db: Session = Depends(get_db), limit: int = 10, skip: int = 0, search: Optional[str] = ""):
  tags = db.query(models.Tag).filter(models.Tag.name.contains(search)).limit(limit).offset(skip).all()
  return tags


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Tag)
def create_tag(tag: schemas.TagCreate, db: Session = Depends(get_db)):
  new_tag = models.Tag(**tag.model_dump())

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
def update_tag(id: int, updated_tag: schemas.TagUpdate, db: Session = Depends(get_db)):
  tag_query = db.query(models.Tag).filter(models.Tag.id == id)

  tag = tag_query.first()

  if tag == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"tag with id: {id} does not exist")

  tag_query.update(updated_tag.model_dump(), synchronize_session=False)

  db.commit()

  return tag_query.first()


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(id: int, db: Session = Depends(get_db)):
  tag_query = db.query(models.Tag).filter(models.Tag.id == id)

  tag = tag_query.first()

  if tag == None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"tag with id: {id} does not exist")

  tag_query.delete(synchronize_session=False)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)
