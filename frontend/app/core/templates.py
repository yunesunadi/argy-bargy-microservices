from pathlib import Path
from fastapi.templating import Jinja2Templates
from ..oauth2 import is_authenticated_request, get_current_user
from ..utils import format_date, format_date_short

BASE_DIR = Path(__file__).resolve().parent.parent.parent

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.globals["user_authenticated"] = is_authenticated_request
templates.env.globals["current_user"] = get_current_user
templates.env.globals["format_date"] = format_date
templates.env.globals["format_date_short"] = format_date_short
