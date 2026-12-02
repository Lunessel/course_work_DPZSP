class DomainError(Exception):
    code = "domain_error"
    status = 400

    def __init__(self, message: str, details: dict | None = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}
        self.code = code or type(self).code


class ValidationError(DomainError):
    code = "validation_error"
    status = 422


class AuthenticationError(DomainError):
    code = "unauthenticated"
    status = 401


class ForbiddenError(DomainError):
    code = "forbidden"
    status = 403


class NotFoundError(DomainError):
    code = "not_found"
    status = 404


class ConflictError(DomainError):
    code = "conflict"
    status = 409


class InvalidTransition(ConflictError):
    code = "invalid_transition"
