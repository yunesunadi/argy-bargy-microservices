import logging
import httpx
from fastapi import HTTPException, status
from ..config import settings

logger = logging.getLogger(__name__)

def question_exists(question_id: int) -> bool:
  try:
    fetch_question(question_id)
  except HTTPException as exc:
    if exc.status_code == status.HTTP_404_NOT_FOUND:
      return False
    raise
  return True

def question_still_exists(question_id: int) -> bool:
  try:
    return question_exists(question_id)
  except HTTPException as exc:
    logger.warning("Could not re-check question %s after write: %s", question_id, exc.detail)
    return True


def fetch_question(question_id: int) -> dict:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/{question_id}"

  try:
    with httpx.Client(timeout=5.0) as client:
      response = client.get(url)
  except httpx.RequestError as exc:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail=f"Question service unreachable: {exc}",
    ) from exc

  if response.status_code == status.HTTP_404_NOT_FOUND:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Question with id {question_id} does not exist",
    )

  try:
    response.raise_for_status()
  except httpx.HTTPStatusError as exc:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"Question service error: {exc}",
    ) from exc

  return response.json()
