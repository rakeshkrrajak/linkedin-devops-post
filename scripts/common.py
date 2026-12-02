"""Shared standard-library helpers for the LinkedIn drafting workflow."""

import json
from urllib.parse import urlsplit
import urllib.error
import urllib.request


class APIError(Exception):
    def __init__(self, status, body):
        super().__init__(f"HTTP {status}")
        self.status = status
        self.body = body


def request(method, url, headers=None, data=None, timeout=30):
    req = urllib.request.Request(
        url,
        data=data,
        headers=headers or {},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, response.read(), response.headers
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise APIError(exc.code, body) from None
    except urllib.error.URLError:
        raise RuntimeError("Network request failed") from None


def request_json(method, url, headers=None, body=None, timeout=30):
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    response_status, response_body, response_headers = request(
        method,
        url,
        headers=headers,
        data=data,
        timeout=timeout,
    )
    if not response_body:
        return response_status, None, response_headers
    try:
        parsed = json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        content_type = response_headers.get("Content-Type", "unknown")
        snippet = response_body[:200].decode("utf-8", errors="replace")
        raise RuntimeError(
            f"{urlsplit(url).hostname} returned invalid JSON "
            f"(HTTP {response_status}, {content_type}): {snippet!r}"
        ) from None
    return response_status, parsed, response_headers


def github_headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    }
