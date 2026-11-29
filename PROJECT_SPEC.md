# PROJECT_SPEC.md

This file describes how Argy-Bargy currently works. It records implemented behavior only, verified against the code (commit `d5a49bf` plus the uncommitted working tree as of 2026-11-29). It is not a roadmap.

## Overview

Argy-Bargy is a StackOverflow-style Q&A platform. Users register, log in, ask questions with tags, answer them, accept one answer per question, comment on questions and answers, vote on questions and answers, and bookmark questions.

The system is five independent FastAPI apps, each in its own top-level directory with its own `requirements.txt`, `Dockerfile` and env files:

| Service | Dev port | Owns | Database |
|---|---|---|---|
| `question-service` | 8000 | `questions`, `tags` | own PostgreSQL |
| `user-service` | 8001 | `users`, JWT issuing | own PostgreSQL |
| `answer-service` | 8002 | `answers`, `right_answers` (accepted answers) | own PostgreSQL |
| `interaction-service` | 8003 | `comments`, `votes`, `bookmarks` | own PostgreSQL |
| `frontend` | 8080 | nothing; server-rendered Jinja2 UI | none |

Every backend exposes `GET /` returning `{"message": "<Name> service is running..."}`, serves Swagger UI at `/docs`, and enables CORS for all origins, methods and headers with credentials allowed.

## Services and data ownership

