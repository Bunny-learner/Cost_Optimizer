
import json
import re
import time
from typing import Any

import httpx
from huggingface_hub import InferenceClient
from huggingface_hub.errors import HfHubHTTPError

from cost_optimizer.config.settings import settings


class LLMError(Exception):
    """Raised when the LLM request or response processing fails."""


class LLMClient:
    """Reusable client for generating structured JSON using Hugging Face or an OpenAI-compatible endpoint."""

    def __init__(self):
        self.base_url = settings.llm_base_url.strip().rstrip("/")
        if self.base_url:
            self.client = None
            self.api_key = settings.llm_api_key or settings.hf_token or "ollama"
        else:
            if not settings.hf_token:
                raise LLMError(
                    "HF_TOKEN is missing. Configure it in your project .env file "
                    "(or set LLM_BASE_URL for a local Ollama/OpenAI-compatible endpoint)."
                )

            self.client = InferenceClient(
                model=settings.model_id,
                token=settings.hf_token,
                timeout=settings.llm_timeout,
            )
            self.api_key = settings.hf_token

        self.max_attempts = settings.max_llm_retries + 1

    @staticmethod
    def _extract_json(content: str) -> Any:
        """Extract and parse JSON from an LLM response."""

        content = content.strip()

        # Remove Markdown code fences if the model includes them.
        content = re.sub(
            r"^```(?:json)?\s*",
            "",
            content,
            flags=re.IGNORECASE,
        )
        content = re.sub(r"\s*```$", "", content)

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        # Find the first JSON object or array in the response.
        decoder = json.JSONDecoder()

        for index, character in enumerate(content):
            if character in "[{":
                try:
                    result, _ = decoder.raw_decode(content[index:])
                    return result
                except json.JSONDecodeError:
                    continue

        raise LLMError("The model did not return valid JSON.")

    @staticmethod
    def _classify_error(exc: Exception) -> tuple[str, bool]:
        """Return a clear error message and whether the error is retryable."""

        if isinstance(exc, LLMError):
            return str(exc), True

        if isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower():
            return (
                f"LLM request timed out after {settings.llm_timeout}s: {exc}",
                True,
            )

        if isinstance(exc, HfHubHTTPError):
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code in (401, 403):
                return (
                    "Authentication failed for Hugging Face Inference API. "
                    "Check that HF_TOKEN in .env is valid and has inference permissions.",
                    False,
                )
            if status_code == 402:
                return (
                    "Hugging Face Inference Providers quota/credits exhausted (HTTP 402 Payment Required). "
                    "Add pre-paid credits or upgrade to Hugging Face PRO at https://huggingface.co/settings/billing.",
                    False,
                )
            if status_code in (404, 410):
                return (
                    f"Model '{settings.model_id}' is unavailable or not found on Hugging Face.",
                    False,
                )
            if status_code == 400 and "model_not_supported" in str(exc):
                return (
                    f"Model '{settings.model_id}' is not supported by any enabled Hugging Face "
                    "Inference Provider. Update MODEL_ID in .env (e.g., to a model enabled in "
                    "your Hugging Face Inference Providers settings).",
                    False,
                )
            if status_code == 400:
                return (f"Hugging Face API bad request (HTTP 400): {exc}", False)
            return (f"Hugging Face API error (HTTP {status_code}): {exc}", True)

        message = str(exc).lower()
        if "401" in message or "unauthorized" in message or "invalid token" in message:
            return (
                "Authentication failed for Hugging Face Inference API. "
                "Check that HF_TOKEN in .env is valid.",
                False,
            )
        if "timeout" in message or "timed out" in message:
            return (
                f"LLM request timed out after {settings.llm_timeout}s: {exc}",
                True,
            )
        if "model" in message and ("not found" in message or "unavailable" in message):
            return (
                f"Model '{settings.model_id}' is unavailable or not found: {exc}",
                False,
            )

        return str(exc), True

    def generate_json(
        self,
        prompt: str,
        system_prompt: str = "You are a helpful assistant. Return valid JSON only.",
        temperature: float = 0.2,
        max_tokens: int = 3000,
    ) -> Any:
        """
        Send a prompt to Hugging Face and return parsed JSON.

        Retries failed requests and invalid JSON responses.
        """

        last_error = None

        for attempt in range(1, self.max_attempts + 1):
            try:
                messages = [
                    {
                        "role": "system",
                        "content": system_prompt,
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ]

                if self.base_url:
                    http_resp = httpx.post(
                        f"{self.base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": settings.model_id,
                            "messages": messages,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                        },
                        timeout=settings.llm_timeout,
                    )
                    http_resp.raise_for_status()
                    payload = http_resp.json()
                    content = payload["choices"][0]["message"]["content"]
                else:
                    response = self.client.chat_completion(
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    content = response.choices[0].message.content

                if not isinstance(content, str) or not content.strip():
                    raise LLMError("The model returned an empty response.")

                return self._extract_json(content)

            except Exception as exc:
                friendly_msg, retryable = self._classify_error(exc)
                last_error = friendly_msg

                if not retryable:
                    raise LLMError(friendly_msg) from exc

                if attempt == self.max_attempts:
                    break

                # Exponential backoff: 2, 4, 8 seconds, etc.
                time.sleep(2 ** attempt)

        raise LLMError(
            f"LLM generation failed after {self.max_attempts} attempts: "
            f"{last_error}"
        ) from None


