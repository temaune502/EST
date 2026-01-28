import sys
import threading
from datetime import datetime, timedelta
from pathlib import Path
from .event_manager import EventManager

class Logger:
    _instance = None
    _lock = threading.RLock()

    def __init__(self, log_dir: Path | str = "logs", retention_days: int = 7):
        if not hasattr(self, "initialized"):
            self.log_dir = Path(log_dir)
            self.log_dir.mkdir(parents=True, exist_ok=True)
            self.retention_days = retention_days
            self._events = EventManager.get_instance()
            self.initialized = True

    @classmethod
    def get_instance(cls, log_dir: Path | str = "logs", retention_days: int = 7):
        with cls._lock:
            if cls._instance is None:
                cls._instance = Logger(log_dir, retention_days)
            return cls._instance

    def _log(self, level: str, msg: str):
        now = datetime.now()
        line = f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] [{level}] {msg}"
        print(line)
        
        log_file = self.log_dir / f"{now.strftime('%Y-%m-%d')}.log"
        with self._lock:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        
        self._events.emit("on_log", {"level": level, "message": msg})

    def debug(self, msg: str): self._log("DEBUG", msg)
    def info(self, msg: str): self._log("INFO", msg)
    def warning(self, msg: str): self._log("WARNING", msg)
    def error(self, msg: str): self._log("ERROR", msg)
    def critical(self, msg: str): self._log("CRITICAL", msg)
