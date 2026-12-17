from dataclasses import dataclass
import time

import httpx

from app.core.config import settings
from app.core.logging import logger


class LLMError(RuntimeError):
    """Raised when an external LLM provider fails."""


@dataclass(slots=True)
class LLMResult:
    text: str
    generation_mode: str
    fallback_used: bool = False
    provider_error: str | None = None


class LLMService:
    """Configurable LLM service supporting Ollama, OpenAI-compatible, Gemini, and extractive mode."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        temperature: float | None = None,
        timeout: float | None = None,
    ) -> None:
        self.provider = (provider or settings.LLM_PROVIDER).strip().lower()
        self.model = (model or settings.LLM_MODEL).strip()
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.LLM_API_KEY
        self.temperature = (
            temperature if temperature is not None else settings.LLM_TEMPERATURE
        )
        self.timeout = timeout or settings.LLM_TIMEOUT_SECONDS

    def check_readiness(self) -> tuple[str, str]:
        """Return (status_label, detail) without making external paid calls."""
        if self.provider == "extractive":
            return "fallback", "extractive mode (no external LLM configured)"
        if self.provider == "ollama":
            if not self.model:
                return "unconfigured", "LLM_MODEL is not set for ollama"
            return "configured", f"ollama ({self.model})"
        if self.provider in {"openai", "openai_compatible"}:
            if not self.model:
                return "unconfigured", f"LLM_MODEL is not set for {self.provider}"
            if not self.api_key and "localhost" not in self.base_url and "127.0.0.1" not in self.base_url:
                return "unconfigured", "LLM_API_KEY is not configured"
            return "configured", f"{self.provider} ({self.model})"
        if self.provider == "gemini":
            if not self.model or not self.api_key:
                return "unconfigured", "LLM_MODEL or LLM_API_KEY is not configured for gemini"
            return "configured", f"gemini ({self.model})"
        return "unconfigured", f"Unsupported LLM provider: {self.provider}"

    def generate(self, system_prompt: str, user_prompt: str, *, history: list[dict] | None = None) -> LLMResult:
        """Generate text from configured LLM provider or signal extractive fallback."""
        if self.provider == "extractive":
            return LLMResult(text="", generation_mode="extractive", fallback_used=False)

        status_label, detail = self.check_readiness()
        if status_label != "configured":
            return LLMResult(
                text="",
                generation_mode="extractive",
                fallback_used=True,
                provider_error=detail,
            )

        try:
            if self.provider == "ollama":
                text = self._call_ollama(system_prompt, user_prompt, history=history)
                return LLMResult(text=text, generation_mode=f"ollama:{self.model}")
            if self.provider in {"openai", "openai_compatible"}:
                text = self._call_openai_compatible(system_prompt, user_prompt, history=history)
                return LLMResult(text=text, generation_mode=f"{self.provider}:{self.model}")
            if self.provider == "gemini":
                text, used_model = self._call_gemini(system_prompt, user_prompt, history=history)
                return LLMResult(text=text, generation_mode=f"gemini:{used_model}")
            raise LLMError(f"Unsupported provider: {self.provider}")
        except Exception as exc:
            logger.warning("LLM provider '%s' failed (%s); falling back to extractive evidence mode", self.provider, exc)
            return LLMResult(
                text="",
                generation_mode="extractive",
                fallback_used=True,
                provider_error=str(exc),
            )

    def _build_messages(self, system_prompt: str, user_prompt: str, history: list[dict] | None) -> list[dict]:
        messages = [{"role": "system", "content": system_prompt}]
        for item in (history or [])[-4:]:
            role = item.get("role")
            content = (item.get("content") or "").strip()
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content[:1200]})
        messages.append({"role": "user", "content": user_prompt})
        return messages

    def _call_ollama(self, system_prompt: str, user_prompt: str, *, history: list[dict] | None) -> str:
        messages = self._build_messages(system_prompt, user_prompt, history)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": self.temperature},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            content = (data.get("message") or {}).get("content", "").strip()
            if not content:
                raise LLMError("Ollama returned empty message content.")
            return content

    def _call_openai_compatible(
        self, system_prompt: str, user_prompt: str, *, history: list[dict] | None
    ) -> str:
        endpoint = self.base_url
        if not endpoint.endswith("/v1"):
            endpoint = f"{endpoint}/v1"
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        messages = self._build_messages(system_prompt, user_prompt, history)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(
                f"{endpoint}/chat/completions",
                headers=headers,
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": self.temperature,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices") or []
            content = ((choices[0].get("message") or {}).get("content") or "").strip() if choices else ""
            if not content:
                raise LLMError("OpenAI-compatible endpoint returned empty completion.")
            return content

    def _call_gemini(
        self, system_prompt: str, user_prompt: str, *, history: list[dict] | None
    ) -> tuple[str, str]:
        headers = {
            "x-goog-api-key": self.api_key or "",
            "Content-Type": "application/json",
        }

        contents: list[dict] = []
        for item in (history or [])[-4:]:
            role = "model" if item.get("role") == "assistant" else "user"
            text = (item.get("content") or "").strip()
            if text:
                contents.append({"role": role, "parts": [{"text": text[:1200]}]})
        contents.append({"role": "user", "parts": [{"text": user_prompt}]})

        candidate_models = [self.model]
        for fallback_model in ("gemini-flash-lite-latest", "gemini-3.1-flash-lite"):
            if fallback_model not in candidate_models:
                candidate_models.append(fallback_model)

        last_exc: Exception | None = None
        per_model_timeout = min(self.timeout, 15.0)
        with httpx.Client(timeout=per_model_timeout) as client:
            for candidate in candidate_models:
                model_name = candidate if candidate.startswith("models/") else f"models/{candidate}"
                url = f"https://generativelanguage.googleapis.com/v1beta/{model_name}:generateContent"
                try:
                    resp = client.post(
                        url,
                        headers=headers,
                        json={
                            "systemInstruction": {"parts": [{"text": system_prompt}]},
                            "contents": contents,
                            "generationConfig": {"temperature": self.temperature},
                        },
                    )
                    status_code = getattr(resp, "status_code", 200)
                    if status_code in {404, 429, 500, 502, 503, 504}:
                        last_exc = httpx.HTTPStatusError(
                            f"Server error '{status_code}' for {candidate}",
                            request=resp.request,
                            response=resp,
                        )
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    candidates = data.get("candidates") or []
                    parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
                    text = "\n".join(
                        p.get("text", "")
                        for p in parts
                        if p.get("text") and not p.get("thought")
                    ).strip()
                    if not text:
                        raise LLMError(f"Gemini ({candidate}) returned empty candidate text.")
                    return text, candidate.removeprefix("models/")
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    continue

        if last_exc is not None:
            raise last_exc
        raise LLMError("Gemini generation failed.")


llm_service = LLMService()
