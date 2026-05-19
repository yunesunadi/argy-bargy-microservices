from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from ..core.templates import templates
from ..oauth2 import is_authenticated_request, get_current_user
from ..clients.user_client import fetch_users, fetch_user, auth_service_register, auth_service_login
from ..clients.question_client import fetch_questions_by_author, fetch_questions, fetch_questions_by_ids
from ..clients.answer_client import fetch_answers_by_author, fetch_answer_stats_by_question_ids, fetch_answers_by_ids
from ..clients.interaction_client import fetch_votes_stats_by_entity_ids, fetch_comments_by_entity_and_user_id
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

def get_profile_data(user: dict):
  errors = []

  try:
    questions = fetch_questions_by_author(author_id=user["id"])
    all_question_titles = {q["id"]: q["title"] for q in fetch_questions()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")
  
  if not questions:
    return [], [], errors

  try:
    answers = fetch_answers_by_author(author_id=user["id"])
    answer_stats_raw_for_questions = fetch_answer_stats_by_question_ids(question_ids=[q["id"] for q in questions])
    answer_stats_for_questions = {int(k): v for k, v in answer_stats_raw_for_questions.items()}

    if len(answers) > 0:
      answer_stats_raw_for_answers = fetch_answer_stats_by_question_ids(question_ids=[a["question_id"] for a in answers])
      answer_stats_for_answers = {int(k): v for k, v in answer_stats_raw_for_answers.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  question_ids = [q["id"] for q in questions]
  answer_ids = [a["id"] for a in answers]
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}
    
  try:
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

  if len(answers) > 0:
    for answer in answers:
      answer["vote_stats"] = answer_votes_stats.get(answer["id"], default_vote_stats)
      answer["question_title"] = all_question_titles.get(answer["question_id"], "")
      answer["is_accepted"] = answer_stats_for_answers.get(answer["question_id"], {}).get("has_right_answer", False)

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
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="users/profile.html", context={
      "toast": {
        "type": "error",
        "message": f"user-service failed: {exc}",
      },
    })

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

def get_user_questions_data(user: dict):
  errors = []

  try:
    questions = fetch_questions_by_author(author_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"question-service failed: {exc}")

  if not questions:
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
def get_profile_questions(request: Request):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your profile.",
      },
    })

  page_path = "users/user-questions.html"
  user = get_current_user(request)

  questions, errors = get_user_questions_data(user)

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
      "total": len(questions),
      "per_page": 5,
      "page": 1,
    },
  )


@router.get("/users/view/{user_id}/questions", response_class=HTMLResponse)
def get_user_questions(request: Request, user_id: int):
  page_path = "users/user-questions.html"

  try:
    user = fetch_user(user_id=user_id)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="users/user-questions.html", context={
      "toast": {
        "type": "error",
        "message": f"user-service failed: {exc}",
      },
    })

  questions, errors = get_user_questions_data(user)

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
      "total": len(questions),
      "per_page": 5,
      "page": 1,
    },
  )

def get_user_answers_data(user: dict):
  errors = []

  try:
    answers = fetch_answers_by_author(author_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  if not answers:
    return [], errors

  try:
    answer_stats_raw_for_answers = fetch_answer_stats_by_question_ids(question_ids=[a["question_id"] for a in answers])
    answer_stats_for_answers = {int(k): v for k, v in answer_stats_raw_for_answers.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  answer_ids = [a["id"] for a in answers]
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
    answer["is_accepted"] = answer_stats_for_answers.get(answer["question_id"], {}).get("has_right_answer", False)

  return answers, errors

@router.get("/users/profile/answers", response_class=HTMLResponse)
def get_profile_answers(request: Request):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your profile.",
      },
    })

  page_path = "users/user-answers.html"
  user = get_current_user(request)

  answers, errors = get_user_answers_data(user)
  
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
      "total": len(answers),
      "per_page": 5,
      "page": 1,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/answers", response_class=HTMLResponse)
def get_user_answers(request: Request, user_id: int):
  page_path = "users/user-answers.html"

  try:
    user = fetch_user(user_id=user_id)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="users/user-answers.html", context={
      "toast": {
        "type": "error",
        "message": f"user-service failed: {exc}",
      },
    })

  answers, errors = get_user_answers_data(user)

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
      "total": len(answers),
      "per_page": 5,
      "page": 1,
      "toast": toast,
    },
  )

def get_user_question_comments_data(user: dict):
  errors = []
  comments = []
  comment_questions = []

  try:
    comments = fetch_comments_by_entity_and_user_id(entity="question", user_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  if not comments:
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
def get_profile_question_comments(request: Request):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your profile.",
      },
    })

  page_path = "users/user-question-comments.html"
  user = get_current_user(request)

  comment_questions, errors = get_user_question_comments_data(user)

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
      "total": len(comment_questions),
      "per_page": 5,
      "page": 1,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/question-comments", response_class=HTMLResponse)
def get_user_question_comments(request: Request, user_id: int):
  page_path = "users/user-question-comments.html"

  try:
    user = fetch_user(user_id=user_id)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="users/user-question-comments.html", context={
      "toast": {
        "type": "error",
        "message": f"user-service failed: {exc}",
      },
    })

  comment_questions, errors = get_user_question_comments_data(user)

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
      "total": len(comment_questions),
      "per_page": 5,
      "page": 1,
      "toast": toast,
    },
  )

def get_user_answer_comments_data(user: dict):
  errors = []
  comments = []
  comment_answers = []

  try:
    comments = fetch_comments_by_entity_and_user_id(entity="answer", user_id=user["id"])
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  if not comments:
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
    answer_stats_raw_for_answers = fetch_answer_stats_by_question_ids(question_ids=[a["question_id"] for a in comment_answers])
    answer_stats_for_answers = {int(k): v for k, v in answer_stats_raw_for_answers.items()}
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
    ca["is_accepted"] = answer_stats_for_answers.get(ca["id"], {}).get("has_right_answer", False)

  return comment_answers, errors

@router.get("/users/profile/answer-comments", response_class=HTMLResponse)
def get_profile_answer_comments(request: Request):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to view your profile.",
      },
    })

  page_path = "users/user-answer-comments.html"
  user = get_current_user(request)

  comment_answers, errors = get_user_answer_comments_data(user)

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
      "total": len(comment_answers),
      "per_page": 5,
      "page": 1,
      "toast": toast,
    },
  )

@router.get("/users/view/{user_id}/answer-comments", response_class=HTMLResponse)
def get_user_answer_comments(request: Request, user_id: int):
  page_path = "users/user-answer-comments.html"

  try:
    user = fetch_user(user_id=user_id)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="users/user-answer-comments.html", context={
      "toast": {
        "type": "error",
        "message": f"user-service failed: {exc}",
      },
    })

  comment_answers, errors = get_user_answer_comments_data(user)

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
      "total": len(comment_answers),
      "per_page": 5,
      "page": 1,
      "toast": toast,
    },
  )
