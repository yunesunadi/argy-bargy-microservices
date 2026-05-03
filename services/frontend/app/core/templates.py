from pathlib import Path
from fastapi.templating import Jinja2Templates
from ..oauth2 import is_authenticated_request

BASE_DIR = Path(__file__).resolve().parent.parent.parent

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.globals["user_authenticated"] = is_authenticated_request
