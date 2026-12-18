import os
import re
import uuid
from typing import Any, Protocol

from ..config import Settings

NAME_RE = re.compile(r"[^a-zA-Z0-9_-]")


def safe_name(name: str) -> str:
    n = NAME_RE.sub("_", name)
    return n if len(n) >= 3 else f"col_{n}"


class MemoryStore(Protocol):
    backend: str

    def add(self, collection: str, texts: list[str], metadatas: list[dict[str, Any]]) -> list[str]: ...
    def query(self, collection: str, text: str, top_k: int) -> list[dict[str, Any]]: ...
    def delete_collection(self, collection: str) -> None: ...
    def ping(self) -> bool: ...


class ChromaStore:
    backend = "chroma"

    def __init__(self, path: str, embedder):
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        self.embedder = embedder
        self.client = chromadb.PersistentClient(path=path, settings=ChromaSettings(anonymized_telemetry=False))

    def _col(self, name: str):
        return self.client.get_or_create_collection(safe_name(name), metadata={"hnsw:space": "cosine"})

    def add(self, collection, texts, metadatas):
        ids = [uuid.uuid4().hex for _ in texts]
        metas = [m if m else {"_": ""} for m in metadatas]
        self._col(collection).add(ids=ids, documents=texts, embeddings=self.embedder.embed(texts), metadatas=metas)
        return ids

    def query(self, collection, text, top_k):
        col = self._col(collection)
        n = col.count()
        if n == 0:
            return []
        res = col.query(query_embeddings=self.embedder.embed([text]), n_results=min(top_k, n))
        return [
            {"id": i, "text": d, "score": round(1 - dist, 4), "metadata": {k: v for k, v in (m or {}).items() if k != "_"}}
            for i, d, dist, m in zip(res["ids"][0], res["documents"][0], res["distances"][0], res["metadatas"][0])
        ]

    def delete_collection(self, collection):
        try:
            self.client.delete_collection(safe_name(collection))
        except Exception:
            pass

    def ping(self) -> bool:
        self.client.heartbeat()
        return True


class QdrantStore:
    backend = "qdrant"

    def __init__(self, embedder, url: str | None = None, api_key: str | None = None, client=None):
        from qdrant_client import QdrantClient

        self.embedder = embedder
        self.client = client or QdrantClient(url=url, api_key=api_key or None)

    def _ensure(self, collection: str) -> str:
        from qdrant_client.models import Distance, VectorParams

        name = safe_name(collection)
        if not self.client.collection_exists(name):
            dim = self.embedder.dim or len(self.embedder.embed(["probe"])[0])
            self.client.create_collection(name, vectors_config=VectorParams(size=dim, distance=Distance.COSINE))
        return name

    def add(self, collection, texts, metadatas):
        from qdrant_client.models import PointStruct

        name = self._ensure(collection)
        ids = [str(uuid.uuid4()) for _ in texts]
        vecs = self.embedder.embed(texts)
        self.client.upsert(
            name,
            points=[PointStruct(id=i, vector=v, payload={"text": t, **m}) for i, v, t, m in zip(ids, vecs, texts, metadatas)],
        )
        return ids

    def query(self, collection, text, top_k):
        name = self._ensure(collection)
        res = self.client.query_points(name, query=self.embedder.embed([text])[0], limit=top_k, with_payload=True)
        out = []
        for p in res.points:
            payload = dict(p.payload or {})
            out.append({"id": str(p.id), "text": payload.pop("text", ""), "score": round(p.score, 4), "metadata": payload})
        return out

    def delete_collection(self, collection):
        name = safe_name(collection)
        if self.client.collection_exists(name):
            self.client.delete_collection(name)

    def ping(self) -> bool:
        self.client.get_collections()
        return True


def get_memory_store(settings: Settings, embedder=None) -> MemoryStore:
    from .embeddings import get_embedder

    embedder = embedder or get_embedder(settings)
    backend = settings.vector_backend.lower()
    if backend == "qdrant":
        if settings.qdrant_url == ":memory:":
            from qdrant_client import QdrantClient

            return QdrantStore(embedder, client=QdrantClient(":memory:"))
        return QdrantStore(embedder, url=settings.qdrant_url, api_key=settings.qdrant_api_key)
    if backend == "chroma":
        return ChromaStore(settings.chroma_path or os.path.join(settings.data_dir, "chroma"), embedder)
    raise ValueError(f"unknown VECTOR_BACKEND: {settings.vector_backend}")
