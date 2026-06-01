import httpx
from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from ..core.templates import templates
from ..clients.question_client import fetch_questions, fetch_questions_count, fetch_unanswered_questions, fetch_unanswered_questions_count, fetch_question_detail, fetch_tags, create_question, delete_question, update_question
from ..clients.answer_client import fetch_answer_stats_by_question_ids, fetch_question_ids_list, fetch_answers_by_question_id, fetch_answer_by_id, create_answer, update_answer, delete_answer, fetch_right_answers_by_answer_ids, create_right_answer, delete_right_answer
from ..clients.interaction_client import fetch_votes_stats_by_entity_ids, fetch_comments_by_entity_ids, fetch_bookmarks_stats_by_question_ids, fetch_bookmark_by_question_and_user_id, fetch_votes_by_entity_and_entity_ids_and_user_id, create_vote, delete_vote, create_bookmark, delete_bookmark, create_comment, delete_comment
from ..clients.user_client import fetch_users_info_by_user_ids
from ..oauth2 import get_current_user, optional_access_token, verify_access_token, is_authenticated_request
import json

router = APIRouter(tags=["pages"])


def get_vote_ui_data(entity: str, entity_id: int, access_token: str) -> dict:
  user_id = verify_access_token(access_token)
  stats_raw = fetch_votes_stats_by_entity_ids(entity=entity, entity_ids=[entity_id])
  inner = stats_raw.get(entity) or {}
  info = inner.get(entity_id) or inner.get(str(entity_id)) or {"upvotes_count": 0, "downvotes_count": 0}
  up_count = int(info.get("upvotes_count", 0))
  down_count = int(info.get("downvotes_count", 0))
  votes_rows = fetch_votes_by_entity_and_entity_ids_and_user_id(
    entity=entity, user_id=user_id, entity_ids=[entity_id]
  ) or []
  user_up_id = None
  user_down_id = None
  for v in votes_rows:
    raw_eid = v.get("entity_id")
    if raw_eid is None or int(raw_eid) != int(entity_id):
      continue
    if v.get("type") == "up":
      user_up_id = v.get("id")
    elif v.get("type") == "down":
      user_down_id = v.get("id")
  return {
    "score": up_count - down_count,
    "user_upvote_id": user_up_id,
    "user_downvote_id": user_down_id,
  }


def get_bookmark_ui_data(question_id: int, access_token: str) -> dict:
  user_id = verify_access_token(access_token)
  stats_raw = fetch_bookmarks_stats_by_question_ids(question_ids=[question_id])
  info = stats_raw.get(question_id) or stats_raw.get(str(question_id)) or {"bookmarks_count": 0}
  count = int(info.get("bookmarks_count", 0))
  bm = fetch_bookmark_by_question_and_user_id(question_id=question_id, user_id=user_id)
  return {
    "is_bookmarked": bm is not None,
    "bookmark_id": bm["id"] if bm else "",
    "bookmark_count": count,
  }

