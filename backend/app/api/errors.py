from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.domain.errors import DomainError


def _response(status: int, code: str, message: str, details: dict | None = None, headers=None):
    body = {"code": code, "message": message, "details": details or {}}
    return JSONResponse(body, status_code=status, headers=headers)


def _domain_error(_: Request, error: DomainError):
    return _response(error.status, error.code, error.message, error.details)


def _validation_error(_: Request, error: RequestValidationError):
    # "input" is dropped on purpose: it may contain a password or a card number
    errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in error.errors()]
    return _response(422, "validation_error", "Некоректні дані", {"errors": errors})


def _http_error(_: Request, error: HTTPException):
    code = f"http_{error.status_code}"
    return _response(error.status_code, code, str(error.detail), headers=error.headers)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(HTTPException, _http_error)
