from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

import httpx

http_client = httpx.Client(
  timeout=5.0,
  limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
)

_executor = ThreadPoolExecutor(max_workers=32, thread_name_prefix="backend-call")

def fetch_parallel(calls: dict[str, tuple[str, Callable[[], Any]]], errors: list[str]) -> dict[str, Any]:
  """Run independent backend calls concurrently."""
  futures = {key: _executor.submit(fn) for key, (_, fn) in calls.items()}
  results: dict[str, Any] = {}

  for key, future in futures.items():
    service = calls[key][0]
    try:
      results[key] = future.result()
    except (httpx.HTTPStatusError, httpx.RequestError) as exc:
      if not any(error.startswith(f"{service} failed") for error in errors):
        errors.append(f"{service} failed: {exc}")

  return results
