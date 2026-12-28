"""Small Upstage chat adapter; game state and actions are handled elsewhere."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class UpstageError(Exception):
    """A provider request failed without exposing credentials or response data."""


def chat(messages: list[dict[str, str]], *, model: str = "solar-mini4", timeout: float = 15) -> str:
    api_key = os.environ.get("UPSTAGE_API_KEY", "").strip()
    if not api_key:
        raise UpstageError("UPSTAGE_API_KEY가 설정되지 않았습니다.")

    request = Request(
        "https://api.upstage.ai/v1/chat/completions",
        data=json.dumps({"model": model, "messages": messages, "max_tokens": 180}).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise UpstageError(f"Upstage 요청에 실패했습니다. (HTTP {error.code})") from error
    except (URLError, TimeoutError, OSError) as error:
        raise UpstageError("Upstage에 연결하지 못했습니다.") from error
    except (ValueError, UnicodeError) as error:
        raise UpstageError("Upstage의 응답을 읽을 수 없습니다.") from error

    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise UpstageError("Upstage 응답에 메시지가 없습니다.") from error
    if not isinstance(content, str) or not content.strip():
        raise UpstageError("Upstage가 빈 응답을 반환했습니다.")
    return content
