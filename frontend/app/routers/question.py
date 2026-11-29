import httpx
from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from ..core.templates import templates
from ..clients.question_client import fetch_questions, fetch_questions_count, fetch_unanswered_questions, fetch_unanswered_questions_count, fetch_question_detail, fetch_tags, create_question, delete_question, update_question
from ..clients.answer_client import fetch_answer_stats_by_question_ids, fetch_question_ids_list, fetch_answers_by_question_id, fetch_answer_by_id, create_answer, update_answer, delete_answer, fetch_right_answers_by_answer_ids, create_right_answer, delete_right_answer
from ..clients.interaction_client import fetch_votes_stats_by_entity_ids, fetch_comments_by_entity_ids, fetch_bookmarks_stats_by_question_ids, fetch_bookmark_by_question_and_user_id, fetch_votes_by_entity_and_entity_ids_and_user_id, create_vote, delete_vote, create_bookmark, delete_bookmark, create_comment, delete_comment
from ..clients.user_client import fetch_users_info_by_user_ids
from ..clients.http import fetch_parallel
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
  answer_stats: dict = {}
  vote_stats: dict = {}
  users_info_dict: dict = {}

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
  answer_stats: dict = {}
  vote_stats: dict = {}
  users_info_dict: dict = {}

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

def render_questions_index_error(request: Request, message: str):
  return templates.TemplateResponse(request=request, name="questions/index.html", context={
    "questions": [],
    "page": 1,
    "per_page": 5,
    "total": 0,
    "search": "",
    "toast": {"type": "error", "message": message},
  })

def render_question_detail_error(request: Request, question_id: int | None, message: str):
  if question_id is None:
    return render_questions_index_error(request, message)
  return render_question_detail(request, question_id, toast={"type": "error", "message": message})

def question_id_for_answer(answer_id: int) -> int | None:
  try:
    return fetch_answer_by_id(answer_id)["question_id"]
  except Exception:
    return None

@router.get("/questions/detail/{id}", response_class=HTMLResponse)
def question_detail(
  request: Request,
  id: int,
):
  return render_question_detail(request, id)

def render_question_detail(request: Request, id: int, toast: dict | None = None):
  page_path = "questions/detail.html"
  current_user = get_current_user(request)
  token = optional_access_token(request)
  user_id = current_user["id"] if current_user else None

  errors = []
  default_answer_stats = {"has_right_answer": False, "answers_count": 0}
  default_vote_stats = {"upvotes_count": 0, "downvotes_count": 0}
  default_bookmark_stats = {"bookmarks_count": 0}
  default_author = {"id": 0, "name": "Unknown", "email": "", "created_at": ""}

  stage1_calls = {
    "question": ("question-service", lambda: fetch_question_detail(id)),
    "tags": ("question-service", fetch_tags),
    "answer_stats": ("answer-service", lambda: fetch_answer_stats_by_question_ids(question_ids=[id])),
    "answers": ("answer-service", lambda: fetch_answers_by_question_id(question_id=id)),
    "vote_stats": ("interaction-service", lambda: fetch_votes_stats_by_entity_ids(entity="question", entity_ids=[id])),
    "bookmark_stats": ("interaction-service", lambda: fetch_bookmarks_stats_by_question_ids(question_ids=[id])),
    "question_comments": ("interaction-service", lambda: fetch_comments_by_entity_ids(entity="question", entity_ids=[id])),
  }
  if user_id is not None:
    stage1_calls["user_bookmark"] = ("interaction-service", lambda: fetch_bookmark_by_question_and_user_id(question_id=id, user_id=user_id))
    stage1_calls["user_question_votes"] = ("interaction-service", lambda: fetch_votes_by_entity_and_entity_ids_and_user_id(entity="question", entity_ids=[id], user_id=user_id))

  stage1 = fetch_parallel(stage1_calls, errors)

  if "question" not in stage1:
    return render_questions_index_error(request, errors[0])

  question = stage1["question"]
  answers: list = stage1.get("answers", [])
  answer_ids = [answer["id"] for answer in answers]
  question_comments: list = stage1.get("question_comments", [])

  answer_stats = {int(k): v for k, v in stage1.get("answer_stats", {}).items()}
  vote_stats = {int(k): v for k, v in stage1.get("vote_stats", {}).get("question", {}).items()}
  bookmark_stats = {int(k): v for k, v in stage1.get("bookmark_stats", {}).items()}
  user_bookmark = stage1.get("user_bookmark")

  user_question_votes = stage1.get("user_question_votes") or []
  user_question_vote = user_question_votes[0] if user_question_votes else None
  user_question_upvote = user_question_vote if user_question_vote and user_question_vote["type"] == "up" else None
  user_question_downvote = user_question_vote if user_question_vote and user_question_vote["type"] == "down" else None

  stage2_calls = {}
  if answer_ids:
    stage2_calls["right_answers"] = ("answer-service", lambda: fetch_right_answers_by_answer_ids(answer_ids=answer_ids, access_token=token))
    stage2_calls["answer_vote_stats"] = ("interaction-service", lambda: fetch_votes_stats_by_entity_ids(entity="answer", entity_ids=answer_ids))
    stage2_calls["answer_comments"] = ("interaction-service", lambda: fetch_comments_by_entity_ids(entity="answer", entity_ids=answer_ids))
    if user_id is not None:
      stage2_calls["user_answer_votes"] = ("interaction-service", lambda: fetch_votes_by_entity_and_entity_ids_and_user_id(entity="answer", entity_ids=answer_ids, user_id=user_id))

  stage2 = fetch_parallel(stage2_calls, errors) if stage2_calls else {}

  right_answers = {int(r["answer_id"]): r for r in stage2.get("right_answers", [])}
  answer_vote_stats = {int(k): v for k, v in stage2.get("answer_vote_stats", {}).get("answer", {}).items()}
  answer_comments: list = stage2.get("answer_comments", [])

  user_answer_upvotes = {answer_id: None for answer_id in answer_ids}
  user_answer_downvotes = {answer_id: None for answer_id in answer_ids}
  for vote in stage2.get("user_answer_votes") or []:
    eid = int(vote["entity_id"])
    if vote["type"] == "up":
      user_answer_upvotes[eid] = vote
    elif vote["type"] == "down":
      user_answer_downvotes[eid] = vote

  author_ids = {question["author_id"]}
  author_ids.update(comment["author_id"] for comment in question_comments)
  author_ids.update(answer["author_id"] for answer in answers)
  author_ids.update(comment["author_id"] for comment in answer_comments)

  stage3 = fetch_parallel({"users": ("user-service", lambda: fetch_users_info_by_user_ids(user_ids=sorted(author_ids)))}, errors)
  users_info_dict = {user["id"]: user for user in stage3.get("users", [])}

  for answer_comment in answer_comments:
    answer_comment["author"] = users_info_dict.get(answer_comment["author_id"], default_author)

  for answer in answers:
    answer["vote_stats"] = answer_vote_stats.get(answer["id"], default_vote_stats)
    answer["author"] = users_info_dict.get(answer["author_id"], default_author)
    answer["comments"] = [comment for comment in answer_comments if comment["entity_id"] == answer["id"]]

  for question_comment in question_comments:
    question_comment["author"] = users_info_dict.get(question_comment["author_id"], default_author)

  question["answer_stats"] = answer_stats.get(question["id"], default_answer_stats)
  question["vote_stats"] = vote_stats.get(question["id"], default_vote_stats)
  question["bookmark_stats"] = bookmark_stats.get(question["id"], default_bookmark_stats)
  question["author"] = users_info_dict.get(question["author_id"], default_author)
  question["comments"] = question_comments
  question["answers"] = answers

  selected_tag_ids = [tag["id"] for tag in question["tags"]]
  tags_json = json.dumps(stage1.get("tags", []))

  if toast is None:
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
    return render_question_detail_error(request, id, " | ".join(input_errors))

  try:
    update_question(id=id, title=title, body=body, tags=tag_ids, access_token=token)
  except Exception as exc:
    return render_question_detail_error(request, id, f"Failed to update question: {exc}")

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/delete/{id}", response_class=HTMLResponse)
def remove_question(request: Request, id: int):
  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=303,
    )

  try:
    delete_question(id=id, access_token=token)
  except Exception as exc:
    return render_question_detail_error(request, id, f"Failed to delete question: {exc}")

  return RedirectResponse(url="/questions", status_code=303)

