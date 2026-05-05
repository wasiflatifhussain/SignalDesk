from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.ai.types import (
    AICompletionRequest,
    AICompletionResponse,
    AIProviderError,
)


OPENROUTER_CHAT_COMPLETIONS_URL = "https://openrouter.ai/api/v1/chat/completions"
logger = get_logger(__name__)


class OpenRouterClient:
    name = "openrouter"

    def complete(self, request: AICompletionRequest) -> AICompletionResponse:
        settings = get_settings()
        if not settings.openrouter_api_key:
            logger.warning("OpenRouter request skipped because API key is missing")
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
            logger.info(
                "OpenRouter request model=%s max_tokens=%s temperature=%s",
                request.model,
                request.max_tokens,
                request.temperature,
            )
            with httpx.Client(timeout=settings.openrouter_request_timeout_seconds) as client:
                response = client.post(OPENROUTER_CHAT_COMPLETIONS_URL, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:500] if exc.response is not None else str(exc)
            logger.warning(
                "OpenRouter HTTP status error model=%s status=%s detail=%s",
                request.model,
                exc.response.status_code if exc.response is not None else "unknown",
                detail,
            )
            raise AIProviderError(
                f"OpenRouter request failed with status {exc.response.status_code}: {detail}",
                code="request_failed",
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning("OpenRouter HTTP request failed model=%s error=%s", request.model, exc)
            raise AIProviderError(f"OpenRouter request failed: {exc}", code="request_failed") from exc
        except ValueError as exc:
            logger.warning("OpenRouter returned invalid JSON envelope model=%s", request.model)
            raise AIProviderError("OpenRouter returned invalid JSON.", code="invalid_response") from exc

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            logger.warning("OpenRouter response missing choices model=%s", request.model)
            raise AIProviderError("OpenRouter response did not include choices.", code="invalid_response")

        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            logger.warning("OpenRouter response missing content model=%s", request.model)
            raise AIProviderError("OpenRouter response did not include content.", code="invalid_response")

        logger.info(
            "OpenRouter response received requested_model=%s response_model=%s finish_reason=%s",
            request.model,
            data.get("model") or request.model,
            choices[0].get("finish_reason") if isinstance(choices[0], dict) else None,
        )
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
