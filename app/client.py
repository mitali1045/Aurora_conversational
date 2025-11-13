# app/client.py
import os, httpx, time
from typing import Any, Dict, List, Tuple
from dotenv import load_dotenv
load_dotenv()

MESSAGES_URL = os.getenv(
    "MESSAGES_URL",
    "https://november7-730026606190.europe-west1.run.app/messages/",
)
TIMEOUT_SEC = 20.0
TTL_SECONDS = int(os.getenv("MESSAGES_TTL_SECONDS", "90"))
_cache: Dict[str, Tuple[float, Any]] = {}

def _normalize_payload(data: Any) -> List[Dict[str, Any]]:
    """
    Accept either:
      - a top-level list
      - or a dict with a common container key like 'messages' / 'items' / 'data'
    and return a list[dict]. Raises if none match.
    """
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in ("messages", "items", "data", "results"):
            v = data.get(k)
            if isinstance(v, list):
                return v

    if isinstance(data, dict) and any(isinstance(v, (str, int, float)) for v in data.values()):
        return [data]
    raise ValueError("Expected a JSON list or an object containing a list under 'messages'/'items'/'data'.")

def fetch_messages(force_refresh: bool = False) -> List[Dict[str, Any]]:
    now = time.time()
    if not force_refresh and "messages" in _cache and _cache["messages"][0] > now:
        return _cache["messages"][1]

    with httpx.Client(timeout=TIMEOUT_SEC, follow_redirects=True,
                      headers={"Accept": "application/json"}) as client:
        r = client.get(MESSAGES_URL)
        r.raise_for_status()
        data = r.json()

    msgs = _normalize_payload(data)
    _cache["messages"] = (now + TTL_SECONDS, msgs)
    return msgs
