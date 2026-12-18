import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request

from .config import get_settings
from .memory.store import get_memory_store
from .models import (
    MemoryAddRequest,
    MemoryQueryRequest,
    Pipe,
    PipeCreate,
    PipeUpdate,
    RunRequest,
    RunResponse,
    now_iso,
)
from .providers import DEFAULT_MODELS, ProviderError
from .runner import run_pipe
from .storage import PipeStore
from .tools import BUILTIN_TOOLS


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings = get_settings()
        app.state.settings = settings
        app.state.store = PipeStore(os.path.join(settings.data_dir, "pipes.json"))
        app.state.memory = get_memory_store(settings)
        yield

    app = FastAPI(title="Nex BaseAI", version="0.1.0", lifespan=lifespan)

    def get_pipe_or_404(request: Request, pipe_id: str) -> Pipe:
        pipe = request.app.state.store.get(pipe_id)
        if pipe is None:
            raise HTTPException(404, "pipe not found")
        return pipe

    @app.get("/health")
    def health(request: Request):
        try:
            mem_ok = request.app.state.memory.ping()
        except Exception:
            mem_ok = False
        return {
            "status": "ok" if mem_ok else "degraded",
            "vector_backend": request.app.state.memory.backend,
            "memory_ok": mem_ok,
            "default_provider": request.app.state.settings.default_provider,
        }

    @app.get("/tools")
    def list_tools():
        return [t["definition"] for t in BUILTIN_TOOLS.values()]

    @app.post("/pipes", response_model=Pipe, status_code=201)
    def create_pipe(body: PipeCreate, request: Request):
        fields = body.model_dump()
        settings = request.app.state.settings
        fields["provider"] = fields["provider"] or settings.default_provider
        if not fields["model"]:
            fields["model"] = settings.default_model if fields["provider"] == "xai" else DEFAULT_MODELS[fields["provider"]]
        return request.app.state.store.create(fields)

    @app.get("/pipes", response_model=list[Pipe])
    def list_pipes(request: Request):
        return request.app.state.store.list()

    @app.get("/pipes/{pipe_id}", response_model=Pipe)
    def get_pipe(pipe_id: str, request: Request):
        return get_pipe_or_404(request, pipe_id)

    @app.patch("/pipes/{pipe_id}", response_model=Pipe)
    def update_pipe(pipe_id: str, body: PipeUpdate, request: Request):
        pipe = request.app.state.store.update(pipe_id, body.model_dump(exclude_unset=True))
        if pipe is None:
            raise HTTPException(404, "pipe not found")
        return pipe

    @app.delete("/pipes/{pipe_id}", status_code=204)
    def delete_pipe(pipe_id: str, request: Request):
        pipe = get_pipe_or_404(request, pipe_id)
        request.app.state.store.delete(pipe_id)
        others = [p for p in request.app.state.store.list() if p.memory_collection == pipe.memory_collection]
        if not others:
            request.app.state.memory.delete_collection(pipe.memory_collection)

    @app.post("/pipes/{pipe_id}/run", response_model=RunResponse)
    async def run(pipe_id: str, body: RunRequest, request: Request):
        pipe = get_pipe_or_404(request, pipe_id)
        try:
            return await run_pipe(pipe, body, request.app.state.memory, request.app.state.settings)
        except ProviderError as e:
            raise HTTPException(502, str(e))

    @app.post("/pipes/{pipe_id}/memory", status_code=201)
    def add_memory(pipe_id: str, body: MemoryAddRequest, request: Request):
        pipe = get_pipe_or_404(request, pipe_id)
        docs = body.all_documents()
        ids = request.app.state.memory.add(
            pipe.memory_collection,
            [d.text for d in docs],
            [{**d.metadata, "type": d.metadata.get("type", "document"), "created_at": now_iso()} for d in docs],
        )
        return {"pipe_id": pipe_id, "collection": pipe.memory_collection, "ids": ids, "count": len(ids)}

    @app.post("/pipes/{pipe_id}/memory/query")
    def query_memory(pipe_id: str, body: MemoryQueryRequest, request: Request):
        pipe = get_pipe_or_404(request, pipe_id)
        hits = request.app.state.memory.query(pipe.memory_collection, body.query, body.top_k)
        return {"pipe_id": pipe_id, "collection": pipe.memory_collection, "results": hits}

    return app


app = create_app()
