# global_store.py
import threading
from typing import Any, Dict, Optional
from .event_manager import EventManager

class GlobalStore:
    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        if not hasattr(self, "initialized"):
            self._constants: Dict[str, Any] = {}
            self._data: Dict[str, Any] = {}
            self._lock = threading.RLock()
            self._events = EventManager.get_instance()
            self.initialized = True

    @classmethod
    def get_instance(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def set_constant(self, key: str, value: Any):
        with self._lock:
            if key in self._constants:
                raise KeyError(f"Constant '{key}' already set")
            self._constants[key] = value
            self._events.emit("on_global_constant_set", key, value)

    def get_constant(self, key: str, default: Any = None) -> Any:
        return self._constants.get(key, default)

    def set_data(self, key: str, value: Any):
        with self._lock:
            self._data[key] = value
            self._events.emit("on_global_data_set", key, value)

    def get_data(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)
