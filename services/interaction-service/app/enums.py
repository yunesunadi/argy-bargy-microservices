from enum import Enum

class VoteType(str, Enum):
  UP = "up"
  DOWN = "down"

class EntityType(str, Enum):
  QUESTION = "question"
  ANSWER = "answer"
