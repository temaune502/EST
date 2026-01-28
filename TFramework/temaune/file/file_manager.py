from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

class FileManager:
    _instance = None
    _lock = threading.Lock()

    @classmethod
    def get_instance(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def read_text(self, path: str | Path) -> str:
        path = Path(path)
        if not path.exists(): return ""
        return path.read_text(encoding="utf-8")

    def write_text(self, path: str | Path, text: str):
        _atomic_write(Path(path), text.encode("utf-8"))

    def read_json(self, path: str | Path) -> Dict[str, Any]:
        path = Path(path)
        if not path.exists(): return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return {}

    def write_json(self, path: str | Path, data: Dict[str, Any]):
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        _atomic_write(Path(path), payload.encode("utf-8"))

    def delete(self, path: str | Path):
        path = Path(path)
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink()

    def list_dir(self, path: str | Path) -> List[Path]:
        path = Path(path)
        if not path.is_dir(): return []
        return list(path.iterdir())
