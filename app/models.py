from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

Provider = Literal["xai", "openai", "anthropic", "mock"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PipeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    system_prompt: str = "You are a helpful assistant."
    provider: Provider | None = None
    model: str | None = None
    temperature: float = Field(0.7, ge=0, le=2)
    max_tokens: int = Field(1024, ge=1, le=128000)
    tools: list[dict[str, Any]] = Field(default_factory=list)
    memory_enabled: bool = True
    memory_collection: str | None = None


class PipeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    system_prompt: str | None = None
    provider: Provider | None = None
    model: str | None = None
    temperature: float | None = Field(None, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=1, le=128000)
    tools: list[dict[str, Any]] | None = None
    memory_enabled: bool | None = None
    memory_collection: str | None = None


class Pipe(BaseModel):
    id: str
    name: str
    system_prompt: str
    provider: Provider
    model: str
    temperature: float
    max_tokens: int
    tools: list[dict[str, Any]]
    memory_enabled: bool
    memory_collection: str
    created_at: str
    updated_at: str


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class RunRequest(BaseModel):
    messages: list[Message] | None = None
    input: str | None = None
    session_id: str | None = None
    temperature: float | None = Field(None, ge=0, le=2)
    max_tokens: int | None = Field(None, ge=1, le=128000)

    @model_validator(mode="after")
    def check_input(self):
        if not self.messages and not self.input:
            raise ValueError("either 'messages' or 'input' is required")
        return self


class ToolCallRecord(BaseModel):
    name: str
    arguments: dict[str, Any]
    result: str


class MemoryHit(BaseModel):
    id: str
    text: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class RunResponse(BaseModel):
    pipe_id: str
    session_id: str | None
    provider: str
    model: str
    output: str
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    memory_used: list[MemoryHit] = Field(default_factory=list)
    memory_stored: bool = False
    usage: dict[str, Any] = Field(default_factory=dict)


class MemoryDocument(BaseModel):
    text: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class MemoryAddRequest(BaseModel):
    documents: list[MemoryDocument] | None = None
    texts: list[str] | None = None

    @model_validator(mode="after")
    def check_docs(self):
        if not self.documents and not self.texts:
            raise ValueError("either 'documents' or 'texts' is required")
        return self

    def all_documents(self) -> list[MemoryDocument]:
        docs = list(self.documents or [])
        docs += [MemoryDocument(text=t) for t in (self.texts or []) if t.strip()]
        return docs


class MemoryQueryRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(4, ge=1, le=50)
