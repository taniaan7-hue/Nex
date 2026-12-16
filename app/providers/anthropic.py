import os
from typing import Any

import httpx

from ..config import get_settings
from .base import LLMProvider, LLMResponse, ProviderError, ToolCall

API_URL = "https://api.anthropic.com/v1/messages"


def normalize_tool(tool: dict[str, Any]) -> dict[str, Any]:
    fn = tool.get("function", tool)
    return {
        "name": fn["name"],
        "description": fn.get("description", ""),
        "input_schema": fn.get("parameters") or fn.get("input_schema") or {"type": "object", "properties": {}},
    }


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    async def chat(self, messages, model, temperature, max_tokens, tools=None) -> LLMResponse:
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise ProviderError("ANTHROPIC_API_KEY is not set")
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": min(temperature, 1.0),
            "messages": [m for m in messages if m["role"] != "system"],
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)
        if tools:
            payload["tools"] = [normalize_tool(t) for t in tools]
        try:
            async with httpx.AsyncClient(timeout=get_settings().request_timeout) as client:
                r = await client.post(
                    API_URL,
                    json=payload,
                    headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                )
        except httpx.HTTPError as e:
            raise ProviderError(f"anthropic request failed: {e}") from e
        if r.status_code >= 400:
            raise ProviderError(f"anthropic error {r.status_code}: {r.text[:500]}")
        data = r.json()
        text, calls = [], []
        for block in data.get("content", []):
            if block.get("type") == "text":
                text.append(block.get("text", ""))
            elif block.get("type") == "tool_use":
                calls.append(ToolCall(id=block["id"], name=block["name"], arguments=block.get("input") or {}))
        return LLMResponse(
            content="".join(text),
            tool_calls=calls,
            usage=data.get("usage") or {},
            raw_assistant_message=data.get("content", []),
        )

    def tool_result_messages(self, response, results):
        return [
            {"role": "assistant", "content": response.raw_assistant_message},
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_use_id": call.id, "content": result}
                    for call, result in results
                ],
            },
        ]
