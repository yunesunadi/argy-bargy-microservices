from datetime import datetime

def format_date(iso_string):
  dt = datetime.fromisoformat(iso_string.replace("Z", "+00:00"))
  return dt.strftime('%d-%m-%Y %H:%M %p')

def format_date_short(iso_string):
  dt = datetime.fromisoformat(iso_string.replace("Z", "+00:00"))
  return dt.strftime('%d %b %Y')