from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from ..core.templates import templates
from ..oauth2 import is_authenticated_request, get_current_user, optional_access_token
from ..clients.user_client import fetch_users, fetch_user, auth_service_register, auth_service_login, update_user, update_user_email, update_user_password
from ..clients.question_client import fetch_questions_by_author, fetch_questions, fetch_questions_by_ids, fetch_tags, update_question, fetch_question_detail
from ..clients.answer_client import fetch_answers_by_author, fetch_answer_stats_by_question_ids, fetch_answers_by_ids, update_answer, fetch_answer_by_id, fetch_right_answers_by_user_id, fetch_right_answers_by_answer_ids
from ..clients.interaction_client import fetch_votes_stats_by_entity_ids, fetch_comments_by_entity_and_user_id, delete_comment, fetch_votes_by_entity_and_user_id, fetch_bookmarks_by_user_id, fetch_bookmarks_stats_by_question_ids
from ..utils import paginate_list
import httpx
import re
import json

router = APIRouter(tags=["pages"])

def render_user_lookup_error(request: Request, exc: Exception):
  if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 404:
    message = "User not found."
  else:
    message = f"user-service failed: {exc}"
  return templates.TemplateResponse(request=request, name="users/index.html", context={
    "users": [],
    "page": 1,
    "per_page": 5,
    "total": 0,
    "search": "",
    "toast": {"type": "error", "message": message},
  })

def render_user_unavailable(request: Request):
  return templates.TemplateResponse(request=request, name="auth/login.html", context={
    "toast": {
      "type": "error",
      "message": "Could not load your account from user-service. Please try again or log in again.",
    },
  })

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
        "message": "Email is already registered"
          if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 409
          else f"Failed to register user: {exc}",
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
        "message": "Invalid credentials"
          if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (401, 404)
          else f"Failed to login: {exc}",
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

def fetch_accepted_answer_ids(answer_ids: list[int]) -> set[int]:
  if not answer_ids:
    return set()
  return {int(r["answer_id"]) for r in fetch_right_answers_by_answer_ids(answer_ids=answer_ids)}

def get_profile_data(user: dict):
  errors = []
  questions: list = []
  answers: list = []
  all_question_titles: dict = {}
  answer_stats_for_questions: dict = {}
  accepted_answer_ids: set = set()
  question_votes_stats: dict = {}
  answer_votes_stats: dict = {}

  try:
    questions = fetch_questions_by_author(author_id=user["id"])
    all_question_titles = {q["id"]: q["title"] for q in fetch_questions()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  question_ids = [q["id"] for q in questions]

  try:
    answers = fetch_answers_by_author(author_id=user["id"])
    if len(questions) > 0:
      answer_stats_raw_for_questions = fetch_answer_stats_by_question_ids(question_ids=question_ids)
      answer_stats_for_questions = {int(k): v for k, v in answer_stats_raw_for_questions.items()}
    accepted_answer_ids = fetch_accepted_answer_ids([a["id"] for a in answers])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  answer_ids = [a["id"] for a in answers]
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}

  try:
    if len(questions) > 0:
      question_votes_raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=question_ids)
      question_votes_stats = {int(k): v for k, v in question_votes_raw.get("question", {}).items()}

    if len(answers) > 0:
      answer_votes_raw = fetch_votes_stats_by_entity_ids(entity="answer", entity_ids=answer_ids)
      answer_votes_stats = {int(k): v for k, v in answer_votes_raw.get("answer", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  for question in questions:
    question["vote_stats"] = question_votes_stats.get(question["id"], default_vote_stats)
    question["has_right_answer"] = answer_stats_for_questions.get(question["id"], {}).get("has_right_answer", False)

  for answer in answers:
    answer["vote_stats"] = answer_votes_stats.get(answer["id"], default_vote_stats)
    answer["question_title"] = all_question_titles.get(answer["question_id"], "")
    answer["is_accepted"] = answer["id"] in accepted_answer_ids

  return questions, answers, errors


@router.get("/users/profile", response_class=HTMLResponse)
def get_profile_page(request: Request):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your profile.",
      },
    })

  page_path = "users/profile.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  questions, answers, errors = get_profile_data(user)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "Profile fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "questions": questions,
      "answers": answers,
      "question_count": len(questions),
      "answer_count": len(answers),
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}", response_class=HTMLResponse)
def get_user_profile(request: Request, user_id: int):
  page_path = "users/profile.html"

  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  questions, answers, errors = get_profile_data(user)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "Profile fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "questions": questions,
      "answers": answers,
      "question_count": len(questions),
      "answer_count": len(answers),
      "toast": toast,
    },
  )

