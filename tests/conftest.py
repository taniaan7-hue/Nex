import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def make_client(tmp_path, backend="chroma", monkeypatch=None):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("VECTOR_BACKEND", backend)
    if backend == "qdrant":
        monkeypatch.setenv("QDRANT_URL", ":memory:")
    from app.main import create_app

    return TestClient(create_app())


@pytest.fixture
def client(tmp_path, monkeypatch):
    with make_client(tmp_path, "chroma", monkeypatch) as c:
        yield c
