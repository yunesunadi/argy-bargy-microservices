from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy.orm import Session
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.user_client import fetch_user

router = APIRouter(prefix="/votes", tags=['Votes'])

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=schemas.Vote)
def create_vote(vote: schemas.VoteCreate, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  fetch_user(user_id)
  
  existing_vote = db.query(models.Vote).filter(models.Vote.entity == vote.entity, models.Vote.entity_id == vote.entity_id, models.Vote.user_id == user_id).first()

  if existing_vote:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Vote with entity {vote.entity} and entity id {vote.entity_id} and user id {user_id} already exists")

  new_vote = models.Vote(user_id=user_id, **vote.model_dump())

  db.add(new_vote)
  db.commit()
  db.refresh(new_vote)

  return new_vote

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vote(id: int, db: Session = Depends(get_db), user_id: int = Depends(get_current_user_id)):
  fetch_user(user_id)

  vote = db.query(models.Vote).filter(models.Vote.id == id, models.Vote.user_id == user_id).first()
  
  if not vote:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Vote with id {id} and user id {user_id} does not exist")

  if vote.user_id != user_id:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not the owner of this vote")

  db.delete(vote)
  db.commit()

  return Response(status_code=status.HTTP_204_NO_CONTENT)