@router.get("/users/profile/edit", response_class=HTMLResponse)
def get_profile_edit_page(request: Request):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(
      request=request,
      name="auth/login.html",
      context={
        "toast": {
          "type": "error",
          "message": "You must be logged in to edit your profile.",
        },
      },
    )

  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  return templates.TemplateResponse(
    request=request,
    name="users/edit.html",
    context={
      "user": user,
      "is_own_profile": True,
      "toast": {
        "type": "success",
        "message": "Profile fetched successfully.",
      },
    },
  )

@router.post("/users/profile/update", response_class=HTMLResponse)
async def edit_profile(request: Request):
  form = await request.form()
  
  user = {
    "name": form["name"],
    "location": form["location"],
    "position": form["position"],
    "about_me": form["about_me"],
    "website": form["website"],
    "x": form["x"],
    "github": form["github"],
  }

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=303,
    )

  if not user["name"].strip():
    return templates.TemplateResponse(
      request=request,
      name="users/edit.html",
      context={
        "user": get_current_user(request),
        "toast": {
          "type": "error",
          "message": "Name is required",
        },
      },
    )

  try:
    update_user(user, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="users/edit.html",
      context={
        "user": get_current_user(request),
        "toast": {
          "type": "error",
          "message": f"Failed to update user: {exc}",
        },
      },
    )

  return RedirectResponse(url="/users/profile/edit", status_code=303)

@router.post("/users/profile/update/email", response_class=HTMLResponse)
async def edit_profile_email(request: Request):
  form = await request.form()

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=303,
    )
  
  if not form["email"]:
    return templates.TemplateResponse(
      request=request,
      name="users/edit.html",
      context={
        "user": get_current_user(request),
        "toast": {
          "type": "error",
          "message": "Email is required",
        },
      },
    )
  
  try:
    update_user_email({ "email": form["email"] }, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="users/edit.html",
      context={
        "user": get_current_user(request),
        "toast": {
          "type": "error",
          "message": f"Failed to update user email: {exc}",
        },
      },
    )

  return RedirectResponse(url="/users/profile/edit", status_code=303)

@router.post("/users/profile/update/password", response_class=HTMLResponse)
async def edit_profile_password(request: Request):
  form = await request.form()
  old_password = form["old_password"]
  password = form["password"]
  confirm_password = form["confirm_password"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=303,
    )
  
  errors = []

  if not old_password:
    errors.append("Current password is required")

  if not password:
    errors.append("New password is required")
  elif len(password) < 8:
    errors.append("New password must be at least 8 characters long")

  if password != confirm_password:
    errors.append("New password and confirm password do not match")

  if errors:
    return templates.TemplateResponse(
      request=request,
      name="users/edit.html",
      context={
        "user": get_current_user(request),
        "toast": {
          "type": "error",
          "message": " | ".join(errors),
        },
      },
    )

  try:
    update_user_password({ "password": password, "old_password": old_password }, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="users/edit.html",
      context={
        "user": get_current_user(request),
        "toast": {
          "type": "error",
          "message": f"Failed to update user password: {exc}",
        },
      },
    )

  return RedirectResponse(url="/users/profile/edit", status_code=303)

def get_user_questions_data(user: dict):
  errors = []
  questions: list = []
  answer_stats_for_questions: dict = {}
  question_votes_stats: dict = {}

  try:
    questions = fetch_questions_by_author(author_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  if len(questions) == 0:
    return [], errors

  question_ids = [q["id"] for q in questions]
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}

  try:
    answer_stats_raw_for_questions = fetch_answer_stats_by_question_ids(question_ids=[q["id"] for q in questions])
    answer_stats_for_questions = {int(k): v for k, v in answer_stats_raw_for_questions.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    question_votes_raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=question_ids)
    question_votes_stats = {int(k): v for k, v in question_votes_raw.get("question", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  for question in questions:
    question["vote_stats"] = question_votes_stats.get(question["id"], default_vote_stats)
    question["has_right_answer"] = answer_stats_for_questions.get(question["id"], {}).get("has_right_answer", False)
  
  return questions, errors

@router.get("/users/profile/questions", response_class=HTMLResponse)
def get_profile_questions(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your questions.",
      },
    })

  page_path = "users/user-questions.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  questions, errors = get_user_questions_data(user)
  questions, total = paginate_list(questions, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's questions fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "questions": questions,
      "toast": toast,
      "total": total,
      "per_page": per_page,
      "page": page,
    },
  )


