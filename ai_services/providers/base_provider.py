"""
Abstract interface that every provider adapter must implement.
Swapping providers requires only adding a new class here and registering
it in ai_client._REGISTRY — no changes to test or page-object code.
"""
from abc import ABC, abstractmethod


class BaseProvider(ABC):

    @abstractmethod
    def complete(self, prompt: str, system: str, max_tokens: int) -> str:
        """Send a completion request and return the response text."""

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}>"
