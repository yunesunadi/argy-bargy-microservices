# Argy-Bargy

A StackOverflow-style Q&A platform built as a set of independent **FastAPI microservices**. Users can register, ask questions, tag them, post answers, accept a "right" answer, comment, vote, and bookmark questions. A server-rendered frontend aggregates the backend APIs into a single web UI.

## Architecture

```
                         ┌──────────────────────────┐
         Browser ──────▶ │  frontend  (:8080)       │  Jinja2 UI, no database
                         │  aggregates backend APIs │
                         └────┬──────┬──────┬───────┘
                 httpx + JWT  │      │      │      │
          ┌───────────────────┘      │      │      └───────────────────┐
          ▼                          ▼      ▼                          ▼
 ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────────┐
 │ question-service │ │ user-service     │ │ answer-service   │ │ interaction-service  │
 │ :8000            │ │ :8001            │ │ :8002            │ │ :8003                │
 │ questions, tags  │ │ users, JWT login │ │ answers,         │ │ comments, votes,     │
 │                  │ │                  │ │ right_answers    │ │ bookmarks            │
 └────────┬─────────┘ └────────┬─────────┘ └────────┬─────────┘ └──────────┬───────────┘
          │   question ⇄ answer ⇄ interaction: parent checks, cleanup    │
          ▼                    ▼                    ▼                      ▼
      PostgreSQL           PostgreSQL           PostgreSQL             PostgreSQL
```

| Service | Port | Responsibility |
|---|---|---|
| `question-service` | 8000 | Questions and tags (`/questions`, `/tags`) |
| `user-service` | 8001 | Users, registration, login / JWT issuing (`/users`, `/login`, `/register`) |
| `answer-service` | 8002 | Answers and accepted answers (`/answers`, `/right_answers`) |
| `interaction-service` | 8003 | Comments, votes, bookmarks (`/comments`, `/votes`, `/bookmarks`) |
| `frontend` | 8080 | Server-rendered web UI that calls the four APIs |

Each backend serves interactive API docs at `/docs` (Swagger UI).

### Key design decisions

- **Database per service.** Each backend owns its own PostgreSQL database. There are no cross-service foreign keys; references to entities owned by another service (`author_id`, `user_id`, `question_id`, `entity_id`) are plain integer columns. Comments and votes are polymorphic via an `entity` enum (`question` | `answer`) plus `entity_id`.
- **RS256 JWT auth.** Only `user-service` issues tokens (payload `{"user_id": ..., "iss": "argy-bargy-user-service"}`), signed with an RSA private key that only it holds. All other services and the frontend verify tokens locally with the matching public key, so none of them can mint a token, even if compromised.
- **Synchronous inter-service calls (httpx).** Backends trust the JWT for identity and do not call `user-service` on writes. Creates check that the parent question or answer exists in its owning service. The other backend-to-backend calls are:
  - `answer-service` → `question-service`: on accepting an answer, to check that the caller wrote the question.
  - `question-service` → `answer-service` and `interaction-service`: after a question is deleted, to remove its answers, comments, votes and bookmarks.
  - `answer-service` → `interaction-service`: after answers are deleted, to remove their comments and votes.
  - `interaction-service` → `question-service` and `answer-service`: before that cleanup, to confirm the question or answers are really gone.
- **Delete cleanup is best effort.** It runs in the background after the delete succeeds. If a service is down at that moment, the cleanup is skipped and a warning is logged; it is not retried. The cleanup endpoints (`DELETE /answers/cleanup/by_question/{id}`, `DELETE /cleanup/questions/{id}`, `DELETE /cleanup/answers?ids=...`) need no token: each refuses with `409` unless the parent question or answer no longer exists, so all a caller can remove is leftover data.
- **Accepted answers.** Only a question's author can accept an answer, and a question has at most one accepted answer: accepting another one moves the mark.
- **One vote and one bookmark per user.** Unique constraints in `interaction-service` allow one vote per user on each question or answer and one bookmark per user on each question; a duplicate returns `409`.
- **Frontend as aggregator.** The frontend fans out to several services per page and stitches the results together. Backends therefore expose batch lookup endpoints (e.g. `/questions/by_ids`, `/users/info_by_user_ids`, `/answers/stats_by_question_ids`, `/votes/stats_by_entity_ids`). Partial backend failures are shown as a warning toast instead of failing the page.
- **Cookie session in the browser.** On login the frontend stores the JWT in an `httponly` `access_token` cookie and forwards it to backends as `Authorization: Bearer <token>`.

