from enum import StrEnum


class ErrorCode(StrEnum):
    VIDEO_NOT_INITIALIZED = "VIDEO_NOT_INITIALIZED"
    RETRIEVAL_UNAVAILABLE = "RETRIEVAL_UNAVAILABLE"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    WEB_SEARCH_UNAVAILABLE = "WEB_SEARCH_UNAVAILABLE"
    INVALID_CHAT_REQUEST = "INVALID_CHAT_REQUEST"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ApplicationError(Exception):
    """Expected application failure with a stable client-facing code."""

    def __init__(self, code: ErrorCode, message: str, *, cause: Exception | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.cause = cause


def error_payload(error: Exception) -> dict[str, str]:
    if isinstance(error, ApplicationError):
        return {"code": error.code.value, "message": error.message}
    return {"code": ErrorCode.INTERNAL_ERROR.value, "message": "An unexpected error occurred."}
