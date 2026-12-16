import uuid
from typing import Any

from .config import Settings
from .memory.store import MemoryStore
from .models import MemoryHit, Pipe, RunRequest, RunResponse, ToolCallRecord, now_iso
from .providers import get_provider
from .tools import execute_tool, resolve_tools

MEMORY_HEADER = (
    "Relevant memory retrieved from previous interactions and documents. "
    "Use it if it helps answer the user.\n<memory>\n{items}\n</memory>"
)


def last_user_text(messages: list[dict[str, Any]]) -> str:
    for m in reversed(messages):
        if m["role"] == "user":
            return m["content"]
    return messages[-1]["content"] if messages else ""


async def run_pipe(pipe: Pipe, req: RunRequest, memory: MemoryStore, settings: Settings) -> RunResponse:
    provider = get_provider(pipe.provider)
    if req.messages:
        conversation = [m.model_dump() for m in req.messages]
    else:
        conversation = [{"role": "user", "content": req.input or ""}]
    query = last_user_text(conversation)
    session_id = req.session_id or uuid.uuid4().hex[:12]

    hits: list[MemoryHit] = []
    system = pipe.system_prompt
    if pipe.memory_enabled:
        hits = [
            MemoryHit(**h)
            for h in memory.query(pipe.memory_collection, query, settings.memory_top_k)
            if h["score"] >= settings.memory_min_score
        ]
        if hits:
            items = "\n".join(f"- {h.text}" for h in hits)
            system = f"{system}\n\n{MEMORY_HEADER.format(items=items)}"

    messages: list[dict[str, Any]] = [{"role": "system", "content": system}, *conversation]
    tool_defs, handlers = resolve_tools(pipe.tools)
    temperature = req.temperature if req.temperature is not None else pipe.temperature
    max_tokens = req.max_tokens if req.max_tokens is not None else pipe.max_tokens

    records: list[ToolCallRecord] = []
    usage: dict[str, Any] = {}
    output = ""
    for _ in range(settings.max_tool_iterations + 1):
        resp = await provider.chat(messages, pipe.model, temperature, max_tokens, tool_defs or None)
        usage = resp.usage or usage
        if not resp.tool_calls:
            output = resp.content
            break
        results = []
        for call in resp.tool_calls:
            result = execute_tool(handlers, call.name, call.arguments)
            records.append(ToolCallRecord(name=call.name, arguments=call.arguments, result=result))
            results.append((call, result))
        messages += provider.tool_result_messages(resp, results)
    else:
        output = resp.content or "tool iteration limit reached"

    stored = False
    if pipe.memory_enabled:
        memory.add(
            pipe.memory_collection,
            [f"User: {query}\nAssistant: {output}"],
            [{"type": "exchange", "session_id": session_id, "pipe_id": pipe.id, "created_at": now_iso()}],
        )
        stored = True

    return RunResponse(
        pipe_id=pipe.id,
        session_id=session_id,
        provider=pipe.provider,
        model=pipe.model,
        output=output,
        tool_calls=records,
        memory_used=hits,
        memory_stored=stored,
        usage=usage,
    )
