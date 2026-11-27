"""Errors the persistence and service layers raise for the caller to handle."""


class ProcdayError(Exception):
    """Base class for errors that are reported to the user."""


class NotFoundError(ProcdayError):
    """The requested record does not exist."""


class ConflictError(ProcdayError):
    """The record already exists or clashes with a stored record."""


class InvalidInputError(ProcdayError, ValueError):
    """The input was rejected, either before storage or by the database."""


class ModelUnavailableError(ProcdayError):
    """The assistant's language model is not configured or its provider failed; nothing was changed."""


class ConfirmationRequired(ProcdayError):
    """The request is sensitive and was held, not run; pass `token` to `confirm` to run it."""

    def __init__(self, token: str, message: str) -> None:
        super().__init__(message)
        self.token = token
        self.message = message
