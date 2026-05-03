import httpx
from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..core.templates import templates
from ..clients.question_client import fetch_questions, fetch_unanswered_questions
from ..clients.answer_client import fetch_answer_stats_by_question_ids, fetch_question_ids_list
from ..clients.interaction_client import fetch_votes_stats_by_entity_ids
from ..clients.user_client import fetch_users_info_by_user_ids

router = APIRouter(tags=["pages"])

@router.get("/", include_in_schema=False)
def home():
  return RedirectResponse(url="/questions", status_code=307)

@router.get("/questions", response_class=HTMLResponse)
def questions_list(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
  search: str = Query("", alias="search"),
):
  skip = (page - 1) * per_page
  page_path = "questions/index.html"

  list_context_base = {
    "questions": [],
    "page": page,
    "per_page": per_page,
    "total": 0,
    "search": search,
  }

  errors = []

  try:
    questions = fetch_questions(limit=per_page, skip=skip, search=search)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(
      request=request,
      name=page_path,
      context={
        **list_context_base,
        "toast": {
          "type": "error",
          "message": f"question-service failed: {exc}",
        },
      },
    )

  question_ids = [q["id"] for q in questions]
  author_ids = list(set(q["author_id"] for q in questions))

  answer_stats = {}
  vote_stats = {}
  users_info_dict = {}

  try:
    raw = fetch_answer_stats_by_question_ids(question_ids=question_ids)
    answer_stats = {int(k): v for k, v in raw.items()}
  except Exception as exc:
    errors.append(f"answer-service: {exc}")

  try:
    raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=question_ids)
    vote_stats = {int(k): v for k, v in raw.get("question", {}).items()}
  except Exception as exc:
    errors.append(f"interaction-service: {exc}")

  try:
    users = fetch_users_info_by_user_ids(user_ids=author_ids)
    users_info_dict = {user["id"]: user for user in users}
  except Exception as exc:
    errors.append(f"user-service: {exc}")

  default_answer_stats = {"has_right_answer": False, "answers_count": 0}
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}
  default_author = {"id": 0, "name": "Unknown", "email": "", "created_at": ""}

  for question in questions:
    question["answer_stats"] = answer_stats.get(question["id"], default_answer_stats)
    question["vote_stats"] = vote_stats.get(question["id"], default_vote_stats)
    question["author"] = users_info_dict.get(question["author_id"], default_author)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "Questions fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request,
    name=page_path,
    context={
      "questions": questions,
      "page": page,
      "per_page": per_page,
      "total": len(questions),
      "search": search,
      "toast": toast,
    },
  )

@router.get("/questions/unanswered", response_class=HTMLResponse)
def unanswered_questions_list(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
  search: str = Query("", alias="search"),
):
  skip = (page - 1) * per_page
  page_path = "questions/unanswered.html"

  list_context_base = {
    "questions": [],
    "page": page,
    "per_page": per_page,
    "total": 0,
    "search": search,
  }

  errors = []

  try:
    all_question_ids_from_answers = fetch_question_ids_list()
    all_question_ids = [q["id"] for q in fetch_questions()]
    question_ids_without_answers = [id for id in all_question_ids if id not in all_question_ids_from_answers]
    questions = fetch_unanswered_questions(ids=question_ids_without_answers, limit=per_page, skip=skip, search=search)

  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(
      request=request,
      name=page_path,
      context={
        **list_context_base,
        "toast": {
          "type": "error",
          "message": f"question-service failed: {exc}",
        },
      },
    )

  question_ids = [q["id"] for q in questions]
  author_ids = list(set(q["author_id"] for q in questions))

  answer_stats = {}
  vote_stats = {}
  users_info_dict = {}

  try:
    raw = fetch_answer_stats_by_question_ids(question_ids=question_ids)
    answer_stats = {int(k): v for k, v in raw.items()}
  except Exception as exc:
    errors.append(f"answer-service: {exc}")

  try:
    raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=question_ids)
    vote_stats = {int(k): v for k, v in raw.get("question", {}).items()}
  except Exception as exc:
    errors.append(f"interaction-service: {exc}")

  try:
    users = fetch_users_info_by_user_ids(user_ids=author_ids)
    users_info_dict = {user["id"]: user for user in users}
  except Exception as exc:
    errors.append(f"user-service: {exc}")

  default_answer_stats = {"has_right_answer": False, "answers_count": 0}
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}
  default_author = {"id": 0, "name": "Unknown", "email": "", "created_at": ""}

  for question in questions:
    question["answer_stats"] = answer_stats.get(question["id"], default_answer_stats)
    question["vote_stats"] = vote_stats.get(question["id"], default_vote_stats)
    question["author"] = users_info_dict.get(question["author_id"], default_author)

  toast = {
    "type": "success" if not errors else "warning",
    "message": "Questions fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request,
    name=page_path,
    context={
      "questions": questions,
      "page": page,
      "per_page": per_page,
      "total": len(questions),
      "search": search,
      "toast": toast,
    },
  )
