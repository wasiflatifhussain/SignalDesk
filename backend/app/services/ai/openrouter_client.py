from typing import Any

import httpx

from app.core.config import get_settings
from app.services.ai.types import (
    AICompletionRequest,
    AICompletionResponse,
    AIProviderError,
)


OPENROUTER_CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterClient:
    name = "openrouter"

    def complete(self, request: AICompletionRequest) -> AICompletionResponse:
        settings = get_settings()
        if not settings.openrouter_api_key:
            raise AIProviderError("OpenRouter API key is not configured.", code="missing_api_key")

        payload: dict[str, Any] = {
            "model": request.model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": settings.openrouter_site_url,
            "X-Title": settings.openrouter_app_title,
        }

        try:
            with httpx.Client(timeout=settings.openrouter_request_timeout_seconds) as client:
                response = client.post(OPENROUTER_CHAT_COMPLETIONS_URL, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:500] if exc.response is not None else str(exc)
            raise AIProviderError(
                f"OpenRouter request failed with status {exc.response.status_code}: {detail}",
                code="request_failed",
            ) from exc
        except httpx.HTTPError as exc:
            raise AIProviderError(f"OpenRouter request failed: {exc}", code="request_failed") from exc
        except ValueError as exc:
            raise AIProviderError("OpenRouter returned invalid JSON.", code="invalid_response") from exc

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise AIProviderError("OpenRouter response did not include choices.", code="invalid_response")

        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("OpenRouter response did not include content.", code="invalid_response")

        return AICompletionResponse(
            content=content,
            model=str(data.get("model") or request.model),
            provider=self.name,
            raw_metadata={
                "id": data.get("id"),
                "usage": data.get("usage"),
                "finish_reason": choices[0].get("finish_reason") if isinstance(choices[0], dict) else None,
            },
        )