def get_right_answer_ui_data(answer_id: int, access_token: str) -> dict:
  rows = fetch_right_answers_by_answer_ids(answer_ids=[answer_id], access_token=access_token) or []
  ra = rows[0] if rows else None
  return {
    "is_accepted": ra is not None,
    "right_answer_id": ra["id"] if ra else "",
  }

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
    total = fetch_questions_count(search=search)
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
  
  if len(questions) == 0:
    return templates.TemplateResponse(
      request=request,
      name=page_path,
      context={
        **list_context_base,
        "total": total,
        "toast": {
          "type": "info",
          "message": "Questions fetched successfully.",
        },
      },
    )

  question_ids = [q["id"] for q in questions]
  author_ids = list(set(q["author_id"] for q in questions))

  try:
    raw = fetch_answer_stats_by_question_ids(question_ids=question_ids)
    answer_stats = {int(k): v for k, v in raw.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=question_ids)
    vote_stats = {int(k): v for k, v in raw.get("question", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  try:
    users = fetch_users_info_by_user_ids(user_ids=author_ids)
    users_info_dict = {user["id"]: user for user in users}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"user-service failed: {exc}")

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
      **list_context_base,
      "questions": questions,
      "total": total,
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

    if len(all_question_ids_from_answers) > 0:
      question_ids_without_answers = [id for id in all_question_ids if id not in all_question_ids_from_answers]
    else:
      question_ids_without_answers = all_question_ids

    if len(question_ids_without_answers) == 0:
      return templates.TemplateResponse(
        request=request,
        name=page_path,
        context={
          **list_context_base,
          "toast": {
            "type": "info",
            "message": "Unanswered questions fetched successfully.",
          },
        },
      )

    questions = fetch_unanswered_questions(ids=question_ids_without_answers, limit=per_page, skip=skip, search=search)
    total = fetch_unanswered_questions_count(ids=question_ids_without_answers, search=search)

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
  
  if len(questions) == 0:
    return templates.TemplateResponse(
      request=request,
      name=page_path,
      context={
        **list_context_base,
        "total": total,
        "toast": {
          "type": "info",
          "message": "Unanswered questions fetched successfully.",
        },
      },
    )

  question_ids = [q["id"] for q in questions]
  author_ids = list(set(q["author_id"] for q in questions))

  try:
    raw = fetch_answer_stats_by_question_ids(question_ids=question_ids)
    answer_stats = {int(k): v for k, v in raw.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=question_ids)
    vote_stats = {int(k): v for k, v in raw.get("question", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  try:
    users = fetch_users_info_by_user_ids(user_ids=author_ids)
    users_info_dict = {user["id"]: user for user in users}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"user-service failed: {exc}")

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
      **list_context_base,
      "questions": questions,
      "total": total,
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
  token = optional_access_token(request)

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

  answers: list = []
  answer_stats: dict = {}
  right_answers: dict = {}

  try:
    raw = fetch_answer_stats_by_question_ids(question_ids=[id])
    answer_stats = {int(k): v for k, v in raw.items()}

    answers = fetch_answers_by_question_id(question_id=id)
    
    if len(answers) > 0:
      right_answers_list = fetch_right_answers_by_answer_ids(answer_ids=[answer["id"] for answer in answers], access_token=token)
      right_answers = {int(r["answer_id"]): r for r in right_answers_list}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  question_comments: list = []
  answer_comments: list = []
  answer_vote_stats: dict = {}
  user_bookmark = None
  user_question_upvote = None
  user_question_downvote = None
  user_answer_upvotes = {a["id"]: None for a in answers}
  user_answer_downvotes = {a["id"]: None for a in answers}

  vote_stats: dict = {}
  bookmark_stats: dict = {}
  question_users_info_dict: dict = {}
  question_comment_users_info_dict: dict = {}
  answer_users_info_dict: dict = {}
  answer_comment_users_info_dict: dict = {}

  try:
    question_votes_raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=[id])
    vote_stats = {int(k): v for k, v in question_votes_raw.get("question", {}).items()}

    bookmarks_raw = fetch_bookmarks_stats_by_question_ids(question_ids=[id])
    bookmark_stats = {int(k): v for k, v in bookmarks_raw.items()}

    if current_user:
      user_bookmark = fetch_bookmark_by_question_and_user_id(question_id=id, user_id=current_user["id"])
      user_question_vote = fetch_votes_by_entity_and_entity_ids_and_user_id(entity="question", entity_ids=[id], user_id=current_user["id"])
      user_question_vote = user_question_vote[0] if user_question_vote and len(user_question_vote) > 0 else None
      user_question_upvote = user_question_vote if user_question_vote and user_question_vote["type"] == "up" else None
      user_question_downvote = user_question_vote if user_question_vote and user_question_vote["type"] == "down" else None

      if len(answers) > 0:
        user_answer_votes = fetch_votes_by_entity_and_entity_ids_and_user_id(entity="answer", entity_ids=[answer["id"] for answer in answers], user_id=current_user["id"])
        for vote in user_answer_votes:
          eid = int(vote["entity_id"])
          if vote["type"] == "up":
            user_answer_upvotes[eid] = vote
          elif vote["type"] == "down":
            user_answer_downvotes[eid] = vote

    question_comments = fetch_comments_by_entity_ids(entity="question", entity_ids=[id])

    if len(answers) > 0:
      answer_votes_raw = fetch_votes_stats_by_entity_ids(entity="answer", entity_ids=[answer["id"] for answer in answers])
      answer_vote_stats = {int(k): v for k, v in answer_votes_raw.get("answer", {}).items()}
      answer_comments = fetch_comments_by_entity_ids(entity="answer", entity_ids=[answer["id"] for answer in answers])

  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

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
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"user-service failed: {exc}")

  if len(answers) > 0:
    for answer_comment in answer_comments:
      answer_comment["author"] = answer_comment_users_info_dict.get(answer_comment["author_id"], default_author)

    for answer in answers:
      answer["vote_stats"] = answer_vote_stats.get(answer["id"], default_vote_stats)
      answer["author"] = answer_users_info_dict.get(answer["author_id"], default_author)
      answer["comments"] = [comment for comment in answer_comments if comment["entity_id"] == answer["id"]]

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
      "right_answers": right_answers,
      "selected_tag_ids": selected_tag_ids,
      "tags_json": tags_json,
      "toast": toast,
    }
  )

