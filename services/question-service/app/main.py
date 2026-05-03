from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from . import models
from .database import engine
from .routers import question
from .routers import tag
from .config import settings


app = FastAPI(title="Argy-Bargy Question Service")

origins = ["*"]

app.add_middleware(
  CORSMiddleware,
  allow_origins=origins,
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

app.include_router(question.router)
app.include_router(tag.router)

@app.get("/")
def root():
  return {"message": "Question service is running..."}
