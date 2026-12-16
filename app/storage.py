import json
import os
import threading
import uuid

from .models import Pipe, now_iso


class PipeStore:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        if not os.path.exists(path):
            self._write({})

    def _read(self) -> dict[str, dict]:
        try:
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _write(self, data: dict) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def list(self) -> list[Pipe]:
        return [Pipe(**p) for p in self._read().values()]

    def get(self, pipe_id: str) -> Pipe | None:
        raw = self._read().get(pipe_id)
        return Pipe(**raw) if raw else None

    def create(self, fields: dict) -> Pipe:
        with self._lock:
            data = self._read()
            pipe_id = uuid.uuid4().hex[:12]
            ts = now_iso()
            fields = dict(fields)
            fields.setdefault("memory_collection", None)
            if not fields.get("memory_collection"):
                fields["memory_collection"] = f"pipe_{pipe_id}"
            pipe = Pipe(id=pipe_id, created_at=ts, updated_at=ts, **fields)
            data[pipe_id] = pipe.model_dump()
            self._write(data)
            return pipe

    def update(self, pipe_id: str, fields: dict) -> Pipe | None:
        with self._lock:
            data = self._read()
            if pipe_id not in data:
                return None
            current = data[pipe_id]
            current.update({k: v for k, v in fields.items() if v is not None})
            current["updated_at"] = now_iso()
            data[pipe_id] = current
            self._write(data)
            return Pipe(**current)

    def delete(self, pipe_id: str) -> bool:
        with self._lock:
            data = self._read()
            if pipe_id not in data:
                return False
            del data[pipe_id]
            self._write(data)
            return True
