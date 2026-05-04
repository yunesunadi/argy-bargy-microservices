from typing import Any
import httpx
from ..config import settings

def fetch_questions(
  *,
  limit: int = None,
  skip: int = None,
  search: str = "",
) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/"

  params: dict[str, Any] = {}
  if limit is not None:
    params["limit"] = limit
  if skip is not None:
    params["skip"] = skip
  if search != "":
    params["search"] = search

  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_unanswered_questions(
  *,
  limit: int = None,
  skip: int = None,
  search: str = "",
  ids: list[int] = [],
) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/unanswered"

  params: dict[str, Any] = {}
  if limit is not None:
    params["limit"] = limit
  if skip is not None:
    params["skip"] = skip
  if search != "":
    params["search"] = search
  
  params["ids"] = ids

  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_questions_by_author(author_id: int) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/author/{author_id}"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

def fetch_questions_tagged(tag_id: int) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/tagged/{tag_id}"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

def fetch_question_detail(id: int) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/{id}"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

def fetch_tags(
  *,
  limit: int = 20,
  skip: int = 0,
  search: str = "",
) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/tags/"
  params: dict[str, Any] = {"limit": limit, "skip": skip, "search": search}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_tag(id: int) -> dict[str, Any]:
  url = f"{settings.question_service_base_url.rstrip('/')}/tags/{id}"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

