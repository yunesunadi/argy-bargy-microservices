from fastapi import FastAPI, Response, status, HTTPException, Depends, APIRouter, Query
from typing import List, Optional
from sqlalchemy.orm import Session
from .. import models, schemas, utils
from ..database import get_db

router = APIRouter(prefix="/users", tags=['Users'])

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.UserOut)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):

  hashed_password = utils.hash(user.password)
  user.password = hashed_password

  new_user = models.User(**user.model_dump())
  db.add(new_user)
  db.commit()
  db.refresh(new_user)

  return new_user

@router.get("/", response_model=List[schemas.UserOut])
def get_users(
  db: Session = Depends(get_db), 
  limit: Optional[int] = None, 
  skip: Optional[int] = None, 
  search: Optional[str] = ""
):
  users = (
    db.query(models.User)
      .filter(models.User.name.ilike(f"%{search}%"))
      .order_by(models.User.created_at.desc())
      .limit(limit)
      .offset(skip)
      .all()
  )
  return users

@router.get('/info_by_user_ids', response_model=List[schemas.UserInfo])
def get_users_info_by_user_ids(user_ids: List[int] = Query(default=[]), db: Session = Depends(get_db)):
  users = db.query(models.User).filter(models.User.id.in_(user_ids)).all()

  response = []
  for user in users:
    response.append(schemas.UserInfo(
      id=user.id,
      name=user.name,
      email=user.email,
      created_at=user.created_at,
    ))

  return response

@router.get('/{id}', response_model=schemas.UserOut)
def get_user(id: int, db: Session = Depends(get_db)):
  user = db.query(models.User).filter(models.User.id == id).first()

  if not user:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id: {id} does not exist")

  return user
