"""Small dependency-free OpenAI Responses API client.

The project uses this client only for structured planning providers. Estimation,
diagnostics, and causal claim gates remain local and deterministic.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Callable


Transport = Callable[[str, dict[str, str], dict[str, Any], int], dict[str, Any]]


class OpenAIClientError(RuntimeError):
    pass


class OpenAIResponsesJSONClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: int = 60,
        transport: Transport | None = None,
    ) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("CAUSALPILOT_OPENAI_MODEL", "gpt-5.5")
        self.timeout_seconds = timeout_seconds
        self.transport = transport or _urllib_transport

    def create_json(
        self,
        system_prompt: str,
        user_payload: dict[str, Any],
        schema_name: str,
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        if not self.api_key:
            raise OpenAIClientError("OPENAI_API_KEY is not set.")
        body = {
            "model": self.model,
            "input": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": schema_name,
                    "strict": True,
                    "schema": schema,
                }
            },
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        response = self.transport("https://api.openai.com/v1/responses", headers, body, self.timeout_seconds)
        return _extract_json(response)


def _urllib_transport(url: str, headers: dict[str, str], body: dict[str, Any], timeout_seconds: int) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise OpenAIClientError(f"OpenAI API request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise OpenAIClientError(f"OpenAI API request failed: {exc.reason}") from exc


def _extract_json(response: dict[str, Any]) -> dict[str, Any]:
    if isinstance(response.get("output_text"), str):
        return json.loads(response["output_text"])
    for item in response.get("output", []):
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"} and isinstance(content.get("text"), str):
                return json.loads(content["text"])
    raise OpenAIClientError("Could not find structured JSON text in OpenAI response.")
