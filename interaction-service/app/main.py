from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from . import models
from .database import engine
from .routers import bookmark, comment, vote, cleanup
from .config import settings

app = FastAPI(title="Argy-Bargy Interaction Service")

origins = ["*"]

app.add_middleware(
  CORSMiddleware,
  allow_origins=origins,
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

app.include_router(bookmark.router)
app.include_router(comment.router)
app.include_router(vote.router)
app.include_router(cleanup.router)

@app.get("/")
def root():
  return {"message": "Interaction service is running..."}
