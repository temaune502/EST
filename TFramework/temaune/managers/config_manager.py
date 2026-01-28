# config_manager.py
from __future__ import annotations
import json
import threading
from pathlib import Path
from typing import Any, Dict, Optional
from .event_manager import EventManager

class ConfigManager:
    _instance = None
    _lock = threading.Lock()

    def __init__(self, config_path: Optional[str | Path] = None):
        if not hasattr(self, "initialized"):
            self.path = Path(config_path or "config.json")
            self._data: Dict[str, Any] = {}
            self._lock = threading.RLock()
            self._events = EventManager.get_instance()
            self.load()
            self.initialized = True

    @classmethod
    def get_instance(cls, config_path: Optional[str | Path] = None):
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(config_path)
            return cls._instance

    def load(self):
        with self._lock:
            if self.path.exists():
                try:
                    self._data = json.loads(self.path.read_text(encoding="utf-8"))
                except:
                    self._data = {}

    def save(self):
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            parts = key.split(".")
            val = self._data
            for p in parts:
                if isinstance(val, dict) and p in val:
                    val = val[p]
                else:
                    return default
            return val

    def set(self, key: str, value: Any, save: bool = True):
        with self._lock:
            parts = key.split(".")
            target = self._data
            for p in parts[:-1]:
                if p not in target or not isinstance(target[p], dict):
                    target[p] = {}
                target = target[p]
            
            old_val = target.get(parts[-1])
            target[parts[-1]] = value
            
            if save:
                self.save()
            
            self._events.emit("on_config_changed", "config", key, old_val, value)
