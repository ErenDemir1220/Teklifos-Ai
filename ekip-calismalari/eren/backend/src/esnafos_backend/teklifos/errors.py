"""Error envelope used only by new TEKLİFOS routes."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from starlette.responses import Response


class TeklifosError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
            }
        },
    )


def _http_error_code(status_code: int) -> str:
    return {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMITED",
    }.get(status_code, "REQUEST_FAILED")


class TeklifosRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        original_handler = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                return await original_handler(request)
            except TeklifosError as exc:
                return _error_response(
                    exc.status_code, exc.code, exc.message, exc.details
                )
            except RequestValidationError as exc:
                fields = [
                    {
                        "field": ".".join(str(item) for item in error["loc"]),
                        "message": error["msg"],
                        "type": error["type"],
                    }
                    for error in exc.errors()
                ]
                return _error_response(
                    422,
                    "VALIDATION_ERROR",
                    "Gönderilen alanları kontrol edin.",
                    {"fields": fields},
                )
            except HTTPException as exc:
                if isinstance(exc.detail, dict):
                    code = str(exc.detail.get("code", _http_error_code(exc.status_code)))
                    message = str(exc.detail.get("message", "İstek tamamlanamadı."))
                    details = dict(exc.detail.get("details") or {})
                else:
                    code = _http_error_code(exc.status_code)
                    message = str(exc.detail)
                    details = {}
                return _error_response(exc.status_code, code, message, details)

        return handler