@router.get("/users/view/{user_id}/questions", response_class=HTMLResponse)
def get_user_questions(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-questions.html"

  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  questions, errors = get_user_questions_data(user)
  questions, total = paginate_list(questions, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's questions fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "questions": questions,
      "toast": toast,
      "total": total,
      "per_page": per_page,
      "page": page,
    },
  )

@router.get("/users/profile/questions/detail/{id}", response_class=HTMLResponse)
def get_question_detail(request: Request, id: int):
  return render_profile_question_detail(request, id)

def render_profile_question_detail(request: Request, id: int, toast: dict | None = None):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your question details.",
      },
    })

  page_path = "users/question-detail.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  try:
    question = fetch_question_detail(id=id)
    tags = fetch_tags()
    selected_tag_ids = [tag["id"] for tag in question["tags"]]
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": f"question-service failed: {exc}",
      },
    })

  if question["author_id"] != user["id"]:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": "You are not authorized to edit this question.",
      },
    })

  return templates.TemplateResponse(request=request, name=page_path, context={
    "user": user,
    "question": question,
    "tags_json": json.dumps(tags),
    "selected_tag_ids": selected_tag_ids,
    "toast": toast,
  })

@router.post("/users/profile/questions/detail/{id}", response_class=HTMLResponse)
async def edit_question(request: Request, id: int):
  form = await request.form()
  title = form["title"]
  body = form["body"]
  tags_json = form["tags_json"]
  tags_raw = json.loads(tags_json) if tags_json else []
  tag_ids = [int(t) for t in tags_raw]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=303,
    )

  input_errors = []

  if not title:
    input_errors.append("Title is required")

  if not body:
    input_errors.append("Body is required")

  if not tag_ids:
    input_errors.append("Tags are required")
  
  if len(tag_ids) > 4:
    input_errors.append("You can only add up to 4 tags")

  if input_errors:
    return render_profile_question_detail(request, id, toast={"type": "error", "message": " | ".join(input_errors)})

  try:
    update_question(id=id, title=title, body=body, tags=tag_ids, access_token=token)
  except Exception as exc:
    return render_profile_question_detail(request, id, toast={"type": "error", "message": f"Failed to update question: {exc}"})

  return RedirectResponse(url=f"/users/profile/questions", status_code=303)

def get_user_answers_data(user: dict):
  errors = []
  answers: list = []
  accepted_answer_ids: set = set()
  answer_votes_stats: dict = {}
  all_question_titles: dict = {}

  try:
    answers = fetch_answers_by_author(author_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  if len(answers) == 0:
    return [], errors

  answer_ids = [a["id"] for a in answers]

  try:
    accepted_answer_ids = fetch_accepted_answer_ids(answer_ids)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}

  try:
    answer_votes_raw = fetch_votes_stats_by_entity_ids(entity="answer", entity_ids=answer_ids)
    answer_votes_stats = {int(k): v for k, v in answer_votes_raw.get("answer", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  try:
    all_question_titles = {q["id"]: q["title"] for q in fetch_questions()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  for answer in answers:
    answer["vote_stats"] = answer_votes_stats.get(answer["id"], default_vote_stats)
    answer["question_title"] = all_question_titles.get(answer["question_id"], "")
    answer["is_accepted"] = answer["id"] in accepted_answer_ids

  return answers, errors

@router.get("/users/profile/answers", response_class=HTMLResponse)
def get_profile_answers(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your answers.",
      },
    })

  page_path = "users/user-answers.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  answers, errors = get_user_answers_data(user)
  answers, total = paginate_list(answers, page, per_page)
  
  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answers fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "answers": answers,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/answers", response_class=HTMLResponse)
def get_user_answers(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-answers.html"

  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  answers, errors = get_user_answers_data(user)
  answers, total = paginate_list(answers, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answers fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "answers": answers,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/profile/answers/detail/{answer_id}", response_class=HTMLResponse)
def get_answer_detail(request: Request, answer_id: int):
  return render_profile_answer_detail(request, answer_id)

def render_profile_answer_detail(request: Request, answer_id: int, toast: dict | None = None):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your answer details.",
      },
    })

  page_path = "users/answer-detail.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  try:
    answer = fetch_answer_by_id(id=answer_id)
    question = fetch_question_detail(id=answer["question_id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": f"Failed to fetch answer details: {exc}",
      },
    })

  if answer["author_id"] != user["id"]:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": "You are not authorized to edit this answer.",
      },
    })

  return templates.TemplateResponse(request=request, name=page_path, context={
     "user": user,
     "answer": answer,
     "question_title": question["title"],
     "toast": toast,
  })

