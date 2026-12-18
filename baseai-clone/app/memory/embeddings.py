import hashlib
import math
import os
import re

import httpx

from ..config import Settings

TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class HashEmbedder:
    def __init__(self, dim: int = 256):
        self.dim = dim

    def _features(self, text: str) -> list[str]:
        tokens = TOKEN_RE.findall(text.lower())
        feats = list(tokens)
        for tok in tokens:
            padded = f"#{tok}#"
            feats += [padded[i : i + 3] for i in range(len(padded) - 2)]
        return feats

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            for feat in self._features(text):
                h = int.from_bytes(hashlib.blake2b(feat.encode(), digest_size=8).digest(), "little")
                vec[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class ProviderEmbedder:
    def __init__(self, base_url: str, key_env: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.key_env = key_env
        self.model = model
        self.dim: int | None = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        key = os.getenv(self.key_env)
        if not key:
            raise RuntimeError(f"{self.key_env} is not set for embeddings")
        r = httpx.post(
            f"{self.base_url}/embeddings",
            json={"model": self.model, "input": texts},
            headers={"Authorization": f"Bearer {key}"},
            timeout=60,
        )
        r.raise_for_status()
        data = sorted(r.json()["data"], key=lambda d: d["index"])
        vecs = [d["embedding"] for d in data]
        if vecs:
            self.dim = len(vecs[0])
        return vecs


def get_embedder(settings: Settings):
    p = settings.embedding_provider.lower()
    if p == "openai":
        return ProviderEmbedder("https://api.openai.com/v1", "OPENAI_API_KEY", settings.embedding_model or "text-embedding-3-small")
    if p == "xai":
        if not settings.embedding_model:
            raise RuntimeError("EMBEDDING_MODEL must be set for EMBEDDING_PROVIDER=xai")
        return ProviderEmbedder("https://api.x.ai/v1", "XAI_API_KEY", settings.embedding_model)
    return HashEmbedder(settings.embedding_dim)
