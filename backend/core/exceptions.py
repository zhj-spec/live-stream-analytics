"""Application exception hierarchy for clean error handling.

All business-logic errors extend AppException, which maps to HTTP
responses via RFC 7807 Problem Details (application/problem+json).
"""

from typing import Any, Optional


class AppException(Exception):
    """Base application exception with HTTP status mapping."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    detail: str = "An unexpected error occurred"
    headers: dict[str, str] = {}

    def __init__(
        self,
        detail: Optional[str] = None,
        error_code: Optional[str] = None,
        headers: Optional[dict[str, str]] = None,
        **extra: Any,
    ):
        self.detail = detail or self.detail
        self.error_code = error_code or self.error_code
        self.headers = headers or self.headers
        self.extra = extra
        super().__init__(self.detail)

    def to_problem_detail(self) -> dict:
        """Convert to RFC 7807 Problem Details format."""
        return {
            "type": f"https://api.example.com/errors/{self.error_code.lower()}",
            "title": self.__class__.__name__,
            "status": self.status_code,
            "detail": self.detail,
            "error_code": self.error_code,
            **self.extra,
        }


# ---- Auth Exceptions ----
class AuthenticationError(AppException):
    status_code = 401
    error_code = "AUTHENTICATION_ERROR"
    detail = "Authentication failed"


class InvalidCredentialsError(AuthenticationError):
    error_code = "INVALID_CREDENTIALS"
    detail = "Invalid username or password"


class TokenExpiredError(AuthenticationError):
    error_code = "TOKEN_EXPIRED"
    detail = "Token has expired"


class TokenInvalidError(AuthenticationError):
    error_code = "TOKEN_INVALID"
    detail = "Token is invalid"


# ---- Authorization Exceptions ----
class AuthorizationError(AppException):
    status_code = 403
    error_code = "AUTHORIZATION_ERROR"
    detail = "Insufficient permissions"


# ---- Resource Exceptions ----
class NotFoundError(AppException):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(AppException):
    status_code = 409
    error_code = "CONFLICT"


# ---- Validation Exceptions ----
class ValidationError(AppException):
    status_code = 422
    error_code = "VALIDATION_ERROR"
    detail = "Validation failed"


class BadRequestError(AppException):
    status_code = 400
    error_code = "BAD_REQUEST"
    detail = "Bad request"


# ---- Service Exceptions ----
class ServiceUnavailableError(AppException):
    status_code = 503
    error_code = "SERVICE_UNAVAILABLE"
    detail = "Service temporarily unavailable"


class KafkaConnectionError(ServiceUnavailableError):
    error_code = "KAFKA_CONNECTION_ERROR"
    detail = "Kafka connection failed"


class RedisConnectionError(ServiceUnavailableError):
    error_code = "REDIS_CONNECTION_ERROR"
    detail = "Redis connection failed"


class HiveQueryError(ServiceUnavailableError):
    error_code = "HIVE_QUERY_ERROR"
    detail = "Hive query execution failed"


class HBaseConnectionError(ServiceUnavailableError):
    error_code = "HBASE_CONNECTION_ERROR"
    detail = "HBase connection failed"


# ---- Rate Limiting ----
class RateLimitExceededError(AppException):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"
    detail = "Too many requests"

    def __init__(self, retry_after: int = 60, **extra):
        super().__init__(
            detail=f"Too many requests. Retry after {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
            retry_after=retry_after,
            **extra,
        )
