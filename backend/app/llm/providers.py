"""OpenAI, Azure OpenAI, Anthropic, and Ollama behind one JSON method.

If the chosen provider is missing a key, or its name is unknown, callers
receive a status whose client is None and the graph uses the rules engine.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.config import Settings, get_settings

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


class ModelClient(Protocol):
    name: str
    model: str

    def complete_json(self, system: str, user: str) -> dict: ...


@dataclass
class ProviderStatus:
    configured: str
    active: str
    model: str | None
    detail: str
    client: ModelClient | None


class _HTTPModel:
    def __init__(self, name: str, model: str, timeout: float) -> None:
        self.name = name
        self.model = model
        self.timeout = timeout

    def complete_json(self, system: str, user: str) -> dict:
        response = self._post(system, user)
        response.raise_for_status()
        return _parse_json(self._content(response.json()))

    def _post(self, system: str, user: str) -> httpx.Response:
        raise NotImplementedError

    def _content(self, payload: dict) -> str:
        raise NotImplementedError


class OpenAIClient(_HTTPModel):
    def __init__(self, api_key: str, model: str, base_url: str, timeout: float) -> None:
        super().__init__("openai", model, timeout)
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _post(self, system: str, user: str) -> httpx.Response:
        return httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=self.timeout,
        )

    def _content(self, payload: dict) -> str:
        return payload["choices"][0]["message"]["content"]


class AzureOpenAIClient(OpenAIClient):
    def __init__(self, api_key: str, endpoint: str, deployment: str, api_version: str, timeout: float) -> None:
        super().__init__(api_key, deployment, endpoint, timeout)
        self.name = "azure"
        self.api_version = api_version

    def _post(self, system: str, user: str) -> httpx.Response:
        url = (
            f"{self.base_url}/openai/deployments/{self.model}/chat/completions"
            f"?api-version={self.api_version}"
        )
        return httpx.post(
            url,
            headers={"api-key": self.api_key},
            json={
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=self.timeout,
        )


class AnthropicClient(_HTTPModel):
    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        super().__init__("anthropic", model, timeout)
        self.api_key = api_key

    def _post(self, system: str, user: str) -> httpx.Response:
        return httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": self.model,
                "max_tokens": 1400,
                "temperature": 0,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
            timeout=self.timeout,
        )

    def _content(self, payload: dict) -> str:
        return payload["content"][0]["text"]


class OllamaClient(_HTTPModel):
    def __init__(self, base_url: str, model: str, timeout: float) -> None:
        super().__init__("ollama", model, timeout)
        self.base_url = base_url.rstrip("/")

    def _post(self, system: str, user: str) -> httpx.Response:
        return httpx.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=self.timeout,
        )

    def _content(self, payload: dict) -> str:
        return payload["message"]["content"]


def resolve_provider(settings: Settings | None = None) -> ProviderStatus:
    settings = settings or get_settings()
    configured = (settings.llm_provider or "fallback").strip().lower()
    timeout = settings.llm_timeout_seconds

    if configured in {"", "fallback", "rules", "mock", "none"}:
        return ProviderStatus(
            configured="fallback",
            active="fallback",
            model=None,
            detail="Deterministic rules. No API key required, and nothing is sent to a model.",
            client=None,
        )

    if configured == "openai":
        if not settings.openai_api_key.strip():
            return _missing("openai", "OPENAI_API_KEY")
        client = OpenAIClient(
            settings.openai_api_key.strip(),
            settings.openai_model,
            settings.openai_base_url,
            timeout,
        )
        return _live(client, f"Live model via OpenAI ({client.model}).")

    if configured == "azure":
        missing = [
            name
            for name, value in (
                ("AZURE_OPENAI_API_KEY", settings.azure_openai_api_key),
                ("AZURE_OPENAI_ENDPOINT", settings.azure_openai_endpoint),
                ("AZURE_OPENAI_DEPLOYMENT", settings.azure_openai_deployment),
            )
            if not value.strip()
        ]
        if missing:
            return _missing("azure", ", ".join(missing))
        client = AzureOpenAIClient(
            settings.azure_openai_api_key.strip(),
            settings.azure_openai_endpoint.strip(),
            settings.azure_openai_deployment.strip(),
            settings.azure_openai_api_version,
            timeout,
        )
        return _live(client, f"Live model via Azure OpenAI deployment {client.model}.")

    if configured == "anthropic":
        if not settings.anthropic_api_key.strip():
            return _missing("anthropic", "ANTHROPIC_API_KEY")
        client = AnthropicClient(settings.anthropic_api_key.strip(), settings.anthropic_model, timeout)
        return _live(client, f"Live model via Anthropic ({client.model}).")

    if configured == "ollama":
        client = OllamaClient(settings.ollama_base_url, settings.ollama_model, timeout)
        return _live(
            client,
            f"Local Ollama model {client.model} at {settings.ollama_base_url}. "
            "If Ollama is down, that item falls back to rules.",
        )

    return ProviderStatus(
        configured=configured,
        active="fallback",
        model=None,
        detail=f"Unknown LLM_PROVIDER '{configured}'. Using deterministic rules.",
        client=None,
    )


def _live(client: ModelClient, detail: str) -> ProviderStatus:
    return ProviderStatus(
        configured=client.name,
        active=client.name,
        model=client.model,
        detail=detail + " If a call fails, that item is classified by rules and the audit log says so.",
        client=client,
    )


def _missing(configured: str, env_name: str) -> ProviderStatus:
    return ProviderStatus(
        configured=configured,
        active="fallback",
        model=None,
        detail=f"LLM_PROVIDER={configured} but {env_name} is empty. Using deterministic rules.",
        client=None,
    )


def _parse_json(content: str) -> dict:
    text = content.strip()
    text = _FENCE.sub("", text).strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if "```" in text:
            text = text.rsplit("```", 1)[0]
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Model returned JSON that was not an object.")
    return data