@router.get("/questions/add", response_class=HTMLResponse)
def get_add_question_page(request: Request):

  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to add a question.",
      },
    })

  try:
    tags = fetch_tags()
    tags_json = json.dumps(tags)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="questions/add.html", context={
      "tags_json": json.dumps([]),
      "toast": {
        "type": "error",
        "message": f"question-service failed: {exc}",
      },
    })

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
def remove_question(request: Request, id: int):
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

@router.post("/questions/detail/{id}/comments/add", response_class=HTMLResponse)
async def add_question_comment(request: Request, id: int):
  form = await request.form()
  body = form["body"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=401,
    )

  input_errors = []

  if not body:
    input_errors.append("Body is required")

  if input_errors:
    return templates.TemplateResponse(request=request, name="questions/detail.html", context={
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      }
    })

  try:
    create_comment(entity="question", entity_id=id, body=body, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="questions/detail.html",
      context={
        "toast": {
          "type": "error",
          "message": f"Failed to create question comment: {exc}",
        },
      },
    )

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/detail/{id}/comments/delete/{comment_id}")
def delete_question_comment(request: Request, id: int, comment_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_comment(id=comment_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete question comment: {exc}"}, status_code=500)

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/detail/{id}/bookmarks/add")
def add_question_bookmark(request: Request, id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    create_bookmark(question_id=id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to add question bookmark: {exc}"}, status_code=500)

  return JSONResponse(content=get_bookmark_ui_data(question_id=id, access_token=token))

@router.post("/questions/detail/{id}/bookmarks/delete/{bookmark_id}")
def delete_question_bookmark(request: Request, id: int, bookmark_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_bookmark(id=bookmark_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete question bookmark: {exc}"}, status_code=500)

  return JSONResponse(content=get_bookmark_ui_data(question_id=id, access_token=token))

@router.post("/questions/detail/{id}/upvotes/add")
def add_question_upvote(request: Request, id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    create_vote(entity="question", entity_id=id, type="up", access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to add question upvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("question", id, token))

@router.post("/questions/detail/{id}/upvotes/delete/{vote_id}")
def delete_question_upvote(request: Request, id: int, vote_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_vote(id=vote_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete question upvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("question", id, token))

@router.post("/questions/detail/{id}/downvotes/add")
def add_question_downvote(request: Request, id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    create_vote(entity="question", entity_id=id, type="down", access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to add question downvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("question", id, token))

@router.post("/questions/detail/{id}/downvotes/delete/{vote_id}")
def delete_question_downvote(request: Request, id: int, vote_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_vote(id=vote_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete question downvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("question", id, token))

@router.post("/questions/detail/{id}/answers/add", response_class=HTMLResponse)
async def add_question_answer(request: Request, id: int):
  form = await request.form()
  body = form["body"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=401,
    )

  input_errors = []

  if not body:
    input_errors.append("Body is required")

  if input_errors:
    return templates.TemplateResponse(request=request, name="questions/detail.html", context={
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      },
    })

  try:
    create_answer(body=body, question_id=id, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="questions/detail.html",
      context={
        "toast": {
          "type": "error",
          "message": f"Failed to create question answer: {exc}",
        },
      },
    )

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/detail/{id}/answers/update/{answer_id}", response_class=HTMLResponse)
async def update_question_answer(request: Request, id: int, answer_id: int):
  form = await request.form()
  body = form["body"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=401,
    )

  input_errors = []

  if not body:
    input_errors.append("Body is required")

  if input_errors:
    return templates.TemplateResponse(request=request, name="questions/detail.html", context={
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      },
    })

  try:
    update_answer(id=answer_id, body=body, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="questions/detail.html",
      context={
        "toast": {
          "type": "error",
          "message": f"Failed to update question answer: {exc}",
        },
      },
    )

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/detail/{id}/answers/delete/{answer_id}", response_class=HTMLResponse)
def delete_question_answer(request: Request, id: int, answer_id: int):
  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=401,
    )

  try:
    delete_answer(id=answer_id, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name="questions/detail.html", context={
      "toast": {
        "type": "error",
        "message": f"Failed to delete question answer: {exc}",
      },
    })

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/answers/detail/{id}/comments/add", response_class=HTMLResponse)
async def add_answer_comment(request: Request, id: int):
  form = await request.form()
  body = form["body"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=401,
    )

  input_errors = []

  if not body:
    input_errors.append("Body is required")

  if input_errors:
    return templates.TemplateResponse(request=request, name="questions/detail.html", context={
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      }
    })

  try:
    create_comment(entity="answer", entity_id=id, body=body, access_token=token)
    question_id = fetch_answer_by_id(id)["question_id"]
  except Exception as exc:
    return templates.TemplateResponse(
      request=request,
      name="questions/detail.html",
      context={
        "toast": {
          "type": "error",
          "message": f"Failed to create answer comment: {exc}",
        },
      },
    )

  return RedirectResponse(url=f"/questions/detail/{question_id}", status_code=303)

@router.post("/answers/detail/{id}/comments/delete/{comment_id}")
def delete_answer_comment(request: Request, id: int, comment_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_comment(id=comment_id, access_token=token)
    question_id = fetch_answer_by_id(id)["question_id"]
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete answer comment: {exc}"}, status_code=500)

  return RedirectResponse(url=f"/questions/detail/{question_id}", status_code=303)


@router.post("/answers/detail/{answer_id}/upvotes/add")
def add_answer_upvote(request: Request, answer_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    create_vote(entity="answer", entity_id=answer_id, type="up", access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to add answer upvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("answer", answer_id, token))

@router.post("/answers/detail/{answer_id}/upvotes/delete/{vote_id}")
def delete_answer_upvote(request: Request, answer_id: int, vote_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_vote(id=vote_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete answer upvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("answer", answer_id, token))

@router.post("/answers/detail/{answer_id}/downvotes/add")
def add_answer_downvote(request: Request, answer_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    create_vote(entity="answer", entity_id=answer_id, type="down", access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to add answer downvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("answer", answer_id, token))

@router.post("/answers/detail/{answer_id}/downvotes/delete/{vote_id}")
def delete_answer_downvote(request: Request, answer_id: int, vote_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_vote(id=vote_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete answer downvote: {exc}"}, status_code=500)

  return JSONResponse(content=get_vote_ui_data("answer", answer_id, token))

@router.post("/answers/detail/{answer_id}/right-answers/add")
def add_right_answer(request: Request, answer_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    create_right_answer(answer_id=answer_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to accept right answer: {exc}"}, status_code=500)

  return JSONResponse(content=get_right_answer_ui_data(answer_id=answer_id, access_token=token))

@router.post("/answers/detail/{answer_id}/right-answers/delete/{right_answer_id}")
def remove_right_answer(request: Request, answer_id: int, right_answer_id: int):
  token = optional_access_token(request)

  if not token:
    return JSONResponse(content={"message": "Unauthorized"}, status_code=401)

  try:
    delete_right_answer(right_answer_id=right_answer_id, access_token=token)
  except Exception as exc:
    return JSONResponse(content={"message": f"Failed to delete right answer: {exc}"}, status_code=500)

  return JSONResponse(content=get_right_answer_ui_data(answer_id=answer_id, access_token=token))
