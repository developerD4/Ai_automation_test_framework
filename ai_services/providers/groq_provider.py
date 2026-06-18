"""
Groq provider — three model tiers, all free-tier, all via the same API key.

Touchpoint → model mapping (all overridable via env vars):
  generation / data  → GROQ_MODEL_GENERATION  default=llama-3.3-70b-versatile
  healing            → GROQ_MODEL_HEALING      default=llama-3.1-8b-instant  (speed-optimised)
  rca                → GROQ_MODEL_RCA          default=nous-hermes-2-mixtral-8x7b-4096

The Hermes model (NousResearch Hermes 2) is used for RCA because it excels at
structured reasoning and classification tasks — exactly what failure root-cause
analysis needs.

Requires: GROQ_API_KEY env var.
"""
import os
from groq import Groq
from ai_services.providers.base_provider import BaseProvider

_MODEL_GENERATION = os.getenv("GROQ_MODEL_GENERATION", "llama-3.3-70b-versatile")
_MODEL_HEALING    = os.getenv("GROQ_MODEL_HEALING",    "llama-3.1-8b-instant")
_MODEL_RCA        = os.getenv("GROQ_MODEL_RCA",        "llama-3.3-70b-versatile")


class GroqProvider(BaseProvider):

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError("GROQ_API_KEY is not set.")
        self._client = Groq(api_key=api_key)

    def _model_for(self, touchpoint: str) -> str:
        return {
            "healing": _MODEL_HEALING,
            "rca":     _MODEL_RCA,
        }.get(touchpoint, _MODEL_GENERATION)

    def complete(
        self,
        prompt: str,
        system: str = "You are a QA automation expert.",
        max_tokens: int = 2048,
        touchpoint: str = "generation",
    ) -> str:
        model = self._model_for(touchpoint)
        response = self._client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            max_tokens=max_tokens,
        )
        return response.choices[0].message.content
