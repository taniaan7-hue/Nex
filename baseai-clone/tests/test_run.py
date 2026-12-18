def make_pipe(client, **kw):
    body = {"name": "mock-pipe", "provider": "mock", "model": "mock", **kw}
    r = client.post("/pipes", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_run_with_input(client):
    pipe = make_pipe(client, memory_enabled=False)
    r = client.post(f"/pipes/{pipe['id']}/run", json={"input": "привет"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["output"] == "[mock] привет"
    assert data["session_id"]
    assert data["memory_stored"] is False


def test_run_with_messages_and_session(client):
    pipe = make_pipe(client, memory_enabled=False)
    r = client.post(
        f"/pipes/{pipe['id']}/run",
        json={"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}, {"role": "user", "content": "c"}], "session_id": "s1"},
    )
    assert r.status_code == 200
    assert r.json()["output"] == "[mock] c"
    assert r.json()["session_id"] == "s1"


def test_memory_rag_between_runs(client):
    pipe = make_pipe(client)
    pid = pipe["id"]
    r = client.post(f"/pipes/{pid}/memory", json={"texts": ["Любимый цвет Некса — индиго.", "Столица Франции — Париж."]})
    assert r.status_code == 201, r.text
    assert r.json()["count"] == 2

    q = client.post(f"/pipes/{pid}/memory/query", json={"query": "любимый цвет Некса", "top_k": 1})
    assert q.status_code == 200
    assert "индиго" in q.json()["results"][0]["text"]

    run = client.post(f"/pipes/{pid}/run", json={"input": "Какой любимый цвет Некса?", "session_id": "s1"}).json()
    assert run["memory_used"], run
    assert "индиго" in run["memory_used"][0]["text"]
    assert "memory:" in run["output"]
    assert run["memory_stored"] is True

    q2 = client.post(f"/pipes/{pid}/memory/query", json={"query": "Какой любимый цвет Некса?", "top_k": 10}).json()
    assert any(h["metadata"].get("type") == "exchange" for h in q2["results"])


def test_memory_documents_with_metadata(client):
    pipe = make_pipe(client)
    r = client.post(f"/pipes/{pipe['id']}/memory", json={"documents": [{"text": "Metamorph-01", "metadata": {"src": "lore"}}]})
    assert r.status_code == 201
    hits = client.post(f"/pipes/{pipe['id']}/memory/query", json={"query": "Metamorph"}).json()["results"]
    assert hits[0]["metadata"]["src"] == "lore"
    assert client.post(f"/pipes/{pipe['id']}/memory", json={}).status_code == 422


def test_tool_calculator(client):
    pipe = make_pipe(client, memory_enabled=False, tools=[{"name": "calculator"}, {"name": "get_time"}])
    r = client.post(f"/pipes/{pipe['id']}/run", json={"input": "посчитай 2 + 3 * 4"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["tool_calls"][0]["name"] == "calculator"
    assert data["tool_calls"][0]["result"] == "14"
    assert "14" in data["output"]


def test_tool_get_time(client):
    pipe = make_pipe(client, memory_enabled=False, tools=[{"type": "function", "function": {"name": "get_time"}}])
    data = client.post(f"/pipes/{pipe['id']}/run", json={"input": "what time is it?"}).json()
    assert data["tool_calls"][0]["name"] == "get_time"
    assert "T" in data["tool_calls"][0]["result"]


def test_missing_key_returns_502(client, monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    pipe = client.post("/pipes", json={"name": "grok"}).json()
    r = client.post(f"/pipes/{pipe['id']}/run", json={"input": "hi"})
    assert r.status_code == 502
    assert "XAI_API_KEY" in r.json()["detail"]


def test_calculator_safety():
    from app.tools import calculator
    import pytest

    assert calculator("10 / 4") == "2.5"
    with pytest.raises(Exception):
        calculator("__import__('os').system('ls')")
