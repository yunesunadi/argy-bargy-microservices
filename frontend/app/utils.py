from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .config import settings

DISPLAY_TZ = ZoneInfo(settings.display_timezone)

def paginate_list(items: list, page: int, per_page: int) -> tuple[list, int]:
  total = len(items)
  skip = (page - 1) * per_page
  return items[skip : skip + per_page], total

def _to_display_tz(iso_string):
  dt = datetime.fromisoformat(iso_string.replace("Z", "+00:00"))
  if dt.tzinfo is None:
    dt = dt.replace(tzinfo=timezone.utc)
  return dt.astimezone(DISPLAY_TZ)

def format_date(iso_string):
  return _to_display_tz(iso_string).strftime('%d-%m-%Y %I:%M %p')

def format_date_short(iso_string):
  return _to_display_tz(iso_string).strftime('%d %b %Y')
