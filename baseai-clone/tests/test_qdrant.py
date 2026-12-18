from conftest import make_client


def test_qdrant_in_memory_backend(tmp_path, monkeypatch):
    with make_client(tmp_path, "qdrant", monkeypatch) as client:
        assert client.get("/health").json()["vector_backend"] == "qdrant"
        pipe = client.post("/pipes", json={"name": "q", "provider": "mock"}).json()
        pid = pipe["id"]
        r = client.post(f"/pipes/{pid}/memory", json={"texts": ["Золотые рога и серебряные волосы", "Рецепт борща"]})
        assert r.status_code == 201, r.text
        hits = client.post(f"/pipes/{pid}/memory/query", json={"query": "серебряные волосы", "top_k": 1}).json()["results"]
        assert "серебряные" in hits[0]["text"]
        run = client.post(f"/pipes/{pid}/run", json={"input": "золотые рога"}).json()
        assert "рога" in run["memory_used"][0]["text"]
        assert client.delete(f"/pipes/{pid}").status_code == 204
