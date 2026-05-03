from typing import Any
import httpx
from ..config import settings

def fetch_questions(
  *,
  limit: int = 20,
  skip: int = 0,
  search: str = "",
) -> list[dict[str, Any]]:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/"
  params: dict[str, Any] = {"limit": limit, "skip": skip, "search": search}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()
