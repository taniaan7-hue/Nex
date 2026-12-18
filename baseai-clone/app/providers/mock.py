import json
import re
from typing import Any

from .base import LLMProvider, LLMResponse, ToolCall

EXPR_RE = re.compile(r"[\d\s()+\-*/.%]+")


class MockProvider(LLMProvider):
    name = "mock"

    async def chat(self, messages, model, temperature, max_tokens, tools=None) -> LLMResponse:
        last = messages[-1] if messages else {"role": "user", "content": ""}
        if last.get("role") in ("tool",) or self._is_tool_result(last):
            result = self._tool_result_text(last)
            return LLMResponse(content=f"[mock] tool result: {result}", usage={"total_tokens": 0})

        text = last.get("content") if isinstance(last.get("content"), str) else ""
        names = {self._tool_name(t) for t in (tools or [])}
        low = text.lower()
        if "get_time" in names and ("time" in low or "время" in low or "час" in low):
            return LLMResponse(content="", tool_calls=[ToolCall(id="mock_call_1", name="get_time", arguments={})])
        if "calculator" in names:
            m = EXPR_RE.search(text)
            if m and any(c.isdigit() for c in m.group()) and any(op in m.group() for op in "+-*/"):
                return LLMResponse(
                    content="",
                    tool_calls=[ToolCall(id="mock_call_1", name="calculator", arguments={"expression": m.group().strip()})],
                )
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        mem = ""
        if "<memory>" in system:
            mem = " | memory: " + system.split("<memory>", 1)[1].split("</memory>", 1)[0].strip().replace("\n", " ")[:300]
        return LLMResponse(content=f"[mock] {text}{mem}", usage={"total_tokens": 0})

    @staticmethod
    def _tool_name(t: dict[str, Any]) -> str:
        return t.get("function", t).get("name", "")

    @staticmethod
    def _is_tool_result(msg: dict[str, Any]) -> bool:
        c = msg.get("content")
        return isinstance(c, list) and any(b.get("type") == "tool_result" for b in c if isinstance(b, dict))

    @staticmethod
    def _tool_result_text(msg: dict[str, Any]) -> str:
        c = msg.get("content")
        if isinstance(c, str):
            return c
        return " ".join(b.get("content", "") for b in c if isinstance(b, dict))

    def tool_result_messages(self, response, results):
        return [
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                    for c, _ in results
                ],
            },
            *[{"role": "tool", "tool_call_id": c.id, "content": r} for c, r in results],
        ]
