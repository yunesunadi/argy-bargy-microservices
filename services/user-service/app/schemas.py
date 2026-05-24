from pydantic import BaseModel
from datetime import datetime
from pydantic import EmailStr
from typing import Optional

class UserOut(BaseModel):
  id: int
  name: str
  email: EmailStr
  location: Optional[str] = None
  position: Optional[str] = None
  about_me: Optional[str] = None
  website: Optional[str] = None
  x: Optional[str] = None
  github: Optional[str] = None
  created_at: datetime
  updated_at: datetime

  class Config:
    from_attributes = True

class UserCreate(BaseModel):
  name: str
  email: EmailStr
  password: str

class UserLogin(BaseModel):
  name: str
  email: EmailStr
  password: str

class Token(BaseModel):
  access_token: str
  token_type: str


class TokenData(BaseModel):
  id: Optional[int] = None

class UserInfo(BaseModel):
  id: int
  name: str
  email: EmailStr
  created_at: datetime

  class Config:
    from_attributes = True

class UserUpdate(BaseModel):
  name: Optional[str] = None
  location: Optional[str] = None
  position: Optional[str] = None
  about_me: Optional[str] = None
  website: Optional[str] = None
  x: Optional[str] = None
  github: Optional[str] = None

class UserUpdateEmail(BaseModel):
  email: EmailStr

class UserUpdatePassword(BaseModel):
  old_password: str
  password: str
