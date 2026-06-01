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

def fetch_questions_count(*, search: str = "") -> int:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/count"
  params: dict[str, Any] = {}
  if search != "":
    params["search"] = search

  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_questions_by_ids(ids: list[int]) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/by_ids"
  params: dict[str, Any] = {"ids": ids}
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

def fetch_unanswered_questions_count(
  *,
  search: str = "",
  ids: list[int] = [],
) -> int:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/unanswered/count"
  params: dict[str, Any] = {"ids": ids}
  if search != "":
    params["search"] = search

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

def create_question(
  title: str,
  body: str,
  tags: list[int],
  access_token: str,
) -> dict[str, Any]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.post(
      url,
      json={"title": title, "body": body, "tags": tags},
      headers=headers,
    )
  response.raise_for_status()
  return response.json()

def update_question(
  id: int,
  title: str,
  body: str,
  tags: list[int],
  access_token: str,
) -> dict[str, Any]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/{id}"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.put(url, json={"title": title, "body": body, "tags": tags}, headers=headers)
  response.raise_for_status()
  return response.json()

def delete_question(
  id: int,
  access_token: str,
) -> int:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/{id}"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.delete(url, headers=headers)
  response.raise_for_status()
  return response.status_code

def create_tag(
  name: str,
  description: str,
  access_token: str,
) -> dict[str, Any]:
  url = f"{settings.question_service_base_url.rstrip('/')}/tags/"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.post(url, json={"name": name, "description": description}, headers=headers)
  response.raise_for_status()
  return response.json()

def update_tag(
  id: int,
  description: str,
  access_token: str,
) -> dict[str, Any]:
  url = f"{settings.question_service_base_url.rstrip('/')}/tags/{id}"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.put(url, json={"description": description}, headers=headers)
  response.raise_for_status()
  return response.json()
