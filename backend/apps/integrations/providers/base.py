from abc import ABC, abstractmethod


class ProviderError(Exception):
    """Sanitised provider failure; never include credentials or raw response bodies."""

    def __init__(self, message, *, code="provider_error", retryable=False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


class ProviderAdapter(ABC):
    provider_name = None

    @abstractmethod
    def validate(self, context):
        """Validate required non-secret configuration and credential names."""
