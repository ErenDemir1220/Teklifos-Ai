"""Bounded, redirect-safe HTTP transport for external analysis providers."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .config import ANALYSIS_MAX_RESPONSE_BYTES, ANALYSIS_TIMEOUT_SECONDS


class AnalysisProviderError(RuntimeError):
    """A safe, non-secret provider failure suitable for preview metadata."""


class RejectRedirects(HTTPRedirectHandler):
    """Never forward provider credentials to a redirect destination."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def post_json(url: str, token: str, payload: dict[str, Any]) -> Any:
    body = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": "EsnafOS-Backend/0.1",
    }
    if token.strip():
        headers["Authorization"] = f"Bearer {token.strip()}"
    request = Request(url, data=body, headers=headers, method="POST")
    try:
        opener = build_opener(RejectRedirects())
        with opener.open(request, timeout=ANALYSIS_TIMEOUT_SECONDS) as response:  # nosec B310
            status = getattr(response, "status", 200)
            if not 200 <= status < 300:
                raise AnalysisProviderError("Analiz servisi isteği kabul etmedi.")
            raw = response.read(ANALYSIS_MAX_RESPONSE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise AnalysisProviderError("Analiz servisine ulaşılamadı.") from exc

    if len(raw) > ANALYSIS_MAX_RESPONSE_BYTES:
        raise AnalysisProviderError("Analiz servisi yanıt sınırını aştı.")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AnalysisProviderError("Analiz servisi geçerli JSON döndürmedi.") from exc
