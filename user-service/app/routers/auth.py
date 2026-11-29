from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.security.oauth2 import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..database import get_db
from .. import schemas, models, utils, oauth2

router = APIRouter(tags=['Authentication'])


@router.post('/login', response_model=schemas.Token)
def login(user_credentials: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):

  user = db.query(models.User).filter(models.User.email == user_credentials.username).first()

  if not user:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User does not exist")

  if not utils.verify(user_credentials.password, user.password):
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Credentials")

  access_token = oauth2.create_access_token(data={"user_id": user.id})

  return {
    "access_token": access_token,
    "token_type": "bearer"
  }

@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=schemas.Token)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
  if db.query(models.User).filter(models.User.email == user.email).first():
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

  hashed_password = utils.hash(user.password)
  user.password = hashed_password

  new_user = models.User(**user.model_dump())
  db.add(new_user)
  try:
    db.commit()
  except IntegrityError:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
  db.refresh(new_user)

  access_token = oauth2.create_access_token(data={"user_id": new_user.id})

  return {
    "access_token": access_token,
    "token_type": "bearer"
  }
