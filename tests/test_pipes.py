def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["vector_backend"] == "chroma"
    assert r.json()["memory_ok"] is True


def test_pipe_crud(client):
    r = client.post("/pipes", json={"name": "nex", "system_prompt": "Ты Nex.", "tools": [{"name": "get_time"}]})
    assert r.status_code == 201, r.text
    pipe = r.json()
    assert pipe["provider"] == "xai"
    assert pipe["model"]
    assert pipe["temperature"] == 0.7
    assert pipe["memory_enabled"] is True
    assert pipe["memory_collection"] == f"pipe_{pipe['id']}"
    pid = pipe["id"]

    assert any(p["id"] == pid for p in client.get("/pipes").json())
    assert client.get(f"/pipes/{pid}").json()["system_prompt"] == "Ты Nex."

    r = client.patch(f"/pipes/{pid}", json={"temperature": 0.2, "provider": "mock", "model": "mock"})
    assert r.status_code == 200
    assert r.json()["temperature"] == 0.2
    assert r.json()["provider"] == "mock"
    assert r.json()["name"] == "nex"

    assert client.patch(f"/pipes/{pid}", json={"temperature": 5}).status_code == 422
    assert client.delete(f"/pipes/{pid}").status_code == 204
    assert client.get(f"/pipes/{pid}").status_code == 404
    assert client.delete(f"/pipes/{pid}").status_code == 404


def test_validation(client):
    assert client.post("/pipes", json={}).status_code == 422
    assert client.post("/pipes", json={"name": "x", "provider": "nope"}).status_code == 422
    pid = client.post("/pipes", json={"name": "m", "provider": "mock"}).json()["id"]
    assert client.post(f"/pipes/{pid}/run", json={}).status_code == 422
    assert client.post("/pipes/missing/run", json={"input": "hi"}).status_code == 404


def test_pipes_persist(client, tmp_path):
    pid = client.post("/pipes", json={"name": "persist"}).json()["id"]
    assert (tmp_path / "pipes.json").exists()
    assert client.get(f"/pipes/{pid}").json()["name"] == "persist"
