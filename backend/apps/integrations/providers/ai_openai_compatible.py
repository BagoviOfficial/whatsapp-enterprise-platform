"""OpenAI-compatible chat-completions adapter using Python's standard library."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .base import ProviderAdapter, ProviderError


class OpenAICompatibleAdapter(ProviderAdapter):
    provider_name = "openai_compatible"

    def validate(self, context):
        api_key = context.credentials.get("api_key")
        base_url = context.config.get("base_url", "https://api.openai.com/v1")
        model = context.config.get("model")
        parsed = urlparse(base_url if isinstance(base_url, str) else "")
        if not isinstance(api_key, str) or not api_key.strip():
            raise ProviderError("AI provider API key is not configured.")
        if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            raise ProviderError("AI provider base URL must be a valid HTTPS URL.")
        if not isinstance(model, str) or not model.strip():
            raise ProviderError("AI model name is not configured.")
        return api_key, base_url.rstrip("/"), model

    def create_response(self, context, *, messages, timeout=30):
        api_key, base_url, model = self.validate(context)
        if not isinstance(messages, list) or not messages or len(messages) > 100:
            raise ProviderError("Provide between 1 and 100 chat messages.")
        for item in messages:
            if not isinstance(item, dict) or item.get("role") not in {"system", "user", "assistant"} or not isinstance(item.get("content"), str):
                raise ProviderError("Chat messages must contain a supported role and text content.")
            if len(item["content"]) > 20000:
                raise ProviderError("A chat message exceeds the 20000-character limit.")
        payload = {"model": model, "messages": messages}
        request = Request(
            f"{base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read(1024 * 1024).decode("utf-8"))
        except HTTPError as exc:
            raise ProviderError(f"AI provider returned HTTP {exc.code}.") from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise ProviderError("AI provider request failed.") from None
        if not isinstance(data, dict):
            raise ProviderError("AI provider returned an unsupported response.")
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError("AI provider returned an unsupported response.") from None
        if not isinstance(content, str):
            raise ProviderError("AI provider returned an unsupported response.")
        return {"content": content, "model": str(data.get("model", model))}
