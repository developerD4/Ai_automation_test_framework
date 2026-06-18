"""
Anthropic Claude provider.
Retained for quality-sensitive, low-volume touchpoints (RCA by default).
Requires: ANTHROPIC_API_KEY env var.
"""
import os
from anthropic import Anthropic
from ai_services.providers.base_provider import BaseProvider


class AnthropicProvider(BaseProvider):
    MODEL = "claude-sonnet-4-6"

    def __init__(self):
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise EnvironmentError("ANTHROPIC_API_KEY is not set.")
        self._client = Anthropic(api_key=api_key)

    def complete(self, prompt: str, system: str = "You are a QA automation expert.", max_tokens: int = 2048) -> str:
        response = self._client.messages.create(
            model=self.MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text
