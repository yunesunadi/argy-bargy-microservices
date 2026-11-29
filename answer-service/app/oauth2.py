from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from .config import settings

oauth2_scheme = OAuth2PasswordBearer(
  tokenUrl=f"{settings.user_service_base_url.rstrip('/')}/login",
)

def credentials_exception() -> HTTPException:
  return HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
  )

ALGORITHM = "RS256"
TOKEN_ISSUER = "argy-bargy-user-service"
PUBLIC_KEY = settings.jwt_public_key.replace("\\n", "\n")

def verify_access_token(token: str) -> int:
  try:
    payload = jwt.decode(token, PUBLIC_KEY, algorithms=[ALGORITHM], issuer=TOKEN_ISSUER)
    raw = payload.get("user_id")
    if raw is None:
      raise credentials_exception()
    return int(raw)
  except (JWTError, ValueError, TypeError):
    raise credentials_exception() from None

def get_current_user_id(token: str = Depends(oauth2_scheme)) -> int:
  return verify_access_token(token)
