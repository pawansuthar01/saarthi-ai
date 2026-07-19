import json
import logging
import time
import base64
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings, get_settings


logger = logging.getLogger(__name__)


@dataclass
class ProviderResult:
    provider: str
    model: str
    data: dict[str, Any]
    latency_ms: int


@dataclass
class ProviderHealth:
    consecutive_failures: int = 0
    unavailable_until: float = 0
    attempts: int = 0
    successes: int = 0
    total_latency_ms: int = 0


class AIProviderManager:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._health: dict[str, ProviderHealth] = {}

    async def generate_json(self, prompt: str, purpose: str, timeout_seconds: int = 25) -> ProviderResult:
        errors: list[str] = []
        for provider in self.settings.provider_order:
            if self._is_in_cooldown(provider):
                errors.append(f"{provider}: cooling down")
                continue
            started = time.perf_counter()
            try:
                if provider == "bedrock_mantle" and self.settings.bedrock_mantle_api_key:
                    data, model = await self._bedrock_mantle_json(prompt, purpose, timeout_seconds)
                    self._mark_success(provider, int((time.perf_counter() - started) * 1000))
                    return ProviderResult(
                        provider="bedrock_mantle",
                        model=model,
                        data=data,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                    )
                if provider == "gemini" and self.settings.gemini_api_key:
                    data, model = await self._gemini_json(prompt, timeout_seconds)
                    self._mark_success(provider, int((time.perf_counter() - started) * 1000))
                    return ProviderResult(
                        provider="gemini",
                        model=model,
                        data=data,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                    )
                if provider == "openrouter" and self.settings.openrouter_api_key and self.settings.openrouter_model:
                    data = await self._openai_compatible_json(
                        url="https://openrouter.ai/api/v1/chat/completions",
                        api_key=self.settings.openrouter_api_key,
                        model=self.settings.openrouter_model,
                        prompt=prompt,
                        purpose=purpose,
                        timeout_seconds=timeout_seconds,
                    )
                    self._mark_success(provider, int((time.perf_counter() - started) * 1000))
                    return ProviderResult(
                        provider="openrouter",
                        model=self.settings.openrouter_model,
                        data=data,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                    )
                if provider == "groq" and self.settings.groq_api_key and self.settings.groq_model:
                    data = await self._openai_compatible_json(
                        url="https://api.groq.com/openai/v1/chat/completions",
                        api_key=self.settings.groq_api_key,
                        model=self.settings.groq_model,
                        prompt=prompt,
                        purpose=purpose,
                        timeout_seconds=timeout_seconds,
                    )
                    self._mark_success(provider, int((time.perf_counter() - started) * 1000))
                    return ProviderResult(
                        provider="groq",
                        model=self.settings.groq_model,
                        data=data,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                    )
                if provider == "huggingface" and self.settings.huggingface_api_key and self.settings.huggingface_model:
                    data = await self._openai_compatible_json(
                        url="https://router.huggingface.co/v1/chat/completions",
                        api_key=self.settings.huggingface_api_key,
                        model=self.settings.huggingface_model,
                        prompt=prompt,
                        purpose=purpose,
                        timeout_seconds=timeout_seconds,
                    )
                    self._mark_success(provider, int((time.perf_counter() - started) * 1000))
                    return ProviderResult(
                        provider="huggingface",
                        model=self.settings.huggingface_model,
                        data=data,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                    )
            except Exception as exc:
                self._mark_failure(provider, exc)
                logger.warning("AI provider failed; trying fallback", extra={"provider": provider, "error_type": type(exc).__name__})
                errors.append(f"{provider}: {self._safe_error(exc)}")
                continue

        raise RuntimeError("; ".join(errors) if errors else "No configured AI provider is available")

    async def describe_image(self, data: bytes, mime_type: str) -> str:
        """Use configured OpenAI-compatible vision first, then Gemini."""
        if self.settings.bedrock_mantle_api_key:
            payload = {"model": self.settings.bedrock_mantle_vision_model, "messages": [{"role": "user", "content": [
                {"type": "text", "text": "Describe this image accurately for a chat assistant. Capture visible text, UI, errors, charts, tables, diagrams, and important relationships. Do not invent details."},
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{base64.b64encode(data).decode('ascii')}"}},
            ]}]}
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(f"{self.settings.bedrock_mantle_api_base_url.rstrip('/')}/chat/completions", headers={"Authorization": f"Bearer {self.settings.bedrock_mantle_api_key}"}, json=payload)
                if response.is_success:
                    return str(response.json()["choices"][0]["message"]["content"])[:30_000]
        if not self.settings.gemini_api_key:
            raise RuntimeError("No vision-capable provider is configured")
        payload = {
            "contents": [{"parts": [
                {"text": "Describe this image accurately for a chat assistant. Capture visible text, UI, errors, charts, tables, diagrams, and important visual relationships. Do not invent details."},
                {"inline_data": {"mime_type": mime_type, "data": base64.b64encode(data).decode("ascii")}},
            ]}],
        }
        async with httpx.AsyncClient(timeout=30) as client:
            for model in self.settings.gemini_models:
                response = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": self.settings.gemini_api_key}, json=payload,
                )
                if response.is_success:
                    return response.json()["candidates"][0]["content"]["parts"][0]["text"][:30_000]
        raise RuntimeError("The vision model could not analyze this image")

    def _is_in_cooldown(self, provider: str) -> bool:
        return self._health.get(provider, ProviderHealth()).unavailable_until > time.monotonic()

    def _mark_success(self, provider: str, latency_ms: int) -> None:
        health = self._health.setdefault(provider, ProviderHealth())
        health.consecutive_failures = 0
        health.unavailable_until = 0
        health.attempts += 1
        health.successes += 1
        health.total_latency_ms += latency_ms

    def _mark_failure(self, provider: str, exc: Exception) -> None:
        health = self._health.setdefault(provider, ProviderHealth())
        health.consecutive_failures += 1
        health.attempts += 1
        status_code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        if status_code == 429:
            cooldown_seconds = 60
        elif status_code in {401, 403, 404}:
            cooldown_seconds = 300
        else:
            cooldown_seconds = min(60, 2 ** min(health.consecutive_failures, 5))
        health.unavailable_until = time.monotonic() + cooldown_seconds

    async def _bedrock_mantle_json(self, prompt: str, purpose: str, timeout_seconds: int) -> tuple[dict[str, Any], str]:
        """Try Mantle's approved reasoning models before moving to another provider."""
        errors: list[Exception] = []
        for model in self.settings.bedrock_mantle_models:
            try:
                data = await self._openai_compatible_json(
                    url=f"{self.settings.bedrock_mantle_api_base_url.rstrip('/')}/chat/completions",
                    api_key=self.settings.bedrock_mantle_api_key or "",
                    model=model,
                    prompt=prompt,
                    purpose=purpose,
                    timeout_seconds=timeout_seconds,
                )
                return data, model
            except Exception as exc:
                errors.append(exc)
                logger.warning(
                    "Bedrock Mantle model failed; trying next model",
                    extra={"provider": "bedrock_mantle", "model": model, "error_type": type(exc).__name__},
                )
        if errors:
            raise errors[-1]
        raise RuntimeError("No Bedrock Mantle models configured")

    def health_snapshot(self) -> dict[str, dict[str, int | float | bool]]:
        """Safe observability data; does not include keys, prompts, or provider errors."""
        now = time.monotonic()
        return {
            provider: {
                "attempts": health.attempts,
                "successes": health.successes,
                "average_latency_ms": round(health.total_latency_ms / health.successes) if health.successes else 0,
                "cooling_down": health.unavailable_until > now,
            }
            for provider, health in self._health.items()
        }

    async def _gemini_json(self, prompt: str, timeout_seconds: int) -> tuple[dict[str, Any], str]:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        errors: list[Exception] = []
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            for model in self.settings.gemini_models:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                    response = await client.post(
                        url,
                        headers={"x-goog-api-key": self.settings.gemini_api_key},
                        json=payload,
                    )
                    response.raise_for_status()
                    text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return self._parse_json(text), model
                except Exception as exc:
                    errors.append(exc)
                    logger.warning(
                        "Gemini model failed; trying next model",
                        extra={"provider": "gemini", "model": model, "error_type": type(exc).__name__},
                    )
        if errors:
            raise errors[-1]
        raise RuntimeError("No Gemini models configured")

    async def _openai_compatible_json(
        self,
        url: str,
        api_key: str,
        model: str,
        prompt: str,
        purpose: str,
        timeout_seconds: int,
    ) -> dict[str, Any]:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": f"Return only valid JSON for Saarthi AI {purpose}."},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.post(url, headers={"Authorization": f"Bearer {api_key}"}, json=payload)
            response.raise_for_status()
        return self._parse_json(response.json()["choices"][0]["message"]["content"])

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        text = content.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text
            text = text.rsplit("```", 1)[0].strip()
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError("Provider returned a non-object JSON response")
        return parsed

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        if isinstance(exc, httpx.HTTPStatusError):
            return f"HTTP {exc.response.status_code} from provider"
        return type(exc).__name__


ai_provider_manager = AIProviderManager()
