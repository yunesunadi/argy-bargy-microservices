import httpx
from fastapi import HTTPException, status
from typing import List

from ..config import settings
from ..schemas import Answer


def fetch_answers_for_question(
  question_id: int,
  *,
  limit: int = 10,
  skip: int = 0,
) -> List[Answer]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/"
  params = {"question_id": question_id, "limit": limit, "skip": skip}

  try:
    with httpx.Client(timeout=10.0) as client:
      response = client.get(url, params=params)
  except httpx.RequestError as exc:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail=f"Answer service unreachable: {exc}",
    ) from exc

  try:
    response.raise_for_status()
  except httpx.HTTPStatusError as exc:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"Answer service error: {exc}",
    ) from exc

  return response.json()
