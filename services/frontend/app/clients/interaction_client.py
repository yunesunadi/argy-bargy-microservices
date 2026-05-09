from typing import List, Any
import httpx
from ..config import settings

def fetch_votes_stats_by_entity_ids(
  entity: Any,
  entity_ids: List[int] = [],
) -> dict[int, dict[str, Any]]:
  url = f"{settings.interaction_service_base_url.rstrip('/')}/votes/stats_by_entity_ids"
  params: dict[str, Any] = {"entity": entity, "entity_ids": entity_ids}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_bookmarks_stats_by_question_ids(
  question_ids: List[int] = [],
) -> dict[int, dict[str, Any]]:
  url = f"{settings.interaction_service_base_url.rstrip('/')}/bookmarks/stats_by_question_ids"
  params: dict[str, Any] = {"question_ids": question_ids}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_comments_by_entity_ids(
  entity: Any,
  entity_ids: List[int] = [],
) -> list[dict[str, Any]]:
  url = f"{settings.interaction_service_base_url.rstrip('/')}/comments/"
  params: dict[str, Any] = {"entity": entity, "entity_ids": entity_ids}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_bookmark_by_question_and_user_id(
  question_id: int,
  user_id: int,
) -> dict[str, Any]:
  url = f"{settings.interaction_service_base_url.rstrip('/')}/bookmarks/question_and_user_id"
  params: dict[str, Any] = {"question_id": question_id, "user_id": user_id}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_votes_by_entity_and_entity_ids_and_user_id(
  entity: Any,
  user_id: int,
  entity_ids: List[int] = [],
) -> list[dict[str, Any]]:
  url = f"{settings.interaction_service_base_url.rstrip('/')}/votes/entity_and_entity_ids_and_user_id"
  params: dict[str, Any] = {"entity": entity, "user_id": user_id, "entity_ids": entity_ids}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()
