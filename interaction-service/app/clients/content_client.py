import logging
import httpx
from fastapi import HTTPException, status
from ..config import settings
from ..enums import EntityType

logger = logging.getLogger(__name__)

def _get(url: str, service: str, params: dict | None = None) -> httpx.Response:
  try:
    with httpx.Client(timeout=5.0) as client:
      return client.get(url, params=params)
  except httpx.RequestError as exc:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail=f"{service} unreachable: {exc}",
    ) from exc

def question_exists(question_id: int) -> bool:
  url = f"{settings.question_service_base_url.rstrip('/')}/questions/{question_id}"
  response = _get(url, "Question service")

  if response.status_code == status.HTTP_404_NOT_FOUND:
    return False

  try:
    response.raise_for_status()
  except httpx.HTTPStatusError as exc:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"Question service error: {exc}",
    ) from exc

  return True

def existing_answer_ids(answer_ids: list[int]) -> list[int]:
  url = f"{settings.answer_service_base_url.rstrip('/')}/answers/by_ids"
  response = _get(url, "Answer service", params={"ids": answer_ids})

  try:
    response.raise_for_status()
  except httpx.HTTPStatusError as exc:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"Answer service error: {exc}",
    ) from exc

  return [int(answer["id"]) for answer in response.json()]

def entity_exists(entity: EntityType, entity_id: int) -> bool:
  if entity == EntityType.QUESTION:
    return question_exists(entity_id)
  return entity_id in existing_answer_ids([entity_id])

def entity_not_found(entity: EntityType, entity_id: int) -> HTTPException:
  return HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail=f"{entity.value.capitalize()} with id {entity_id} does not exist",
  )

def ensure_entity_exists(entity: EntityType, entity_id: int) -> None:
  """Reject writes that reference a question or answer that does not exist."""
  if not entity_exists(entity, entity_id):
    raise entity_not_found(entity, entity_id)


def entity_still_exists(entity: EntityType, entity_id: int) -> bool:
  """Re-check a parent after a row referencing it was committed."""
  try:
    return entity_exists(entity, entity_id)
  except HTTPException as exc:
    logger.warning("Could not re-check %s %s after write: %s", entity.value, entity_id, exc.detail)
    return True
