"""
Ollama provider — local model inference, zero API cost, no rate limits.
Default model: nous-hermes3 (NousResearch Hermes 3, Llama-3.1 based).

Hermes is used for RCA because it excels at structured reasoning, tool-use,
and classification — exactly what failure root-cause analysis requires.

Setup (one-time):
  1. Install Ollama: https://ollama.com/download
  2. Pull the Hermes model:  ollama pull nous-hermes3
  3. Ollama starts automatically and serves at http://localhost:11434

Env vars:
  OLLAMA_HOST              default=http://localhost:11434
  OLLAMA_MODEL_RCA         default=nous-hermes3
  OLLAMA_MODEL_GENERATION  default=nous-hermes3  (or any other local model)
  OLLAMA_MODEL_HEALING     default=nous-hermes3
"""
import os
import requests
from ai_services.providers.base_provider import BaseProvider

_HOST             = os.getenv("OLLAMA_HOST",             "http://localhost:11434")
_MODEL_RCA        = os.getenv("OLLAMA_MODEL_RCA",        "nous-hermes3")
_MODEL_GENERATION = os.getenv("OLLAMA_MODEL_GENERATION", "nous-hermes3")
_MODEL_HEALING    = os.getenv("OLLAMA_MODEL_HEALING",    "nous-hermes3")


class OllamaProvider(BaseProvider):

    def _model_for(self, touchpoint: str) -> str:
        return {
            "rca":     _MODEL_RCA,
            "healing": _MODEL_HEALING,
        }.get(touchpoint, _MODEL_GENERATION)

    def complete(
        self,
        prompt: str,
        system: str = "You are a QA automation expert.",
        max_tokens: int = 2048,
        touchpoint: str = "generation",
    ) -> str:
        model = self._model_for(touchpoint)
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "options": {"num_predict": max_tokens},
        }
        try:
            resp = requests.post(
                f"{_HOST}/api/chat",
                json=payload,
                timeout=120,
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"]
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                f"Cannot reach Ollama at {_HOST}. "
                "Is Ollama running? Start it with: ollama serve"
            )
        except requests.exceptions.HTTPError as exc:
            body = exc.response.json() if exc.response else {}
            raise RuntimeError(
                f"Ollama error {exc.response.status_code}: {body.get('error', exc)}\n"
                f"Is the model pulled? Run: ollama pull {model}"
            ) from exc
