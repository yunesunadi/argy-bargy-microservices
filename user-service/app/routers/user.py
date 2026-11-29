from fastapi import status, HTTPException, Depends, APIRouter, Query
from typing import List, Optional
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user
from .. import utils

router = APIRouter(prefix="/users", tags=['Users'])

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

@router.put('/', response_model=schemas.UserOut)
def update_user(user_data: schemas.UserUpdate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
  user_query = db.query(models.User).filter(models.User.id == current_user.id)
  user = user_query.first()

  if not user:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id: {current_user.id} does not exist")

  user_query.update(user_data.model_dump(exclude_unset=True), synchronize_session=False)
  db.commit()

  return user_query.first()

@router.put('/email', response_model=schemas.UserOut)
def update_user(user_data: schemas.UserUpdateEmail, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
  user_query = db.query(models.User).filter(models.User.id == current_user.id)
  user = user_query.first()

  if not user:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="User not found")

  email_taken = db.query(models.User).filter(models.User.email == user_data.email, models.User.id != user.id).first()
  if email_taken:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

  user.email = user_data.email
  try:
    db.commit()
  except IntegrityError:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
  db.refresh(user)
  return user

@router.put('/password', response_model=schemas.UserOut)
def update_user(user_data: schemas.UserUpdatePassword, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
  user = db.query(models.User).filter(models.User.id == current_user.id).first()

  if not user:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id: {current_user.id} does not exist")

  if not utils.verify(user_data.old_password, user.password):
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid old password")

  user.password = utils.hash(user_data.password)
  db.commit()
  db.refresh(user)
  return user
