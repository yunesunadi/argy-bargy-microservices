import logging
import httpx
from ..config import settings

logger = logging.getLogger(__name__)

def cleanup_answer_interactions(answer_ids: list[int]) -> None:
  """Best effort: remove comments and votes left on deleted answers."""
  if not answer_ids:
    return

  url = f"{settings.interaction_service_base_url.rstrip('/')}/cleanup/answers"

  try:
    with httpx.Client(timeout=10.0) as client:
      response = client.delete(url, params={"ids": answer_ids})
    response.raise_for_status()
  except httpx.HTTPError as exc:
    logger.warning("Failed to clean up interactions for answers %s: %s", answer_ids, exc)
