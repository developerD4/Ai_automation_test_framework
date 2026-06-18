"""
Google Gemini provider via the google-genai SDK.
Default for high-volume bulk generation — free tier supports ~1,500 requests/day,
which aligns with the 1,500+ test case backlog conversion effort.
Requires: GOOGLE_AI_API_KEY env var.
Model: gemini-2.0-flash (free tier, supports structured JSON output).
"""
import os
from google import genai
from google.genai import types
from ai_services.providers.base_provider import BaseProvider


class GeminiProvider(BaseProvider):
    MODEL = "gemini-2.0-flash"

    def __init__(self):
        api_key = os.getenv("GOOGLE_AI_API_KEY")
        if not api_key:
            raise EnvironmentError("GOOGLE_AI_API_KEY is not set.")
        self._client = genai.Client(api_key=api_key)

    def complete(self, prompt: str, system: str = "You are a QA automation expert.", max_tokens: int = 2048) -> str:
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        response = self._client.models.generate_content(
            model=self.MODEL,
            contents=full_prompt,
            config=types.GenerateContentConfig(max_output_tokens=max_tokens),
        )
        return response.text
