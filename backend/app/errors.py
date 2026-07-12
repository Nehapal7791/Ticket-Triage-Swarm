"""Typed domain exceptions.

Agents and the repository raise these on *failures*. They never build HTTP
responses -- the API boundary maps them to the shared error envelope. A domain
*outcome* (a ticket that must be escalated) is NOT an error; it is a normal
result.
"""
from __future__ import annotations


class TriageError(Exception):
    """Base for all expected failures. Carries a stable code + HTTP status."""

    code: str = "INTERNAL_ERROR"
    http_status: int = 500

    def __init__(self, message: str, details: list[dict] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or []


class ValidationFailed(TriageError):
    code = "VALIDATION_ERROR"
    http_status = 422


class DataNotFoundError(TriageError):
    code = "DATA_NOT_FOUND"
    http_status = 404


class ProviderConfigError(TriageError):
    code = "PROVIDER_CONFIG_ERROR"
    http_status = 500


class ProviderUnavailableError(TriageError):
    code = "PROVIDER_UNAVAILABLE"
    http_status = 503
