# thread_manager.py
import threading
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Callable, Dict, Optional
from .event_manager import EventManager
from .logger import Logger

class ThreadManager:
    _instance = None
    _lock = threading.Lock()

    def __init__(self, max_workers: int = 10):
        if not hasattr(self, "initialized"):
            self.executor = ThreadPoolExecutor(max_workers=max_workers)
            self._threads: Dict[str, threading.Thread] = {}
            self._running: Dict[str, bool] = {}
            self._events = EventManager.get_instance()
            self._logger = Logger.get_instance()
            self.initialized = True

    @classmethod
    def get_instance(cls, max_workers: int = 10):
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(max_workers)
            return cls._instance

    def submit(self, fn: Callable, *args, **kwargs) -> Future:
        future = self.executor.submit(fn, *args, **kwargs)
        
        def _done(fut: Future):
            try:
                result = fut.result()
                self._events.emit("on_task_done", fn.__name__, result)
            except Exception as e:
                self._logger.error(f"Task {fn.__name__} failed: {e}")
                self._events.emit("on_task_error", fn.__name__, str(e))
        
        future.add_done_callback(_done)
        return future

    def start_thread(self, name: str, target: Callable, *args, daemon: bool = True, **kwargs):
        if name in self._threads and self._threads[name].is_alive():
            return self._threads[name]

        def wrapper():
            self._running[name] = True
            self._events.emit("on_thread_started", name)
            try:
                target(*args, **kwargs)
            except Exception as e:
                self._logger.error(f"Thread {name} error: {e}")
            finally:
                self._running[name] = False
                self._events.emit("on_thread_stopped", name)

        thread = threading.Thread(target=wrapper, name=name, daemon=daemon)
        self._threads[name] = thread
        thread.start()
        return thread

    def stop_thread(self, name: str):
        self._running[name] = False

    def is_running(self, name: str) -> bool:
        return self._running.get(name, False)

    def shutdown(self, wait: bool = True):
        self.executor.shutdown(wait=wait)
        for k in self._running:
            self._running[k] = False