@router.post("/users/profile/answers/detail/{answer_id}", response_class=HTMLResponse)
async def update_question_answer(request: Request, answer_id: int):
  form = await request.form()
  body = form["body"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=303,
    )

  input_errors = []

  if not body:
    input_errors.append("Body is required")

  if input_errors:
    return render_profile_answer_detail(request, answer_id, toast={"type": "error", "message": " | ".join(input_errors)})

  try:
    update_answer(id=answer_id, body=body, access_token=token)
  except Exception as exc:
    return render_profile_answer_detail(request, answer_id, toast={"type": "error", "message": f"Failed to update question answer: {exc}"})

  return RedirectResponse(url=f"/users/profile/answers", status_code=303)

def get_user_question_comments_data(user: dict):
  errors = []
  comments = []
  comment_questions = []
  question_votes_stats: dict = {}
  answer_stats_for_questions: dict = {}

  try:
    comments = fetch_comments_by_entity_and_user_id(entity="question", user_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  if len(comments) == 0:
    return [], errors

  try:
    comment_questions = fetch_questions_by_ids([c["entity_id"] for c in comments])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  try:
    question_votes_raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=[q["id"] for q in comment_questions])
    question_votes_stats = {int(k): v for k, v in question_votes_raw.get("question", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  try:
    answer_stats_raw_for_questions = fetch_answer_stats_by_question_ids(question_ids=[q["id"] for q in comment_questions])
    answer_stats_for_questions = {int(k): v for k, v in answer_stats_raw_for_questions.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}

  for cq in comment_questions:
    cq["comment_id"] = next((c["id"] for c in comments if c["entity_id"] == cq["id"]), None)
    cq["comment_body"] = next((c["body"] for c in comments if c["entity_id"] == cq["id"]), "")
    cq["vote_stats"] = question_votes_stats.get(cq["id"], default_vote_stats)
    cq["has_right_answer"] = answer_stats_for_questions.get(cq["id"], {}).get("has_right_answer", False)

  return comment_questions, errors

@router.get("/users/profile/question-comments", response_class=HTMLResponse)
def get_profile_question_comments(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your question comments.",
      },
    })

  page_path = "users/user-question-comments.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  comment_questions, errors = get_user_question_comments_data(user)
  comment_questions, total = paginate_list(comment_questions, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's question comments fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "comment_questions": comment_questions,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/question-comments", response_class=HTMLResponse)
def get_user_question_comments(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-question-comments.html"

  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  comment_questions, errors = get_user_question_comments_data(user)
  comment_questions, total = paginate_list(comment_questions, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's question comments fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "comment_questions": comment_questions,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.post("/users/profile/question-comments/detail/{comment_id}")
def delete_question_comment(request: Request, comment_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_comment(id=comment_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete question comment: {exc}"}, status_code=500)

  return RedirectResponse(url=f"/users/profile/question-comments", status_code=303)

def get_user_answer_comments_data(user: dict):
  errors = []
  comments = []
  comment_answers = []
  answer_votes_stats: dict = {}
  accepted_answer_ids: set = set()
  all_question_titles: dict = {}

  try:
    comments = fetch_comments_by_entity_and_user_id(entity="answer", user_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  if len(comments) == 0:
    return [], errors

  try:
    comment_answers = fetch_answers_by_ids([c["entity_id"] for c in comments])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    answer_votes_raw = fetch_votes_stats_by_entity_ids(entity="answer", entity_ids=[a["id"] for a in comment_answers])
    answer_votes_stats = {int(k): v for k, v in answer_votes_raw.get("answer", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  try:
    accepted_answer_ids = fetch_accepted_answer_ids([a["id"] for a in comment_answers])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    all_question_titles = {q["id"]: q["title"] for q in fetch_questions()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}

  for ca in comment_answers:
    ca["comment_id"] = next((c["id"] for c in comments if c["entity_id"] == ca["id"]), None)
    ca["comment_body"] = next((c["body"] for c in comments if c["entity_id"] == ca["id"]), "")
    ca["question_title"] = all_question_titles.get(ca["question_id"], "")
    ca["vote_stats"] = answer_votes_stats.get(ca["id"], default_vote_stats)
    ca["is_accepted"] = ca["id"] in accepted_answer_ids

  return comment_answers, errors

@router.get("/users/profile/answer-comments", response_class=HTMLResponse)
def get_profile_answer_comments(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your answer comments.",
      },
    })

  page_path = "users/user-answer-comments.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  comment_answers, errors = get_user_answer_comments_data(user)
  comment_answers, total = paginate_list(comment_answers, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answer comments fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "comment_answers": comment_answers,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/answer-comments", response_class=HTMLResponse)
def get_user_answer_comments(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-answer-comments.html"

  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  comment_answers, errors = get_user_answer_comments_data(user)
  comment_answers, total = paginate_list(comment_answers, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answer comments fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "comment_answers": comment_answers,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.post("/users/profile/answer-comments/detail/{comment_id}")
def delete_answer_comment(request: Request, comment_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_comment(id=comment_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete answer comment: {exc}"}, status_code=500)

  return RedirectResponse(url=f"/users/profile/answer-comments", status_code=303)

def get_user_question_votes_data(user: dict, vote_type: str):
  errors = []
  question_votes = []
  vote_stats: dict = {}
  questions_data: dict = {}
  answer_stats_for_questions: dict = {}

  try:
    question_votes_raw = fetch_votes_by_entity_and_user_id(entity="question", user_id=user["id"])
    question_votes = [qv for qv in question_votes_raw if qv["type"] == vote_type]
  except Exception as exc:
    errors.append(f"interaction-service failed: {exc}")

  if len(question_votes) == 0:
    return [], errors

  try:
    vote_stats = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=[v["entity_id"] for v in question_votes])
    vote_stats = {int(k): v for k, v in vote_stats.get("question", {}).items()}
  except Exception as exc:
    errors.append(f"interaction-service failed: {exc}")

  try:
    questions = fetch_questions_by_ids([v["entity_id"] for v in question_votes])
    questions_data = {q["id"]: q for q in questions}
  except Exception as exc:
    errors.append(f"question-service failed: {exc}")

  try:
    answer_stats_raw_for_questions = fetch_answer_stats_by_question_ids(question_ids=[v["entity_id"] for v in question_votes])
    answer_stats_for_questions = {int(k): v for k, v in answer_stats_raw_for_questions.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  questions_result = []
  votes = []

  for vu in question_votes:
    q = questions_data.get(vu["entity_id"], {"id": vu["entity_id"]})
    q["has_right_answer"] = answer_stats_for_questions.get(vu["entity_id"], {}).get("has_right_answer", False)
    q["vote_stats"] = vote_stats.get(vu["entity_id"], {"upvotes_count": 0, "downvotes_count": 0})
    questions_result.append(q)

  for vote in question_votes:
    vote_info = {
      "id": vote["id"],
      "question": next((question for question in questions_result if question["id"] == vote["entity_id"]), None),
      "created_at": vote["created_at"],
    }
    votes.append(vote_info)

  return votes, errors


@router.get("/users/profile/question-upvotes", response_class=HTMLResponse)
def get_profile_question_upvotes(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your question upvotes.",
      },
    })

  page_path = "users/user-question-upvotes.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  upvotes, errors = get_user_question_votes_data(user, vote_type="up")
  upvotes, total = paginate_list(upvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's question upvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "upvotes": upvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/question-upvotes", response_class=HTMLResponse)
def get_user_question_upvotes(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-question-upvotes.html"
  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  upvotes, errors = get_user_question_votes_data(user, vote_type="up")
  upvotes, total = paginate_list(upvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's question upvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "upvotes": upvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/profile/question-downvotes", response_class=HTMLResponse)
def get_profile_question_downvotes(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your question downvotes.",
      },
    })

  page_path = "users/user-question-downvotes.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  downvotes, errors = get_user_question_votes_data(user, vote_type="down")
  downvotes, total = paginate_list(downvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's question downvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "downvotes": downvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/question-downvotes", response_class=HTMLResponse)
def get_user_question_downvotes(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-question-downvotes.html"
  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  downvotes, errors = get_user_question_votes_data(user, vote_type="down")
  downvotes, total = paginate_list(downvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's question downvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "downvotes": downvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

def get_user_answer_votes_data(user: dict, vote_type: str):
  errors = []
  answer_votes = []
  vote_stats: dict = {}
  answers: list = []
  accepted_answer_ids: set = set()
  questions_data: dict = {}

  try:
    answer_votes_raw = fetch_votes_by_entity_and_user_id(entity="answer", user_id=user["id"])
    answer_votes = [qv for qv in answer_votes_raw if qv["type"] == vote_type]
  except Exception as exc:
    errors.append(f"interaction-service failed: {exc}")

  if len(answer_votes) == 0:
    return [], errors

  try:
    vote_stats = fetch_votes_stats_by_entity_ids(entity="answer", entity_ids=[v["entity_id"] for v in answer_votes])
    vote_stats = {int(k): v for k, v in vote_stats.get("answer", {}).items()}
  except Exception as exc:
    errors.append(f"interaction-service failed: {exc}")
  
  try:
    answers = fetch_answers_by_ids([v["entity_id"] for v in answer_votes])
    accepted_answer_ids = fetch_accepted_answer_ids([a["id"] for a in answers])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    questions = fetch_questions_by_ids([a["question_id"] for a in answers])
    questions_data = {answer["id"]: q for answer in answers for q in questions if q["id"] == answer["question_id"]}
  except Exception as exc:
    errors.append(f"question-service failed: {exc}")

  answers_result = []
  votes = []

  for av in answer_votes:
    a = next((answer for answer in answers if answer["id"] == av["entity_id"]), {"id": av["entity_id"]})
    a["question"] = questions_data.get(av["entity_id"], {})
    a["is_accepted"] = av["entity_id"] in accepted_answer_ids
    a["vote_stats"] = vote_stats.get(av["entity_id"], {"upvotes_count": 0, "downvotes_count": 0})
    answers_result.append(a)

  for vote in answer_votes:
    vote_info = {
      "id": vote["id"],
      "answer": next((answer for answer in answers_result if answer["id"] == vote["entity_id"]), None),
      "created_at": vote["created_at"],
    }
    votes.append(vote_info)
  
  return votes, errors

@router.get("/users/profile/answer-upvotes", response_class=HTMLResponse)
def get_profile_answer_upvotes(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your answer upvotes.",
      },
    })

  page_path = "users/user-answer-upvotes.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  upvotes, errors = get_user_answer_votes_data(user, vote_type="up")
  upvotes, total = paginate_list(upvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answer upvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "upvotes": upvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/answer-upvotes", response_class=HTMLResponse)
def get_user_answer_upvotes(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-answer-upvotes.html"
  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  upvotes, errors = get_user_answer_votes_data(user, vote_type="up")
  upvotes, total = paginate_list(upvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answer upvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "upvotes": upvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/profile/answer-downvotes", response_class=HTMLResponse)
def get_profile_answer_downvotes(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your answer downvotes.",
      },
    })

  page_path = "users/user-answer-downvotes.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  downvotes, errors = get_user_answer_votes_data(user, vote_type="down")
  downvotes, total = paginate_list(downvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answer downvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "downvotes": downvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/answer-downvotes", response_class=HTMLResponse)
def get_user_answer_downvotes(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-answer-downvotes.html"
  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  downvotes, errors = get_user_answer_votes_data(user, vote_type="down")
  downvotes, total = paginate_list(downvotes, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's answer downvotes fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "downvotes": downvotes,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

def get_user_bookmarks_data(user: dict):
  errors = []
  bookmarks = []
  questions: list = []
  questions_data: dict = {}
  answer_stats_for_questions: dict = {}

  try:
    bookmarks = fetch_bookmarks_by_user_id(user_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  if len(bookmarks) == 0:
    return [], errors

  try:
    questions = fetch_questions_by_ids(ids=[b["question_id"] for b in bookmarks])
    questions_data = {q["id"]: q for q in questions}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}
  default_bookmark_stats = {"bookmarks_count": 0}
  question_votes_stats = {}
  bookmark_stats = {}

  try:
    answer_stats_raw_for_questions = fetch_answer_stats_by_question_ids(question_ids=[q["id"] for q in questions])
    answer_stats_for_questions = {int(k): v for k, v in answer_stats_raw_for_questions.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    question_votes_raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=[q["id"] for q in questions])
    question_votes_stats = {int(k): v for k, v in question_votes_raw.get("question", {}).items()}
    bookmarks_raw = fetch_bookmarks_stats_by_question_ids(question_ids=[q["id"] for q in questions])
    bookmark_stats = {int(k): v for k, v in bookmarks_raw.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  for question in questions:
    question["vote_stats"] = question_votes_stats.get(question["id"], default_vote_stats)
    question["has_right_answer"] = answer_stats_for_questions.get(question["id"], {}).get("has_right_answer", False)
    question["answers_count"] = answer_stats_for_questions.get(question["id"], {}).get("answers_count", 0)
    question["bookmark_stats"] = bookmark_stats.get(question["id"], default_bookmark_stats)

  for bookmark in bookmarks:
    bookmark["question"] = questions_data.get(bookmark["question_id"], {})

  return bookmarks, errors

@router.get("/users/profile/bookmarks", response_class=HTMLResponse)
def get_profile_bookmarks(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your bookmarks.",
      },
    })

  page_path = "users/user-bookmarks.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  bookmarks, errors = get_user_bookmarks_data(user)
  bookmarks, total = paginate_list(bookmarks, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's bookmarks fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "bookmarks": bookmarks,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/bookmarks", response_class=HTMLResponse)
def get_user_bookmarks(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-bookmarks.html"
  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  bookmarks, errors = get_user_bookmarks_data(user)
  bookmarks, total = paginate_list(bookmarks, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's bookmarks fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "bookmarks": bookmarks,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

def get_user_right_answers_data(user: dict):
  errors = []
  right_answers = []

  try:
    right_answers = fetch_right_answers_by_user_id(user_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  if len(right_answers) == 0:
    return [], errors
  
  try:
    answers = fetch_answers_by_ids(ids=[a["answer_id"] for a in right_answers])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  right_answers_result = []
  questions_data = {}
  question_votes_stats = {}
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}

  try:
    questions = fetch_questions_by_ids(ids=[a["question_id"] for a in answers])
    questions_data = {q["id"]: q for q in questions}
    question_votes_raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=[q["id"] for q in questions])
    question_votes_stats = {int(k): v for k, v in question_votes_raw.get("question", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  for right_answer in right_answers:
    question_id = next((a["question_id"] for a in answers if a["id"] == right_answer["answer_id"]), None)
    right_answer["question"] = questions_data.get(question_id, {})
    right_answer["question"]["vote_stats"] = question_votes_stats.get(question_id, default_vote_stats)
    right_answers_result.append(right_answer)

  return right_answers_result, errors

@router.get("/users/profile/right-answers", response_class=HTMLResponse)
def get_profile_right_answers(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your right answers.",
      },
    })

  page_path = "users/user-right-answers.html"
  user = get_current_user(request)
  if user is None:
    return render_user_unavailable(request)

  right_answers, errors = get_user_right_answers_data(user)
  right_answers, total = paginate_list(right_answers, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's right answers fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": True,
      "right_answers": right_answers,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/right-answers", response_class=HTMLResponse)
def get_user_right_answers(
  request: Request,
  user_id: int,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
):
  page_path = "users/user-right-answers.html"
  try:
    user = fetch_user(user_id=user_id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return render_user_lookup_error(request, exc)

  right_answers, errors = get_user_right_answers_data(user)
  right_answers, total = paginate_list(right_answers, page, per_page)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "User's right answers fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "user": user,
      "is_own_profile": False,
      "right_answers": right_answers,
      "total": total,
      "per_page": per_page,
      "page": page,
      "toast": toast,
    },
  )
