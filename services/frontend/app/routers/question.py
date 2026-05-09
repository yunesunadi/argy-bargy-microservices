import httpx
from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..core.templates import templates
from ..clients.question_client import fetch_questions, fetch_unanswered_questions, fetch_question_detail, fetch_tags, create_question, delete_question, update_question
from ..clients.answer_client import fetch_answer_stats_by_question_ids, fetch_question_ids_list, fetch_answers_by_question_id
from ..clients.interaction_client import fetch_votes_stats_by_entity_ids, fetch_comments_by_entity_ids, fetch_bookmarks_stats_by_question_ids, fetch_bookmark_by_question_and_user_id, fetch_votes_by_entity_and_entity_ids_and_user_id
from ..clients.user_client import fetch_users_info_by_user_ids
from ..oauth2 import get_current_user, optional_access_token
import json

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

@router.get("/questions/detail/{id}", response_class=HTMLResponse)
def question_detail(
  request: Request,
  id: int,
):
  page_path = "questions/detail.html"
  current_user = get_current_user(request)

  try:
    question = fetch_question_detail(id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": f"question-service failed: {exc}",
      },
    })

  errors = []
  default_answer_stats = {"has_right_answer": False, "answers_count": 0}
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}
  default_bookmark_stats = {"bookmarks_count": 0}
  default_author = {"id": 0, "name": "Unknown", "email": "", "created_at": ""}

  try:
    raw = fetch_answer_stats_by_question_ids(question_ids=[id])
    answer_stats = {int(k): v for k, v in raw.items()}

    answers = fetch_answers_by_question_id(question_id=id)
  except Exception as exc:
    errors.append(f"answer-service: {exc}")

  try:
    question_votes_raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=[id])
    vote_stats = {int(k): v for k, v in question_votes_raw.get("question", {}).items()}

    bookmarks_raw = fetch_bookmarks_stats_by_question_ids(question_ids=[id])
    bookmark_stats = {int(k): v for k, v in bookmarks_raw.items()}

    question_comments = []
    answer_comments = []
    answer_vote_stats = {}

    user_bookmark = None
    user_question_upvote = None
    user_question_downvote = None
    user_answer_upvotes = []
    user_answer_downvotes = []

    if current_user:
      user_bookmark = fetch_bookmark_by_question_and_user_id(question_id=id, user_id=current_user["id"])
      user_question_vote = fetch_votes_by_entity_and_entity_ids_and_user_id(entity="question", entity_ids=[id], user_id=current_user["id"])
      user_question_vote = user_question_vote[0] if user_question_vote and len(user_question_vote) > 0 else None
      user_question_upvote = user_question_vote if user_question_vote and user_question_vote["type"] == "up" else None
      user_question_downvote = user_question_vote if user_question_vote and user_question_vote["type"] == "down" else None

      if len(answers) > 0:
        user_answer_votes = fetch_votes_by_entity_and_entity_ids_and_user_id(entity="answer", entity_ids=[answer["id"] for answer in answers], user_id=current_user["id"])
        user_answer_upvotes = { vote["entity_id"]: vote if vote["type"] == "up" else None for vote in user_answer_votes }
        user_answer_downvotes = { vote["entity_id"]: vote if vote["type"] == "down" else None for vote in user_answer_votes }

    question_comments = fetch_comments_by_entity_ids(entity="question", entity_ids=[id])

    if len(answers) > 0:
      answer_votes_raw = fetch_votes_stats_by_entity_ids(entity="answer", entity_ids=[answer["id"] for answer in answers])
      answer_vote_stats = {int(k): v for k, v in answer_votes_raw.get("answer", {}).items()}
      answer_comments = fetch_comments_by_entity_ids(entity="answer", entity_ids=[answer["id"] for answer in answers])

  except Exception as exc:
    errors.append(f"interaction-service: {exc}")

  try:
    question_users = fetch_users_info_by_user_ids(user_ids=[question["author_id"]])
    question_users_info_dict = {user["id"]: user for user in question_users}
    question_comment_users = fetch_users_info_by_user_ids(user_ids=[question_comment["author_id"] for question_comment in question_comments])
    question_comment_users_info_dict = {user["id"]: user for user in question_comment_users}

    if len(answers) > 0:
      answer_users = fetch_users_info_by_user_ids(user_ids=[answer["author_id"] for answer in answers])
      answer_users_info_dict = {user["id"]: user for user in answer_users}
      answer_comment_users = fetch_users_info_by_user_ids(user_ids=[answer_comment["author_id"] for answer_comment in answer_comments])
      answer_comment_users_info_dict = {user["id"]: user for user in answer_comment_users}
  except Exception as exc:
    errors.append(f"user-service: {exc}")

  if len(answers) > 0:
    for answer_comment in answer_comments:
      answer_comment["author"] = answer_comment_users_info_dict.get(answer_comment["author_id"], default_author)

    for answer in answers:
      answer["vote_stats"] = answer_vote_stats.get(answer["id"], default_vote_stats)
      answer["author"] = answer_users_info_dict.get(answer["author_id"], default_author)
      answer["comments"] = answer_comments

  for question_comment in question_comments:
    question_comment["author"] = question_comment_users_info_dict.get(question_comment["author_id"], default_author)
  
  question["answer_stats"] = answer_stats.get(question["id"], default_answer_stats)
  question["vote_stats"] = vote_stats.get(question["id"], default_vote_stats)
  question["bookmark_stats"] = bookmark_stats.get(question["id"], default_bookmark_stats)
  question["author"] = question_users_info_dict.get(question["author_id"], default_author)
  question["comments"] = question_comments
  question["answers"] = answers

  selected_tag_ids = [tag["id"] for tag in question["tags"]]
  tags_json = json.dumps(fetch_tags())

  toast = {
    "type": "success" if not errors else "warning",
    "message": "Question detail fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "question": question,
      "user_bookmark": user_bookmark,
      "user_question_upvote": user_question_upvote,
      "user_question_downvote": user_question_downvote,
      "user_answer_upvotes": user_answer_upvotes,
      "user_answer_downvotes": user_answer_downvotes,
      "selected_tag_ids": selected_tag_ids,
      "tags_json": tags_json,
      "toast": toast,
    }
  )

