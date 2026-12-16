import json
import os
from typing import Any

import httpx

from ..config import get_settings
from .base import LLMProvider, LLMResponse, ProviderError, ToolCall


def normalize_tool(tool: dict[str, Any]) -> dict[str, Any]:
    if tool.get("type") == "function" and "function" in tool:
        return tool
    fn = {k: tool[k] for k in ("name", "description", "parameters") if k in tool}
    if "parameters" not in fn and "input_schema" in tool:
        fn["parameters"] = tool["input_schema"]
    return {"type": "function", "function": fn}


class OpenAICompatProvider(LLMProvider):
    def __init__(self, name: str, base_url: str, key_env: str):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.key_env = key_env

    async def chat(self, messages, model, temperature, max_tokens, tools=None) -> LLMResponse:
        key = os.getenv(self.key_env)
        if not key:
            raise ProviderError(f"{self.key_env} is not set")
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            payload["tools"] = [normalize_tool(t) for t in tools]
        try:
            async with httpx.AsyncClient(timeout=get_settings().request_timeout) as client:
                r = await client.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers={"Authorization": f"Bearer {key}"},
                )
        except httpx.HTTPError as e:
            raise ProviderError(f"{self.name} request failed: {e}") from e
        if r.status_code >= 400:
            raise ProviderError(f"{self.name} error {r.status_code}: {r.text[:500]}")
        data = r.json()
        msg = data["choices"][0]["message"]
        calls = []
        for tc in msg.get("tool_calls") or []:
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            calls.append(ToolCall(id=tc["id"], name=tc["function"]["name"], arguments=args))
        return LLMResponse(
            content=msg.get("content") or "",
            tool_calls=calls,
            usage=data.get("usage") or {},
            raw_assistant_message=msg,
        )

    def tool_result_messages(self, response, results):
        assistant = dict(response.raw_assistant_message or {})
        assistant["role"] = "assistant"
        if assistant.get("content") is None:
            assistant["content"] = ""
        out = [assistant]
        for call, result in results:
            out.append({"role": "tool", "tool_call_id": call.id, "content": result})
        return out
