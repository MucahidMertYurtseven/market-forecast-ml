"""Domain specific exceptions mapped to JSON API errors."""


class AppError(Exception):
    """Base class for expected application errors."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    status_code = 400
    code = "validation_error"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class DataNotFoundError(NotFoundError):
    code = "data_not_found"


class InsufficientDataError(AppError):
    status_code = 422
    code = "insufficient_data"


class UpstreamDataError(AppError):
    status_code = 502
    code = "upstream_data_error"
