import httpx
from typing import List, Any
from ..config import settings

def fetch_users(
  *,
  limit: int = None,
  skip: int = None,
  search: str = "",
) -> list[dict[str, Any]]:
  url = f"{settings.user_service_base_url.rstrip('/')}/users/"

  params: dict[str, Any] = {}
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

def auth_service_register(user: dict) -> dict:
  url = f"{settings.user_service_base_url.rstrip('/')}/register"
  with httpx.Client(timeout=5.0) as client:
    response = client.post(url, json=user)
  response.raise_for_status()
  return response.json()

def auth_service_login(user: dict) -> dict:
  url = f"{settings.user_service_base_url.rstrip('/')}/login"
  with httpx.Client(timeout=5.0) as client:
    response = client.post(url, data=user)
  response.raise_for_status()
  return response.json()

def update_user(user_data: dict, access_token: str) -> dict:
  url = f"{settings.user_service_base_url.rstrip('/')}/users/"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.put(url, json=user_data, headers=headers)
  response.raise_for_status()
  return response.json()

def update_user_email(user_data: dict, access_token: str) -> dict:
  url = f"{settings.user_service_base_url.rstrip('/')}/users/email"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.put(url, json=user_data, headers=headers)
  response.raise_for_status()
  return response.json()

def update_user_password(user_data: dict, access_token: str) -> dict:
  url = f"{settings.user_service_base_url.rstrip('/')}/users/password"
  headers = {"Authorization": f"Bearer {access_token}"}
  with httpx.Client(timeout=5.0) as client:
    response = client.put(url, json=user_data, headers=headers)
  response.raise_for_status()
  return response.json()
