# event_manager.py
from typing import Callable, Dict, List, Any, Optional
import threading

class EventManager:
    _instance: Optional["EventManager"] = None
    _lock = threading.Lock()

    def __init__(self, allow_dynamic: bool = True):
        if not hasattr(self, "initialized"):
            self._subscribers: Dict[str, List[Callable]] = {}
            self._lock = threading.RLock()
            self.initialized = True

    @classmethod
    def get_instance(cls, **kwargs) -> "EventManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def subscribe(self, event_name: str, callback: Callable):
        with self._lock:
            if event_name not in self._subscribers:
                self._subscribers[event_name] = []
            self._subscribers[event_name].append(callback)

    def unsubscribe(self, event_name: str, callback: Callable):
        with self._lock:
            if event_name in self._subscribers:
                try:
                    self._subscribers[event_name].remove(callback)
                except ValueError:
                    pass

    def emit(self, event_name: str, *args, **kwargs):
        with self._lock:
            subscribers = self._subscribers.get(event_name, []).copy()
        
        for callback in subscribers:
            try:
                callback(*args, **kwargs)
            except Exception as e:
                print(f"Error in event handler for {event_name}: {e}")
