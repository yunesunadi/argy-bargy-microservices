from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from .clients.http import http_client
from .routers import question, tag, user


@asynccontextmanager
async def lifespan(app: FastAPI):
  yield
  http_client.close()

app = FastAPI(title="Argy-Bargy Frontend", lifespan=lifespan)

_static = Path(__file__).resolve().parent.parent / "static"
if _static.is_dir():
  app.mount("/static", StaticFiles(directory=str(_static)), name="static")

app.include_router(question.router)
app.include_router(tag.router)
app.include_router(user.router)
