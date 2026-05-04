from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse
from ..core.templates import templates
from ..clients.user_client import fetch_users
from ..clients.question_client import fetch_questions_by_author
from ..clients.answer_client import fetch_answers_by_author
import httpx

router = APIRouter(tags=["pages"])

@router.get("/users", response_class=HTMLResponse)
def users_list(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
  search: str = Query("", alias="search"),
):
  skip = (page - 1) * per_page
  page_path = "users/index.html"

  list_context_base = {
    "users": [],
    "page": page,
    "per_page": per_page,
    "total": 0,
    "search": search,
  }

  try:
    users = fetch_users(limit=per_page, skip=skip, search=search)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      **list_context_base,
      "toast": {
        "type": "error",
        "message": f"user-service failed: {exc}",
      },
    })

  errors = []

  for user in users:
    if "stats" not in user:
      user["stats"] = {
        "questions_count": 0,
        "answers_count": 0,
      }

  try:
    for user in users:
      user["stats"]["questions_count"] = len(fetch_questions_by_author(author_id=user["id"]))
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  try:
    for user in users:
      user["stats"]["answers_count"] = len(fetch_answers_by_author(author_id=user["id"]))
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")
  
  toast = {
    "type": "success" if not errors else "warning",
    "message": "Users fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      **list_context_base,
      "users": users,
      "toast": toast,
    },
  )
