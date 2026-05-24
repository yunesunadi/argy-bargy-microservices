from typing import List, Any
import httpx
from ..config import settings

def fetch_answers_by_question_id(
  question_id: int,
  *,
  limit: int = None,
  skip: int = None,
  search: str = "",
) -> list[dict[str, Any]]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/"
  params: dict[str, Any] = {"question_id": question_id}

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

def fetch_answer_stats_by_question_ids(
  question_ids: List[int] = [],
) -> dict[int, dict[str, Any]]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/stats_by_question_ids"
  params: dict[str, Any] = {"question_ids": question_ids}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def fetch_question_ids_list() -> list[int]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/question_ids_list"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

def fetch_answers_by_author(author_id: int) -> list[dict[str, Any]]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/author/{author_id}"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

def fetch_answer_by_id(id: int) -> dict[str, Any]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/{id}"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

def fetch_answers_by_ids(ids: list[int]) -> list[dict[str, Any]]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/by_ids"
  params: dict[str, Any] = {"ids": ids}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def create_answer(body: str, question_id: int, access_token: str) -> dict[str, Any]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.post(url, json={"body": body, "question_id": question_id}, headers=headers)
  response.raise_for_status()
  return response.json()

def update_answer(id: int, body: str, access_token: str) -> dict[str, Any]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/{id}"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.put(url, json={"body": body}, headers=headers)
  response.raise_for_status()
  return response.json()

def delete_answer(id: int, access_token: str) -> int:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/{id}"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.delete(url, headers=headers)
  response.raise_for_status()
  return response.status_code

def fetch_right_answers_by_answer_ids(answer_ids: List[int], access_token: str) -> list[dict[str, Any]]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/right_answers/by_answer_ids"
  params: dict[str, Any] = {"answer_ids": answer_ids}
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params, headers=headers)
  response.raise_for_status()
  return response.json()

def fetch_right_answers_by_user_id(user_id: int) -> list[dict[str, Any]]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/right_answers/by_user_id"
  params: dict[str, Any] = {"user_id": user_id}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()

def create_right_answer(answer_id: int, access_token: str) -> dict[str, Any]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/right_answers/"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.post(url, json={"answer_id": answer_id}, headers=headers)
  response.raise_for_status()
  return response.json()

def delete_right_answer(right_answer_id: int, access_token: str) -> int:
  url = f"{settings.answer_service_base_url.rstrip('/')}/right_answers/{right_answer_id}"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.delete(url, headers=headers)
  response.raise_for_status()
  return response.status_code
