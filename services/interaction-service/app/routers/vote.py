from fastapi import Response, status, HTTPException, Depends, APIRouter, Query
from sqlalchemy import func, case
from sqlalchemy.orm import Session
from typing import List, Dict, Optional
from .. import models, schemas
from ..database import get_db
from ..oauth2 import get_current_user_id
from ..clients.user_client import fetch_user
from ..enums import EntityType, VoteType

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

@router.get("/stats_by_entity_ids", response_model=Dict[EntityType, Dict[int, schemas.VoteInfo]])
def get_votes_stats_by_entity_ids(entity: EntityType, entity_ids: List[int] = Query(default=[]), db: Session = Depends(get_db)):

  if entity is None or len(entity_ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="entity or entity_ids are missing")

  votes = (
    db.query(
      models.Vote.entity_id,
      func.sum(case((models.Vote.type == VoteType.UP, 1), else_=0)).label("upvotes"),
      func.sum(case((models.Vote.type == VoteType.DOWN, 1), else_=0)).label("downvotes"),
    )
    .filter(
      models.Vote.entity == entity,
      models.Vote.entity_id.in_(entity_ids)
    )
    .group_by(models.Vote.entity_id)
    .all()
  )
  
  vote_map = {
    vote.entity_id: schemas.VoteInfo(
      upvotes_count=vote.upvotes or 0,
      downvotes_count=vote.downvotes or 0
    )
    for vote in votes
  }

  response = {
    entity.value: {
      entity_id: vote_map.get(
        entity_id,
        schemas.VoteInfo(upvotes_count=0, downvotes_count=0)
      )
      for entity_id in entity_ids
    }
  }

  return response

@router.get("/entity_and_entity_ids_and_user_id", response_model=Optional[List[schemas.Vote]])
def get_votes_by_entity_and_entity_ids_and_user_id(entity: EntityType, user_id: int, entity_ids: List[int] = Query(default=[]), db: Session = Depends(get_db)):
  fetch_user(user_id)

  if entity is None or len(entity_ids) == 0:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="entity or entity_ids are missing")

  votes = db.query(models.Vote).filter(models.Vote.entity == entity, models.Vote.entity_id.in_(entity_ids), models.Vote.user_id == user_id).all()

  return votes

@router.get("/entity_and_user_id", response_model=Optional[List[schemas.Vote]])
def get_votes_by_entity_and_user_id(entity: EntityType, user_id: int, db: Session = Depends(get_db)):

  if entity is None:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="entity is missing")

  votes = db.query(models.Vote).filter(models.Vote.entity == entity, models.Vote.user_id == user_id).all()

  return votes
