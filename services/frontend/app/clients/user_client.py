import httpx
from typing import List, Any
from ..config import settings


def fetch_user(user_id: int) -> dict:
  url = f"{settings.user_service_base_url.rstrip('/')}/users/{user_id}"
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url)
  response.raise_for_status()
  return response.json()

def fetch_users_info_by_user_ids(user_ids: List[int]) -> List[dict]:
  url = f"{settings.user_service_base_url.rstrip('/')}/users/info_by_user_ids"
  params: dict[str, Any] = {"user_ids": user_ids}
  with httpx.Client(timeout=5.0) as client:
    response = client.get(url, params=params)
  response.raise_for_status()
  return response.json()
