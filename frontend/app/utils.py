from datetime import datetime

def paginate_list(items: list, page: int, per_page: int) -> tuple[list, int]:
  total = len(items)
  skip = (page - 1) * per_page
  return items[skip : skip + per_page], total

def format_date(iso_string):
  dt = datetime.fromisoformat(iso_string.replace("Z", "+00:00"))
  return dt.strftime('%d-%m-%Y %H:%M %p')

def format_date_short(iso_string):
  dt = datetime.fromisoformat(iso_string.replace("Z", "+00:00"))
  return dt.strftime('%d %b %Y')