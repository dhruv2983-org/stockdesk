"""Domain errors; the API layer maps them to HTTP responses."""


class AppError(Exception):
    status = 500
    code = "internal_error"

    def __init__(self, message: str = "", **extra):
        super().__init__(message or self.code)
        self.message = message or self.code
        self.extra = extra


class NotAuthenticated(AppError):
    status, code = 401, "not_authenticated"


class ValidationFailed(AppError):
    status, code = 422, "validation_failed"


class Conflict(AppError):
    status, code = 409, "conflict"


class RiskRejected(AppError):
    status, code = 400, "risk_rejected"


class NotFound(AppError):
    status, code = 404, "not_found"


class BrokerError(AppError):
    status, code = 502, "broker_error"
