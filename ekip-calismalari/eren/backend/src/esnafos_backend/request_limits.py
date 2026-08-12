"""Small pure-ASGI request body limit for JSON API endpoints."""

from __future__ import annotations

import json
from typing import Any


class _RequestBodyTooLarge(Exception):
    pass


class RequestBodyLimitMiddleware:
    """Reject both declared and chunked bodies above a fixed byte limit."""

    def __init__(
        self,
        app: Any,
        max_body_bytes: int,
        image_upload_max_body_bytes: int | None = None,
    ) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.image_upload_max_body_bytes = image_upload_max_body_bytes

    def _request_limit(self, scope: dict) -> int:
        path = str(scope.get("path", ""))
        if (
            self.image_upload_max_body_bytes is not None
            and scope.get("method") == "POST"
            and path.startswith("/api/v1/products/")
            and path.endswith("/image")
        ):
            return self.image_upload_max_body_bytes
        return self.max_body_bytes

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        request_limit = self._request_limit(scope)
        content_length: int | None = None
        for name, value in scope.get("headers", ()):
            if name.lower() == b"content-length":
                try:
                    content_length = int(value.decode("ascii"))
                except (UnicodeDecodeError, ValueError):
                    await self._send_error(send, 400, "Content-Length geçersiz.")
                    return
                if content_length < 0:
                    await self._send_error(send, 400, "Content-Length geçersiz.")
                    return
                break
        if content_length is not None and content_length > request_limit:
            await self._send_error(send, 413, "İstek gövdesi izin verilen sınırı aşıyor.")
            return

        received_bytes = 0

        async def limited_receive() -> dict:
            nonlocal received_bytes
            message = await receive()
            if message.get("type") == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > request_limit:
                    raise _RequestBodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _RequestBodyTooLarge:
            await self._send_error(send, 413, "İstek gövdesi izin verilen sınırı aşıyor.")

    @staticmethod
    async def _send_error(send: Any, status_code: int, detail: str) -> None:
        body = json.dumps(
            {"detail": detail}, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": [
                    (b"content-type", b"application/json; charset=utf-8"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
