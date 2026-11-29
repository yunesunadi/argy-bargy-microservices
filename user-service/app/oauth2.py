from jose import JWTError, jwt
from cryptography.hazmat.primitives import serialization
from datetime import datetime, timedelta, timezone
from . import schemas, database, models
from fastapi import Depends, status, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from .config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl='login')

ALGORITHM = "RS256"
TOKEN_ISSUER = "argy-bargy-user-service"
PRIVATE_KEY = settings.jwt_private_key.replace("\\n", "\n")
PUBLIC_KEY = serialization.load_pem_private_key(PRIVATE_KEY.encode(), password=None).public_key().public_bytes(
  serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
).decode()
ACCESS_TOKEN_EXPIRE_MINUTES = settings.access_token_expire_minutes


def create_access_token(data: dict):
  to_encode = data.copy()

  expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
  to_encode.update({"exp": expire, "iss": TOKEN_ISSUER})

  encoded_jwt = jwt.encode(to_encode, PRIVATE_KEY, algorithm=ALGORITHM)

  return encoded_jwt


def verify_access_token(token: str, credentials_exception):

  try:
    payload = jwt.decode(token, PUBLIC_KEY, algorithms=[ALGORITHM], issuer=TOKEN_ISSUER)
    id = payload.get("user_id")
    if id is None:
      raise credentials_exception
    token_data = schemas.TokenData(id=id)
  except JWTError:
      raise credentials_exception

  return token_data


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(database.get_db)):
  credentials_exception = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})

  token = verify_access_token(token, credentials_exception)

  user = db.query(models.User).filter(models.User.id == token.id).first()

  if user is None:
    raise credentials_exception

  return user
