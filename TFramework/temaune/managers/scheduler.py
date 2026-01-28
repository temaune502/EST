# scheduler.py
import time
import threading
import heapq
from typing import Callable, Any, List, Optional

class Task:
    def __init__(self, run_at: float, func: Callable, args=(), kwargs=None, interval: Optional[float] = None, task_id: int = 0):
        self.run_at = run_at
        self.func = func
        self.args = args
        self.kwargs = kwargs or {}
        self.interval = interval
        self.task_id = task_id

    def __lt__(self, other):
        return self.run_at < other.run_at

class TaskScheduler:
    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        if not hasattr(self, "initialized"):
            self._tasks: List[Task] = []
            self._cv = threading.Condition()
            self._running = True
            self._counter = 0
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
            self.initialized = True

    @classmethod
    def get_instance(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def add_once(self, delay: float, func: Callable, *args, **kwargs) -> int:
        with self._cv:
            self._counter += 1
            task = Task(time.time() + delay, func, args, kwargs, None, self._counter)
            heapq.heappush(self._tasks, task)
            self._cv.notify()
            return task.task_id

    def add_interval(self, interval: float, func: Callable, *args, **kwargs) -> int:
        with self._cv:
            self._counter += 1
            task = Task(time.time() + interval, func, args, kwargs, interval, self._counter)
            heapq.heappush(self._tasks, task)
            self._cv.notify()
            return task.task_id

    def cancel(self, task_id: int):
        with self._cv:
            self._tasks = [t for t in self._tasks if t.task_id != task_id]
            heapq.heapify(self._tasks)

    def _run(self):
        while self._running:
            with self._cv:
                if not self._tasks:
                    self._cv.wait(1.0)
                    continue
                
                now = time.time()
                task = self._tasks[0]
                
                if task.run_at > now:
                    self._cv.wait(task.run_at - now)
                    continue
                
                heapq.heappop(self._tasks)
            
            try:
                task.func(*task.args, **task.kwargs)
            except Exception as e:
                print(f"Scheduler task error: {e}")
            
            if task.interval and self._running:
                task.run_at = time.time() + task.interval
                with self._cv:
                    heapq.heappush(self._tasks, task)
                    self._cv.notify()

    def shutdown(self):
        self._running = False
        with self._cv:
            self._cv.notify()
