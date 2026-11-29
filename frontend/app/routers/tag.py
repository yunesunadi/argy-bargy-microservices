from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from ..core.templates import templates
from ..clients.question_client import fetch_tags, fetch_tag, fetch_questions_tagged, create_tag, update_tag
from ..clients.answer_client import fetch_answer_stats_by_question_ids
from ..clients.interaction_client import fetch_votes_stats_by_entity_ids
from ..clients.user_client import fetch_users_info_by_user_ids
from ..oauth2 import optional_access_token, get_current_user, is_authenticated_request
import httpx

router = APIRouter(tags=["pages"])

@router.get("/tags", response_class=HTMLResponse)
def tags_list(
  request: Request,
  page: int = Query(1, ge=1),
  per_page: int = Query(5, ge=1, le=50),
  search: str = Query("", alias="search"),
):
  skip = (page - 1) * per_page
  page_path = "tags/index.html"

  list_context_base = {
    "tags": [],
    "page": page,
    "per_page": per_page,
    "total": 0,
    "search": search,
  }

  try:
    tags = fetch_tags(limit=per_page, skip=skip, search=search)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      **list_context_base,
      "toast": {
        "type": "error",
        "message": f"question-service failed: {exc}",
      },
    })

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      **list_context_base,
      "tags": tags,
      "toast": {
        "type": "success",
        "message": "Tags fetched successfully.",
      },
    },
  )

@router.get("/tags/detail/{id}", response_class=HTMLResponse)
def tag_detail(
  request: Request,
  id: int,
):
  page_path = "tags/detail.html"

  try:
    tag = fetch_tag(id)
    questions = fetch_questions_tagged(id)
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": f"question-service failed: {exc}",
      },
    })

  errors = []
  question_ids = [q["id"] for q in questions]
  author_ids = list(set(q["author_id"] for q in questions))

  try:
    if len(question_ids) > 0:
      raw = fetch_answer_stats_by_question_ids(question_ids=question_ids)
      answer_stats = {int(k): v for k, v in raw.items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"answer-service failed: {exc}")

  try:
    if len(question_ids) > 0:
      raw = fetch_votes_stats_by_entity_ids(entity="question", entity_ids=question_ids)
      vote_stats = {int(k): v for k, v in raw.get("question", {}).items()}
  except (httpx.HTTPStatusError, httpx.RequestError) as exc:
    errors.append(f"interaction-service failed: {exc}")

  try:
    if len(author_ids) > 0:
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
    "message": "Tag detail fetched successfully." if not errors else "Partial data: " + " | ".join(errors),
  }

  return templates.TemplateResponse(
    request=request, 
    name=page_path, 
    context={
      "tag": tag,
      "questions": questions,
      "toast": toast,
    },
  )

@router.get("/tags/add", response_class=HTMLResponse)
def get_add_tag_page(request: Request):
  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to add a tag.",
      },
    })

  page_path = "tags/add.html"
  return templates.TemplateResponse(request=request, name=page_path, context={})

@router.post("/tags/add", response_class=HTMLResponse)
async def add_tag(request: Request):
  page_path = "tags/add.html"
  form = await request.form()
  name = form["name"]
  description = form["description"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(url="/login", status_code=401)

  input_errors = []

  if not name:
    input_errors.append("Name is required")

  if not description:
    input_errors.append("Description is required")

  if input_errors:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": " | ".join(input_errors),
      },
    })

  try:
    create_tag(name=name, description=description, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",  
        "message": f"Failed to create tag: {exc}",
      },
    })

  return RedirectResponse(url="/tags", status_code=303)

@router.get("/tags/edit/{id}", response_class=HTMLResponse)
def get_edit_tag_page(request: Request, id: int):
  page_path = "tags/edit.html"

  if not is_authenticated_request(request):
    return templates.TemplateResponse(request=request, name="auth/login.html", context={
      "toast": {
        "type": "error",
        "message": "You must be logged in to edit tag info.",
      },
    })

  current_user = get_current_user(request)
  current_user_id = current_user["id"] if current_user else None

  try:
    tag = fetch_tag(id)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "tag": None,
      "toast": {
        "type": "error",
        "message": f"question-service failed: {exc}",
      },
    })


  if tag["user_id"] != current_user_id:
    return templates.TemplateResponse(request=request, name="tags/detail.html", context={
      "tag": tag,
      "toast": {
        "type": "error",
        "message": "You are not the owner of this tag.",
      },
    })

  return templates.TemplateResponse(request=request, name=page_path, context={
    "tag": tag,
  })
  

@router.post("/tags/update/{id}", response_class=HTMLResponse)
async def edit_tag(request: Request, id: int):
  page_path = "tags/edit.html"
  form = await request.form()
  description = form["description"]

  token = optional_access_token(request)

  if not token:
    return RedirectResponse(url="/login", status_code=401)

  try:
    updated_tag = update_tag(id=id, description=description, access_token=token)
  except Exception as exc:
    return templates.TemplateResponse(request=request, name=page_path, context={
      "toast": {
        "type": "error",
        "message": f"Failed to update tag: {exc}",
      },
    })

  return templates.TemplateResponse(request=request, name="tags/detail.html", context={
    "tag": updated_tag,
    "toast": {
      "type": "success",
      "message": "Tag updated successfully.",
    },
  })
