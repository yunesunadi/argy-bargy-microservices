import logging
import httpx
from ..config import settings

logger = logging.getLogger(__name__)

def _delete(url: str, what: str) -> None:
  try:
    with httpx.Client(timeout=10.0) as client:
      response = client.delete(url)
    response.raise_for_status()
  except httpx.HTTPError as exc:
    logger.warning("Failed to clean up %s: %s", what, exc)

def cleanup_question_data(question_id: int) -> None:
  """Best effort: remove answers, comments, votes and bookmarks of a deleted question."""
  _delete(
    f"{settings.answer_service_base_url.rstrip('/')}/answers/cleanup/by_question/{question_id}",
    f"answers of question {question_id}",
  )
  _delete(
    f"{settings.interaction_service_base_url.rstrip('/')}/cleanup/questions/{question_id}",
    f"interactions of question {question_id}",
  )
