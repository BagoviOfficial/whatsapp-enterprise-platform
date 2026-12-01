from abc import ABC, abstractmethod


class ProviderError(Exception):
    """Sanitised provider failure. Do not include credentials or raw response bodies."""


class ProviderAdapter(ABC):
    provider_name = None

    @abstractmethod
    def validate(self, context):
        """Validate required non-secret configuration and credential names."""