@router.get("/questions/add", response_class=HTMLResponse)
def get_add_question_page(request: Request):

  tags = fetch_tags()
  tags_json = json.dumps(tags)

  return templates.TemplateResponse(
    request=request, 
    name="questions/add.html",
    context={
      "tags_json": tags_json,
    }
  )

@router.post("/questions/add", response_class=HTMLResponse)
async def add_question(request: Request):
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
      status_code=401,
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
    return templates.TemplateResponse(request=request, name="questions/add.html", context={
      "tags_json": json.dumps(fetch_tags()),
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      },
    })

  try:
    create_question(title=title, body=body, tags=tag_ids, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="questions/add.html",
      context={
        "tags_json": json.dumps(fetch_tags()),
        "toast": {
          "type": "error",
          "message": f"Failed to create question: {exc}",
        },
      },
    )

  return RedirectResponse(url="/questions", status_code=303)

@router.post("/questions/update/{id}", response_class=HTMLResponse)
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
      status_code=401,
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
    return templates.TemplateResponse(request=request, name="questions/detail.html", context={
      "tags_json": json.dumps(fetch_tags()),
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      },
    })

  try:
    update_question(id=id, title=title, body=body, tags=tag_ids, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="questions/detail.html", context={
      "tags_json": json.dumps(fetch_tags()),
      "toast": {
        "type": "error",
        "message": f"Failed to update question: {exc}",
      },
    })

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/delete/{id}", response_class=HTMLResponse)
async def remove_question(request: Request, id: int):
  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=401,
    )

  try:
    delete_question(id=id, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="questions/detail.html",
      context={
        "toast": {
          "type": "error",
          "message": f"Failed to delete question: {exc}",
        },
      },
    )

  return RedirectResponse(url="/questions", status_code=303)