**Database per service, no cross-service foreign keys.** Each backend connects to its own PostgreSQL database. References to entities owned by another service are plain integer columns (`author_id`, `user_id`, `question_id`, `entity_id`) with no database constraint; consistency across services is kept by the parent checks and delete cleanup described under [Inter-service communication](#inter-service-communication). The only foreign key in the system is inside answer-service (`right_answers.answer_id` → `answers.id`).

Every table has `id` (integer primary key) and `created_at` / `updated_at` (`TIMESTAMP WITH TIME ZONE`, not null, server default `now()`; `updated_at` is also set to `now()` by the ORM on update). Those columns are omitted from the tables below.

### user-service

`users`:

| Column | Type | Notes |
|---|---|---|
| `name` | string, not null | |
| `email` | string, not null, unique | login identifier |
| `password` | string, not null | bcrypt hash (passlib); never returned by the API |
| `location`, `position`, `website`, `x`, `github` | string, nullable | profile fields |
| `about_me` | text, nullable | |

### question-service

`questions`:

| Column | Type | Notes |
|---|---|---|
| `title` | text, not null | |
| `body` | text, not null | HTML from the frontend's Summernote editor |
| `tags` | `ARRAY(Integer)`, not null | tag IDs; not validated against `tags` |
| `author_id` | integer, not null | user ID from the JWT |

`tags`:

| Column | Type | Notes |
|---|---|---|
| `name` | text, not null | not unique; immutable via the API |
| `description` | text, not null | |
| `user_id` | integer, not null | creator; only the creator can edit the tag |

When a question is returned with expanded tags, the `tags` array is resolved to `{id, name, description}` objects; IDs that match no tag are omitted.

### answer-service

`answers`:

| Column | Type | Notes |
|---|---|---|
| `body` | text, not null | |
| `question_id` | integer, not null | question in question-service |
| `author_id` | integer, not null | user ID from the JWT |

`right_answers` (accepted answers):

| Column | Type | Notes |
|---|---|---|
| `answer_id` | integer, not null, unique | FK `answers.id` `ON DELETE CASCADE` |
| `user_id` | integer, not null | the user who accepted it (the question's author at the time) |

A question has at most one `right_answers` row across its answers; this is enforced by `POST /right_answers/`, not by a constraint.

### interaction-service

`comments`:

| Column | Type | Notes |
|---|---|---|
| `body` | text, not null | |
| `entity` | `EntityType`: `question` \| `answer` | polymorphic parent type |
| `entity_id` | integer, not null | question or answer ID |
| `author_id` | integer, not null | user ID from the JWT |

`votes`:

| Column | Type | Notes |
|---|---|---|
| `entity` | `EntityType`: `question` \| `answer` | |
| `entity_id` | integer, not null | |
| `type` | `VoteType`: `up` \| `down` | |
| `user_id` | integer, not null | |

Unique constraint `uq_votes_entity_entity_id_user_id` on (`entity`, `entity_id`, `user_id`): one vote per user per question or answer, whatever its type.

`bookmarks`:

| Column | Type | Notes |
|---|---|---|
| `question_id` | integer, not null | |
| `user_id` | integer, not null | |

Unique constraint `uq_bookmarks_question_id_user_id` on (`question_id`, `user_id`).

The migrations create `entity` and `type` as string columns; the ORM maps them to the `EntityType` / `VoteType` Python enums. Migration `a351169f596d` adds both unique constraints after deleting existing duplicate votes and bookmarks, keeping the oldest row of each group.

## Authentication

**Auth is an RS256 JWT issued only by user-service.** `POST /login` and `POST /register` return `{"access_token": ..., "token_type": "bearer"}`. The token payload is `{"user_id": <int>, "exp": <now + ACCESS_TOKEN_EXPIRE_MINUTES>, "iss": "argy-bargy-user-service"}`, signed with `JWT_PRIVATE_KEY`. user-service derives its public key from the private key.

**Every other service verifies locally.** The three other backends and the frontend hold only `JWT_PUBLIC_KEY` and cannot mint tokens. `ALGORITHM = "RS256"` and `TOKEN_ISSUER = "argy-bargy-user-service"` are constants in each `oauth2.py`, not settings. Keys are PEM strings in env; a literal `\n` is converted to a newline.

**Backends trust the token as proof of identity.** `get_current_user_id` in question-, answer- and interaction-service decodes the Bearer token (signature, expiry, issuer) and returns `user_id` as an int with no database or user-service lookup. Only user-service's `get_current_user` loads the `User` row, and returns 401 if it no longer exists. A missing, invalid, expired or wrong-issuer token gets `401` with `WWW-Authenticate: Bearer`.

In the backends, `USER_SERVICE_BASE_URL` is used only as the Swagger `tokenUrl` (`{user_service}/login`). There is no user-delete endpoint.

**Ownership checks** are done by comparing the token's `user_id` with the row's owner column:

| Resource | Owner column | Who may change it |
|---|---|---|
| question | `author_id` | author: update, delete |
| tag | `user_id` | creator: update description |
| answer | `author_id` | author: update, delete |
| accepted answer | question's `author_id` (create), `right_answers.user_id` (delete) | question author accepts; the accepting user removes |
| comment | `author_id` | author: update, delete |
| vote, bookmark | `user_id` | owner: delete |

## Inter-service communication

**All inter-service calls are synchronous httpx requests.** Backends create a short-lived `httpx.Client` per call (5 s timeout for existence checks, 10 s for cleanup). Backends never call user-service on writes, so a user-service outage does not block creating or changing content.

**Error translation for existence checks.** A connection failure becomes `503`; a `404` from the owning service means "does not exist"; any other non-2xx status becomes `502`.

### Parent existence checks on create

- `POST /answers/` checks the question with `GET {question_service}/questions/{id}` (`answer-service/app/clients/question_client.py`).
- `POST /comments/`, `POST /votes/` and `POST /bookmarks/` check the parent with `ensure_entity_exists` (`interaction-service/app/clients/content_client.py`): questions via `GET {question_service}/questions/{id}`, answers via `GET {answer_service}/answers/by_ids?ids={id}`.

A missing parent returns `404`. After the commit, each create re-checks the parent (`question_still_exists` / `entity_still_exists`) and deletes the new row and returns `404` if the parent disappeared meanwhile; this closes the race with delete cleanup. If the re-check cannot reach the owning service, the row is kept and a warning is logged.

### Accepting an answer

`POST /right_answers/` (answer-service) loads the answer, fetches its question from question-service, and returns `403` unless the caller is the question's `author_id`. It then locks the question's `answers` rows with `SELECT ... FOR UPDATE` to serialize concurrent accepts, returns `400` if the answer is already accepted, deletes any previous accepted answer for the question, and inserts the new row. Accepting another answer therefore moves the mark.

### Delete cleanup

Deletes commit locally first, then schedule cleanup of dependent data in other services as a FastAPI `BackgroundTasks` task:

| Trigger | Caller | Calls |
|---|---|---|
| `DELETE /questions/{id}` | question-service `clients/cleanup_client.py` | `DELETE {answer_service}/answers/cleanup/by_question/{id}`, then `DELETE {interaction_service}/cleanup/questions/{id}` |
| `DELETE /answers/{id}` | answer-service `clients/interaction_client.py` | `DELETE {interaction_service}/cleanup/answers?ids={id}` |
| `DELETE /answers/cleanup/by_question/{id}` (when it removed answers) | answer-service `clients/interaction_client.py` | `DELETE {interaction_service}/cleanup/answers?ids=...` for the removed answer IDs |

Deleting an answer removes its `right_answers` row through the `ON DELETE CASCADE` foreign key.

**Cleanup endpoints take no token.** Instead, each one confirms that the parent is really gone by asking the owning service, and returns `409` if it still exists, so a caller can only remove orphaned data. If the owning service cannot be reached, the endpoint returns `503`/`502` and deletes nothing.

**Cleanup is best effort.** A failed cleanup call is logged as a warning and is not retried; it never fails the original delete. Orphaned rows can therefore remain if a service is down when a delete happens.

## API surface

Request and response bodies are JSON unless stated otherwise. "Auth" means a Bearer JWT is required (`401` without a valid one). FastAPI returns `422` for request validation errors on every endpoint. List query params `limit` and `skip` are optional; `search` is a case-insensitive substring match (`ILIKE`). "Newest first" means ordered by `created_at` descending. List parameters are repeated query keys (e.g. `?ids=1&ids=2`).

### user-service

| Method | Path | Auth | Request | Response | Status codes |
|---|---|---|---|---|---|
| POST | `/login` | no | form: `username` (email), `password` | `Token` | 200; 404 user does not exist; 401 invalid credentials |
| POST | `/register` | no | `{name, email, password}` | `Token` | 201; 409 email already registered |
| GET | `/users/` | no | query `limit`, `skip`, `search` (name) | `UserOut[]`, newest first | 200 |
| GET | `/users/info_by_user_ids` | no | query `user_ids` | `UserInfo[]` | 200 (empty list for no IDs) |
| GET | `/users/{id}` | no | | `UserOut` | 200; 404 |
| PUT | `/users/` | yes | `UserUpdate` (all fields optional) | `UserOut` | 200; 404; 422 if `name` is sent blank |
| PUT | `/users/email` | yes | `{email}` | `UserOut` | 200; 404; 409 email already registered |
| PUT | `/users/password` | yes | `{old_password, password}` | `UserOut` | 200; 404; 401 invalid old password |

- `Token`: `{access_token, token_type: "bearer"}`.
- `UserOut`: `{id, name, email, location, position, about_me, website, x, github, created_at, updated_at}` (no password).
- `UserInfo`: `{id, name, email, created_at}`.
- `UserUpdate`: `{name, location, position, about_me, website, x, github}`; only fields present in the request are written, and `name`, if present, is stripped and must not be blank.

### question-service

| Method | Path | Auth | Request | Response | Status codes |
|---|---|---|---|---|---|
| GET | `/questions/` | no | query `limit`, `skip`, `search` (title) | `Question[]`, newest first | 200 |
| GET | `/questions/count` | no | query `search` (title) | integer | 200 |
| GET | `/questions/by_ids` | no | query `ids` | `Question[]` | 200; 400 if `ids` empty |
| GET | `/questions/unanswered` | no | query `ids`, `limit`, `skip`, `search` | `Question[]` among `ids`, newest first | 200; 400 if `ids` empty |
| GET | `/questions/unanswered/count` | no | query `ids`, `search` | integer | 200; 400 if `ids` empty |
| GET | `/questions/tagged/{tag_id}` | no | | `Question[]` whose `tags` contain `tag_id`, newest first | 200 |
| GET | `/questions/author/{author_id}` | no | | `Question[]`, newest first | 200 |
| GET | `/questions/{id}` | no | | `Question` | 200; 404 |
| POST | `/questions/` | yes | `{title, body, tags: int[]}` | `QuestionResponse` | 201 |
| PUT | `/questions/{id}` | yes | `{title, body, tags: int[]}` (full replace) | `QuestionResponse` | 200; 404; 403 not the author |
| DELETE | `/questions/{id}` | yes | | none | 204; 404; 403 not the author. Schedules delete cleanup |
| GET | `/tags/` | no | query `limit`, `skip`, `search` (name) | `Tag[]`, newest first | 200 |
| POST | `/tags/` | yes | `{name, description}` | `Tag` | 201 |
| GET | `/tags/{id}` | no | | `Tag` | 200; 404 |
| PUT | `/tags/{id}` | yes | `{description}` | `Tag` | 200; 404; 403 not the owner |

- `Question`: `{id, title, body, author_id, tags: [{id, name, description}], created_at, updated_at}`.
- `QuestionResponse`: same, but `tags` is the raw `int[]`.
- `Tag`: `{id, name, description, user_id, created_at, updated_at}`.
- "Unanswered" is decided by the caller: `/questions/unanswered` only filters, searches and paginates within the supplied `ids`.
- Tags cannot be deleted, and a tag's name cannot be changed.

### answer-service

| Method | Path | Auth | Request | Response | Status codes |
|---|---|---|---|---|---|
| GET | `/answers/` | no | query `question_id` (required), `limit`, `skip`, `search` (body) | `Answer[]`, newest first | 200; 400 if `question_id` missing |
| GET | `/answers/stats_by_question_ids` | no | query `question_ids` | `{question_id: {answers_count, has_right_answer}}` for every requested ID | 200; 400 if empty |
| GET | `/answers/question_ids_list` | no | | `int[]`: the `question_id` of every answer (one entry per answer) | 200 |
| GET | `/answers/by_ids` | no | query `ids` | `Answer[]` | 200; 400 if `ids` empty |
| GET | `/answers/author/{author_id}` | no | | `Answer[]`, newest first | 200 |
| GET | `/answers/{id}` | no | | `Answer` | 200; 404 |
| POST | `/answers/` | yes | `{body, question_id}` | `Answer` | 201; 404 question does not exist; 503/502 question-service unavailable |
| PUT | `/answers/{id}` | yes | `{body}` | `Answer` | 200; 404; 403 not the author |
| DELETE | `/answers/{id}` | yes | | none | 204; 404; 403 not the author. Schedules interaction cleanup |
| DELETE | `/answers/cleanup/by_question/{question_id}` | no | | none | 204; 409 question still exists; 503/502. Deletes the question's answers and their accepted-answer rows |
| GET | `/right_answers/by_answer_ids` | no | query `answer_ids` | `RightAnswer[]` | 200; 400 if empty |
| GET | `/right_answers/by_user_id` | no | query `user_id` | `RightAnswer[]` accepted by that user | 200 |
| POST | `/right_answers/` | yes | `{answer_id}` | `RightAnswer` | 201; 404 answer or question not found; 403 not the question's author; 400 already accepted; 503/502 question-service unavailable |
| DELETE | `/right_answers/{id}` | yes | | none | 204; 404 unless the row exists and was accepted by the caller |

- `Answer`: `{id, body, question_id, author_id, created_at, updated_at}`.
- `RightAnswer`: `{id, answer_id, user_id, created_at, updated_at}`.

### interaction-service

| Method | Path | Auth | Request | Response | Status codes |
|---|---|---|---|---|---|
| GET | `/comments/` | no | query `entity`, `entity_ids`, `limit`, `skip` | `Comment[]`, newest first | 200; 400 if `entity` or `entity_ids` missing |
| GET | `/comments/entity_and_user_id` | no | query `entity`, `user_id` | `Comment[]` written by the user | 200 |
| GET | `/comments/{id}` | no | | `Comment` | 200; 404 |
| POST | `/comments/` | yes | `{body, entity, entity_id}` | `Comment` | 201; 404 parent does not exist; 503/502 |
| PUT | `/comments/{id}` | yes | `{body}` | `Comment` | 200; 404; 403 not the author |
| DELETE | `/comments/{id}` | yes | | none | 204; 404; 403 not the author |
| POST | `/votes/` | yes | `{entity, entity_id, type}` | `Vote` | 201; 404 parent does not exist; 409 user already voted on it; 503/502 |
| DELETE | `/votes/{id}` | yes | | none | 204; 404 unless the vote exists and belongs to the caller |
| GET | `/votes/stats_by_entity_ids` | no | query `entity`, `entity_ids` | `{entity: {entity_id: {upvotes_count, downvotes_count}}}`, zeros for IDs without votes | 200; 400 if `entity_ids` empty |
| GET | `/votes/entity_and_entity_ids_and_user_id` | no | query `entity`, `user_id`, `entity_ids` | `Vote[]` | 200; 400 if `entity_ids` empty |
| GET | `/votes/entity_and_user_id` | no | query `entity`, `user_id` | `Vote[]` | 200 |
| GET | `/bookmarks/stats_by_question_ids` | no | query `question_ids` | `{question_id: {bookmarks_count}}` for every requested ID | 200; 400 if empty |
| GET | `/bookmarks/question_and_user_id` | no | query `question_id`, `user_id` | `Bookmark` or `null` | 200 |
| GET | `/bookmarks/by_user_id` | no | query `user_id` | `Bookmark[]` | 200 |
| POST | `/bookmarks/` | yes | `{question_id}` | `Bookmark` | 201; 404 question does not exist; 409 already bookmarked; 503/502 |
| DELETE | `/bookmarks/{id}` | yes | | none | 204; 404 unless the bookmark exists and belongs to the caller |
| DELETE | `/cleanup/questions/{question_id}` | no | | none | 204; 409 question still exists; 503/502. Deletes the question's comments, votes and bookmarks |
| DELETE | `/cleanup/answers` | no | query `ids` | none | 204; 400 if `ids` empty; 409 if any answer still exists; 503/502. Deletes the answers' comments and votes |

- `entity` is `question` or `answer`; vote `type` is `up` or `down`.
- `Comment`: `{id, body, entity, entity_id, author_id, created_at, updated_at}`.
- `Vote`: `{id, entity, entity_id, type, user_id, created_at, updated_at}`.
- `Bookmark`: `{id, question_id, user_id, created_at, updated_at}`.
- Votes cannot be updated. Changing a vote means deleting it and creating a new one.
- Duplicate votes and bookmarks are rejected with `409` by a pre-check and, under concurrency, by mapping the unique-constraint `IntegrityError` to `409`.

## Frontend

**The frontend is the aggregator.** It has no database. Each page fans out to several backends and stitches the results together, using the batch endpoints above (e.g. a question page combines question-service data with answer stats, vote and bookmark stats, comments and user info).

**HTTP client.** `frontend/app/clients/*_client.py` wrap the backend endpoints. All calls share one pooled `httpx.Client` (`clients/http.py::http_client`: 5 s timeout, 100 max connections, 20 keep-alive), closed in `main.py`'s lifespan. `fetch_parallel(calls, errors)` runs independent calls concurrently on a 32-worker thread pool, omits failed results and records at most one error per service. `render_question_detail` uses it in three stages: question-level data, then per-answer data, then one batched user lookup. Other pages call backends sequentially. The frontend does not call `PUT /comments/{id}` or `GET /comments/{id}`; the UI has no comment editing.

**Session.** Login and registration store the JWT in an `httponly` `access_token` cookie (no explicit expiry). `oauth2.optional_access_token` reads the cookie, falling back to an `Authorization: Bearer` header, and the frontend forwards the token as `Authorization: Bearer` to backends. `is_authenticated_request` only verifies the JWT locally. `get_current_user` also fetches `GET /users/{id}` from user-service and returns `None` when there is no token, the token is invalid, or user-service fails; routes that need the user show the login page with an error toast in that case (`render_user_unavailable`). Logout deletes the cookie.

**Rendering conventions.**
- Pages are plain form POSTs answered with `RedirectResponse(..., status_code=303)`. Question, answer, comment and profile POSTs also use a 303 redirect to `/login` when there is no token; `POST /tags/add` and `POST /tags/update/{id}` return `RedirectResponse(url="/login", status_code=401)` instead.
- The comment-delete POSTs (`/questions/detail/{id}/comments/delete/...`, `/answers/detail/{id}/comments/delete/...`, `/users/profile/*-comments/detail/...`) redirect with 303 on success but return JSON `401`/`500` on failure, like the JSON endpoints below.
- Feedback goes through a `toast` dict (`{"type": ..., "message": ...}`) in the template context. Types used are `success`, `warning`, `error` and `info`.
- Partial backend failures are collected and shown as a `warning` toast ("Partial data: ...") with default values (`{}`, `[]`, `Unknown` author) instead of failing the page. A failure of the page's main object shows an `error` toast, re-rendering the page with full context (`render_question_detail(..., toast=...)`, `render_profile_question_detail`, `render_profile_answer_detail`) or falling back to a list page (`render_questions_index_error`, `render_user_lookup_error`).
- Pages that need login render `auth/login.html` with an error toast when the request has no valid token.
- Jinja globals (`app/core/templates.py`): `user_authenticated`, `current_user`, `format_date`, `format_date_short`. The date helpers treat naive timestamps as UTC and convert to `DISPLAY_TIMEZONE`. Shared partials: `_pagination.html`, `_top_tabs.html`, `_content_tabs.html`.
- Pagination is either server-side (backend `limit`/`skip`/`search` plus a `/count` endpoint) or client-side over a full list with `utils.paginate_list`. List pages accept `page` (default 1) and `per_page` (default 5, max 50).

### Pages

| Method | Path | Login | Behavior |
|---|---|---|---|
| GET | `/` | no | 307 redirect to `/questions` |
| GET | `/questions` | no | Question list with `search`; server-side pagination via `/questions/` + `/questions/count`; adds answer stats, vote stats and author info |
| GET | `/questions/unanswered` | no | Candidate IDs = all question IDs minus `/answers/question_ids_list`; then server-side pagination via `/questions/unanswered` + `/unanswered/count` |
| GET | `/questions/detail/{id}` | no | Question with tags, votes, bookmarks, comments, answers with votes, comments and accepted state, author info; the current user's own votes and bookmark when logged in |
| GET | `/questions/add` | yes | Ask form with a tag picker |
| POST | `/questions/add` | yes | Form `title`, `body`, `tags_json`; requires title, body and 1 to 4 tags; 303 to `/questions` |
| POST | `/questions/update/{id}` | yes | Same validation; 303 to the question |
| POST | `/questions/delete/{id}` | yes | 303 to `/questions` |
| POST | `/questions/detail/{id}/comments/add` | yes | Form `body`; 303 to the question |
| POST | `/questions/detail/{id}/comments/delete/{comment_id}` | yes | 303 to the question |
| POST | `/questions/detail/{id}/answers/add` | yes | Form `body`; 303 to the question |
| POST | `/questions/detail/{id}/answers/update/{answer_id}` | yes | Form `body`; 303 to the question |
| POST | `/questions/detail/{id}/answers/delete/{answer_id}` | yes | 303 to the question |
| POST | `/answers/detail/{id}/comments/add` | yes | Form `body`; 303 to the answer's question |
| POST | `/answers/detail/{id}/comments/delete/{comment_id}` | yes | 303 to the answer's question |
| GET | `/tags` | no | Tags from `/tags/` (`limit` = `per_page`); name filter is client-side |
| GET | `/tags/detail/{id}` | no | Tag plus its questions (`/questions/tagged/{id}`) with stats and authors; edit link for the creator |
| GET | `/tags/add` | yes | Create form |
| POST | `/tags/add` | yes | Form `name`, `description` (both required); 303 to `/tags` |
| GET | `/tags/edit/{id}` | yes | Edit form, creator only |
| POST | `/tags/update/{id}` | yes | Form `description`; renders the tag detail page with a success toast |
| GET | `/users` | no | Users from `/users/` (`limit` = `per_page`) with per-user question and answer counts; filter is client-side |
| GET / POST | `/register` | no | Form `name`, `email`, `password`, `password_confirmation`; all required, email format, password at least 8 characters and matching; sets the cookie and 303 to `/questions`; 409 shown as "Email is already registered" |
| GET / POST | `/login` | no | Form `email`, `password`; sent to user-service as `username`/`password`; sets the cookie and 303 to `/questions`; 401/404 shown as "Invalid credentials" |
| GET | `/logout` | no | Deletes the cookie; 303 to `/` |
| GET | `/users/profile` | yes | Own profile summary: questions, answers, vote stats, accepted state |
| GET | `/users/view/{user_id}` | no | Another user's profile summary |
| GET | `/users/profile/edit` | yes | Edit profile, email and password forms |
| POST | `/users/profile/update` | yes | Form `name` (required), `location`, `position`, `about_me`, `website`, `x`, `github`; 303 to `/users/profile/edit` |
| POST | `/users/profile/update/email` | yes | Form `email` (required); 303 to `/users/profile/edit` |
| POST | `/users/profile/update/password` | yes | Form `old_password`, `password` (at least 8), `confirm_password` (must match); 303 to `/users/profile/edit` |
| GET / POST | `/users/profile/questions/detail/{id}` | yes | Edit own question (author only); POST validates like `/questions/add`, 303 to `/users/profile/questions` |
| GET / POST | `/users/profile/answers/detail/{answer_id}` | yes | Edit own answer (author only); POST form `body`, 303 to `/users/profile/answers` |
| POST | `/users/profile/question-comments/detail/{comment_id}` | yes | Delete own question comment; 303 to the tab |
| POST | `/users/profile/answer-comments/detail/{comment_id}` | yes | Delete own answer comment; 303 to the tab |

**Profile activity tabs.** Each tab exists as `/users/profile/<tab>` (own, login required) and `/users/view/{user_id}/<tab>` (public). Lists are fetched whole and paginated client-side with `paginate_list`:

| Tab | Content |
|---|---|
| `questions` | Questions the user asked |
| `answers` | Answers the user wrote, with question title and accepted state |
| `question-comments` | Questions the user commented on, with the comment |
| `answer-comments` | Answers the user commented on, with the comment |
| `question-upvotes`, `question-downvotes` | Questions the user voted on, by vote type |
| `answer-upvotes`, `answer-downvotes` | Answers the user voted on, by vote type |
| `bookmarks` | Questions the user bookmarked |
| `right-answers` | Accepted answers whose `right_answers.user_id` is the user, i.e. answers the user accepted on their own questions |

### JSON endpoints (AJAX)

`static/js/activity.js` (and an inline script in `users/user-bookmarks.html`) call these with `fetch` and update the page in place. They return `401 {"message": "Unauthorized"}` without a token and `500 {"message": ...}` when the backend call fails.

| Method | Path | Response |
|---|---|---|
| POST | `/questions/detail/{id}/upvotes/add`, `/downvotes/add` | `{score, user_upvote_id, user_downvote_id}` |
| POST | `/questions/detail/{id}/upvotes/delete/{vote_id}`, `/downvotes/delete/{vote_id}` | same |
| POST | `/answers/detail/{answer_id}/upvotes/add`, `/downvotes/add` | same |
| POST | `/answers/detail/{answer_id}/upvotes/delete/{vote_id}`, `/downvotes/delete/{vote_id}` | same |
| POST | `/questions/detail/{id}/bookmarks/add` | `{is_bookmarked, bookmark_id, bookmark_count}` |
| POST | `/questions/detail/{id}/bookmarks/delete/{bookmark_id}` | same |
| POST | `/answers/detail/{answer_id}/right-answers/add` | `{is_accepted, right_answer_id}` |
| POST | `/answers/detail/{answer_id}/right-answers/delete/{right_answer_id}` | same |

The vote buttons allow one vote per user: clicking the opposite vote while one exists shows an alert instead of calling the server, and clicking the active vote removes it. Accepting an answer clears the accepted mark on the page's other answers.

## Configuration

All services use pydantic-settings, so each setting is read from the environment variable of the same name in upper case, or from the env file. Backend `config.py` files read `.env` relative to the working directory; the frontend reads `frontend/.env` resolved from its own path and ignores unknown keys. Docker Compose supplies `.env.dev` per service. Env files are not committed.

| Setting | Services | Default |
|---|---|---|
| `DATABASE_HOSTNAME`, `DATABASE_PORT`, `DATABASE_NAME`, `DATABASE_USERNAME`, `DATABASE_PASSWORD` | all four backends | required |
| `DATABASE_SSLMODE` | all four backends | `require` |
| `JWT_PRIVATE_KEY` | user-service | required |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | user-service | required |
| `JWT_PUBLIC_KEY` | question-, answer-, interaction-service, frontend | required |
| `USER_SERVICE_BASE_URL` | question-, answer-, interaction-service, frontend | `http://127.0.0.1:8001` |
| `QUESTION_SERVICE_BASE_URL` | answer-, interaction-service, frontend | `http://127.0.0.1:8000` |
| `ANSWER_SERVICE_BASE_URL` | question-, interaction-service, frontend | `http://127.0.0.1:8002` |
| `INTERACTION_SERVICE_BASE_URL` | question-, answer-service, frontend | `http://127.0.0.1:8003` |
| `DISPLAY_TIMEZONE` | frontend | `Asia/Bangkok` |

The app database URL is `postgresql://...?sslmode={DATABASE_SSLMODE}`, with `&channel_binding=require` added when the mode is `require`. Each `alembic/env.py` builds a `postgresql+psycopg2://` URL from the same settings (without the SSL parameters) and uses `app.models.Base.metadata` for autogenerate.

## Deployment and CI

**Containers.** Every service's `Dockerfile` uses `python:3.12-slim`, installs `requirements.txt`, and runs `uvicorn app.main:app --host 0.0.0.0 --port 8000`.

**Dev stack.** `docker-compose-dev.yml` runs the five services, publishing container port 8000 as host ports 8000 (question), 8001 (user), 8002 (answer), 8003 (interaction) and 8080 (frontend). Each service mounts its source directory as a volume, runs Uvicorn with `--reload`, loads its `.env.dev`, and uses `restart: unless-stopped`. Compose does not run PostgreSQL; the databases are external. Inside Compose, base URLs must point at container names on port 8000.

**Local run.** `./dev.sh` starts all five services with `--reload` on ports 8000 to 8003 and 8080, each from its own directory with its own `venv/` and `.env`, prefixing log lines with the service name. Services without a `venv/` are skipped; Ctrl-C stops all of them.

**Migrations.** Alembic, per backend, run from the service directory (`alembic upgrade head`). The apps do not create tables on startup.

**CI.** `.github/workflows/ci.yml` runs on pushes and pull requests to `main`, with one job per service that runs `docker build`. There is no test suite or linter.
