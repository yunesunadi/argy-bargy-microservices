from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from ..core.templates import templates
from ..clients.user_client import fetch_users
from ..clients.question_client import fetch_questions_by_author
from ..clients.answer_client import fetch_answers_by_author
from ..clients.user_client import auth_service_register, auth_service_login
import httpx
import re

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

@router.get("/register", response_class=HTMLResponse)
def get_register_page(request: Request):
  return templates.TemplateResponse(request=request, name="auth/register.html")

@router.post("/register", response_class=HTMLResponse)
async def register_user(request: Request):
  form = await request.form()
  
  user = {
    "name": form["name"],
    "email": form["email"],
    "password": form["password"],
  }
  password_confirmation = form["password_confirmation"]

  input_errors = []

  if not user["name"] or not user["email"] or not user["password"] or not password_confirmation:
    input_errors.append("All fields are required")

  if not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", user["email"]):
    input_errors.append("Invalid email address")

  if len(user["password"]) < 8:
    input_errors.append("Password must be at least 8 characters long")

  if user["password"] != password_confirmation:
    input_errors.append("Passwords do not match")

  if input_errors:
    return templates.TemplateResponse(request=request, name="auth/register.html", context={
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      },
    })

  try:
    auth_response = auth_service_register(user)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name="auth/register.html", context={
      "toast": {
        "type": "error",
        "message": f"Failed to register user: {exc}",
      },
    })

  response = RedirectResponse(url="/questions", status_code=303)

  response.set_cookie(
    key="access_token",
    value=auth_response["access_token"],
    httponly=True
  )

  return response

@router.get("/login", response_class=HTMLResponse)
def get_login_page(request: Request):
  return templates.TemplateResponse(request=request, name="auth/login.html")

@router.post("/login", response_class=HTMLResponse)
async def login_user(request: Request):
  form = await request.form()

  user = {
    "username": form["email"],
    "password": form["password"],
  }

  input_errors = []

  if not user["username"] or not user["password"]:
    input_errors.append("Username and password are required")

  if not re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", user["username"]):
    input_errors.append("Invalid email address")

  if input_errors:
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      },
    })

  try:
    auth_response = auth_service_login(user)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": exc.response.status_code == 401 and "Invalid credentials" or f"Failed to login: {exc}",
      },
    })

  response = RedirectResponse(url="/questions", status_code=303)

  response.set_cookie(
    key="access_token",
    value=auth_response["access_token"],
    httponly=True
  )

  return response

@router.get("/logout", response_class=HTMLResponse)
def logout_user(request: Request):
  response = RedirectResponse(url="/", status_code=303)
  response.delete_cookie(key="access_token")
  return response