## Technology stack

| Layer | Technologies |
|---|---|
| Language / runtime | Python 3.12 |
| Web framework | FastAPI, Uvicorn, Starlette |
| Data | PostgreSQL (hosted, SSL required — e.g. Neon), SQLAlchemy 2, Alembic, psycopg2 |
| Validation / config | Pydantic v2, pydantic-settings, python-dotenv |
| Auth | python-jose + cryptography (RS256 JWT), passlib + bcrypt (password hashing) |
| Service-to-service | httpx |
| Frontend | Jinja2 templates, Bootstrap 5, jQuery, Summernote (rich-text editor), Font Awesome |
| Containers / CI | Docker, Docker Compose, GitHub Actions |

## Getting started

### Prerequisites

- Docker and Docker Compose (recommended), **or** Python 3.12 for running services locally
- Four PostgreSQL databases (one per backend). By default connections use `sslmode=require&channel_binding=require`, so a hosted provider such as Neon works out of the box; set `DATABASE_SSLMODE` to use a local Postgres without SSL.

### 1. Configure environment variables

Env files are git-ignored. Each service reads `.env` when run locally; Docker Compose uses `.env.dev`. Create them in each service directory:

**Backends** (`question-service`, `user-service`, `answer-service`, `interaction-service`):

```env
DATABASE_HOSTNAME=your-db-host
DATABASE_PORT=5432
DATABASE_NAME=your_db_name
DATABASE_USERNAME=your_db_user
DATABASE_PASSWORD=your_db_password
# DATABASE_SSLMODE=require   # optional; default "require" (adds channel_binding=require). Use "disable" for a local Postgres.
```

Service-specific additions:

| Service | Extra variables |
|---|---|
| `user-service` | `ACCESS_TOKEN_EXPIRE_MINUTES=60`, `JWT_PRIVATE_KEY` |
| `question-service` | `JWT_PUBLIC_KEY`, `USER_SERVICE_BASE_URL`, `ANSWER_SERVICE_BASE_URL`, `INTERACTION_SERVICE_BASE_URL` |
| `answer-service` | `JWT_PUBLIC_KEY`, `USER_SERVICE_BASE_URL`, `QUESTION_SERVICE_BASE_URL`, `INTERACTION_SERVICE_BASE_URL` |
| `interaction-service` | `JWT_PUBLIC_KEY`, `USER_SERVICE_BASE_URL`, `QUESTION_SERVICE_BASE_URL`, `ANSWER_SERVICE_BASE_URL` |

In the backends, `USER_SERVICE_BASE_URL` is only used for the login URL in Swagger UI's **Authorize** dialog.

**Frontend** (`frontend/.env`):

```env
QUESTION_SERVICE_BASE_URL=http://127.0.0.1:8000
USER_SERVICE_BASE_URL=http://127.0.0.1:8001
ANSWER_SERVICE_BASE_URL=http://127.0.0.1:8002
INTERACTION_SERVICE_BASE_URL=http://127.0.0.1:8003
JWT_PUBLIC_KEY="-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----"
# DISPLAY_TIMEZONE=Asia/Bangkok   # optional; IANA zone used to display dates
```

The frontend always reads `frontend/.env` (resolved from its own location), so it does not depend on the working directory.

**JWT keys.** `user-service` needs `JWT_PRIVATE_KEY`; the other four need the matching `JWT_PUBLIC_KEY` (PEM, either multi-line in double quotes or on one line with literal `\n`). Generate an RSA key pair, for example with OpenSSL:

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out jwt_private.pem
openssl pkey -in jwt_private.pem -pubout -out jwt_public.pem
awk '{printf "%s\\n", $0}' jwt_private.pem   # one-line form for JWT_PRIVATE_KEY
awk '{printf "%s\\n", $0}' jwt_public.pem    # one-line form for JWT_PUBLIC_KEY
```

Put the private key in `user-service`'s `.env` / `.env.dev` and the public key in the other four, then delete the `.pem` files. Use a separate pair per environment. Rotating the key logs everyone out.

In production, set the same variables in your hosting platform's secret store. Only user-service should ever get the private key.

Base URLs default to `http://127.0.0.1:800x` when omitted, which suits local runs. Inside Docker Compose, point them at the container names on the internal port instead, e.g. `USER_SERVICE_BASE_URL=http://user-service:8000`. If a base URL is wrong, most features still work, but accepting an answer fails and delete cleanup is skipped with a logged warning.

