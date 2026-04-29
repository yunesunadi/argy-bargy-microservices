import httpx
from fastapi import HTTPException, status

from ..config import settings


def fetch_user(user_id: int) -> dict:
  url = f"{settings.user_service_base_url.rstrip('/')}/users/{user_id}"

  try:
    with httpx.Client(timeout=5.0) as client:
      response = client.get(url)
  except httpx.RequestError as exc:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail=f"User service unreachable: {exc}",
    ) from exc

  if response.status_code == status.HTTP_404_NOT_FOUND:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"User with id {user_id} does not exist",
    )
  
  try:
    response.raise_for_status()
  except httpx.HTTPStatusError as exc:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"User service error: {exc}",
    ) from exc

  return response.json()