@router.post("/questions/detail/{id}/comments/add", response_class=HTMLResponse)
async def add_question_comment(request: Request, id: int):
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
    return render_question_detail_error(request, id, " | ".join(input_errors))

  try:
    create_comment(entity="question", entity_id=id, body=body, access_token=token)
  except Exception as exc:
    return render_question_detail_error(request, id, f"Failed to create question comment: {exc}")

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
      status_code=303,
    )

  input_errors = []

  if not body:
    input_errors.append("Body is required")

  if input_errors:
    return render_question_detail_error(request, id, " | ".join(input_errors))

  try:
    create_answer(body=body, question_id=id, access_token=token)
  except Exception as exc:
    return render_question_detail_error(request, id, f"Failed to create question answer: {exc}")

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/detail/{id}/answers/update/{answer_id}", response_class=HTMLResponse)
async def update_question_answer(request: Request, id: int, answer_id: int):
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
    return render_question_detail_error(request, id, " | ".join(input_errors))

  try:
    update_answer(id=answer_id, body=body, access_token=token)
  except Exception as exc:
    return render_question_detail_error(request, id, f"Failed to update question answer: {exc}")

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/questions/detail/{id}/answers/delete/{answer_id}", response_class=HTMLResponse)
def delete_question_answer(request: Request, id: int, answer_id: int):
  token = optional_access_token(request)

  if not token:
    return RedirectResponse(
      url=f"/login",
      status_code=303,
    )

  try:
    delete_answer(id=answer_id, access_token=token)
  except Exception as exc:
    return render_question_detail_error(request, id, f"Failed to delete question answer: {exc}")

  return RedirectResponse(url=f"/questions/detail/{id}", status_code=303)

@router.post("/answers/detail/{id}/comments/add", response_class=HTMLResponse)
async def add_answer_comment(request: Request, id: int):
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
    return render_question_detail_error(request, question_id_for_answer(id), " | ".join(input_errors))

  try:
    create_comment(entity="answer", entity_id=id, body=body, access_token=token)
    question_id = fetch_answer_by_id(id)["question_id"]
  except Exception as exc:
    return render_question_detail_error(request, question_id_for_answer(id), f"Failed to create answer comment: {exc}")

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
