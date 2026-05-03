from typing import List, Any
import httpx
from ..config import settings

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
