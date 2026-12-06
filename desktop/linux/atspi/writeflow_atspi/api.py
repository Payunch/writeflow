from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_API_BASE = "https://writeflow.141.148.222.24.sslip.io/api/v1"
API_BASE = os.environ.get("WRITEFLOW_API_BASE_URL", DEFAULT_API_BASE).rstrip("/")
if not API_BASE.startswith("https://"):
    raise RuntimeError("WriteFlow AT-SPI requires an HTTPS API URL")


class APIError(RuntimeError):
    pass


def _request(
    path: str,
    *,
    method: str = "GET",
    body: Optional[Dict[str, Any]] = None,
    token: Optional[str] = None,
) -> Dict[str, Any]:
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(f"{API_BASE}{path}", data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        try:
            payload = json.loads(error.read().decode("utf-8"))
            detail = payload.get("detail", "Request failed")
        except (json.JSONDecodeError, UnicodeDecodeError):
            detail = "Request failed"
        raise APIError(str(detail)) from None
    except (TimeoutError, URLError) as error:
        raise APIError("Could not reach the WriteFlow HTTPS service") from error
    except json.JSONDecodeError as error:
        raise APIError("WriteFlow returned an invalid response") from error


def login(email: str, password: str) -> Dict[str, Any]:
    return _request(
        "/auth/login",
        method="POST",
        body={"email": email, "password": password},
    )


def current_user(token: str) -> Dict[str, Any]:
    return _request("/auth/me", token=token)


def check_text(token: str, text: str) -> Dict[str, Any]:
    return _request(
        "/check",
        method="POST",
        body={"text": text, "mode": "fluent"},
        token=token,
    )


def send_feedback(token: str, log_id: int, accepted: bool) -> None:
    _request(
        "/feedback",
        method="POST",
        body={"log_id": log_id, "accepted": accepted},
        token=token,
    )
