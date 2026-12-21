from __future__ import annotations

import json
import os
import time
from urllib.parse import urlparse
from dataclasses import dataclass, field
from typing import Any

import httpx

from .config import DataClass, ModelEndpoint


@dataclass
class ModelResponse:
    content: str
    usage: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)


class ModelClient:
    def __init__(self, timeout: float = 60, max_response_bytes: int = 4 * 1024 * 1024, transport: httpx.BaseTransport | None = None):
        self.timeout = timeout
        self.max_response_bytes = max_response_bytes
        self.transport = transport

    def chat(
        self,
        endpoint: ModelEndpoint,
        messages: list[dict[str, Any]],
        *,
        min_trust: int = 0,
        data_class: DataClass | str = DataClass.PUBLIC,
        max_tokens: int = 1024,
        temperature: float = 0,
    ) -> ModelResponse:
        data_level = data_class if isinstance(data_class, DataClass) else DataClass[data_class.upper()]
        if endpoint.trust_level < min_trust or endpoint.max_data_class < data_level:
            raise ValueError("model endpoint does not satisfy trust or data-class requirements")
        headers = {"Content-Type": "application/json"}
        parsed = urlparse(endpoint.base_url)
        if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("remote model endpoints require HTTPS")
        if endpoint.api_key_env:
            api_key = os.environ.get(endpoint.api_key_env)
            if not api_key:
                raise ValueError(f"missing API key environment variable: {endpoint.api_key_env}")
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {
            "model": endpoint.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        url = endpoint.base_url.rstrip("/") + "/chat/completions"
        started = time.monotonic()
        with httpx.Client(timeout=self.timeout, follow_redirects=False, transport=self.transport) as client:
            with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.status_code >= 300:
                    raise RuntimeError(f"model endpoint returned HTTP {response.status_code}")
                chunks = []
                total = 0
                for chunk in response.iter_bytes():
                    total += len(chunk)
                    if total > self.max_response_bytes:
                        raise ValueError("model response exceeds size limit")
                    if time.monotonic() - started > self.timeout:
                        raise TimeoutError("model request exceeded total timeout")
                    chunks.append(chunk)
        data = json.loads(b"".join(chunks))
        content = data["choices"][0]["message"]["content"]
        return ModelResponse(content=content, usage=data.get("usage", {}), raw=data)

    def complete(self, endpoint: ModelEndpoint, messages: list[dict[str, Any]], **kwargs) -> ModelResponse:
        return self.chat(endpoint, messages, **kwargs)