### 2. Run the database migrations

Run once per backend, from the service directory, and again whenever new migrations are pulled:

```bash
cd user-service
alembic upgrade head
```

This migrates the database configured in that directory's `.env`. To migrate the Docker Compose database (`.env.dev`), run it inside the container instead:

```bash
docker compose -f docker-compose-dev.yml exec interaction-service alembic upgrade head
```

> **Note:** the `interaction-service` migration `a351169f596d` adds the one-vote / one-bookmark unique constraints. It first **deletes existing duplicate votes and bookmarks**, keeping the oldest of each. Back up the database first if you need those rows.

### 3a. Run everything with Docker Compose

```bash
docker compose -f docker-compose-dev.yml up --build
```

Source directories are mounted as volumes and Uvicorn runs with `--reload`, so code changes apply immediately. Open the app at <http://localhost:8080>.

### 3b. Run all services locally (without Docker)

Once each service has a `venv/` with its requirements installed (see 3c) and a `.env`, start all five from the project root:

```bash
./dev.sh
```

Each service runs with `--reload` on its port from the service table, and its log lines are prefixed with the service name. Services without a `venv/` are skipped. Ctrl-C stops them all.

### 3c. Run a single service locally

Run from inside the service directory, because backend configs read `.env` relative to the current working directory:

```bash
cd question-service
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Use the port from the service table so the default base URLs line up.

## Development workflow

- **Database changes:** edit `app/models.py`, then generate and apply a migration from the service directory:
  ```bash
  alembic revision --autogenerate -m "describe change"
  alembic upgrade head
  ```
  `alembic/env.py` builds the database URL from `app.config.settings` and autogenerates from `app.models.Base.metadata`.
- **Adding a UI feature:** usually means adding a batch/lookup endpoint to the owning backend, a matching wrapper in `frontend/app/clients/*_client.py`, then using it in a frontend router and template.
- **Frontend conventions:** pages are plain form POSTs followed by a `303` redirect. User feedback goes through a `toast` dict (`{"type": "success" | "warning" | "error", "message": ...}`) in the template context. Shared partials live in `templates/_*.html`.
- **Dates:** backends return UTC timestamps; the frontend's `format_date` / `format_date_short` helpers convert them to `DISPLAY_TIMEZONE` for display.
- **Pagination:** some lists are paginated by the backend (`limit` / `skip` / `search` plus a `/count` endpoint); others are fetched whole and paginated in the frontend via `utils.paginate_list`.
- **Code style:** Python is indented with 2 spaces.
- **CI:** `.github/workflows/ci.yml` builds the Docker image of each service on pushes and pull requests to `main`. There is no automated test suite or linter yet.

## Directory structure

```
argy-bargy-microservices/
├── docker-compose-dev.yml      # Dev stack: all five services with hot reload
├── dev.sh                      # Run all five services locally (no Docker)
├── .github/workflows/ci.yml    # Docker build check per service
├── question-service/           # Questions & tags API
├── user-service/               # Users & authentication API
├── answer-service/             # Answers & accepted answers API
├── interaction-service/        # Comments, votes & bookmarks API
└── frontend/                   # Server-rendered web UI
```

Every backend service follows the same layout:

```
<service>/
├── Dockerfile
├── requirements.txt
├── alembic.ini
├── alembic/                # Migration environment and versions
└── app/
    ├── main.py             # FastAPI app and router registration
    ├── config.py           # pydantic-settings configuration
    ├── database.py         # SQLAlchemy engine and session
    ├── models.py           # ORM models
    ├── schemas.py          # Pydantic request/response models
    ├── oauth2.py           # JWT handling (get_current_user_id)
    ├── routers/            # API endpoints
    └── clients/            # httpx clients for other services (not in user-service)
```

The frontend has no database or migrations:

```
frontend/
├── app/
│   ├── main.py             # FastAPI app, static files, routers
│   ├── config.py           # Backend base URLs, JWT public key, display timezone
│   ├── oauth2.py           # Reads the access_token cookie / Bearer header
│   ├── core/templates.py   # Jinja2 environment and template globals
│   ├── clients/            # One client module per backend + shared http.py (pooled client, fetch_parallel)
│   ├── routers/            # question, tag and user pages
│   └── utils.py            # paginate_list and timezone-aware date formatting
├── templates/              # Jinja2 pages and shared _*.html partials
└── static/                 # CSS, JS (Summernote, tag input), images
```
