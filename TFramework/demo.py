# demo.py
import sys
import time
from pathlib import Path

# Додаємо поточну директорію до sys.path для імпорту пакета temaune
sys.path.append(str(Path.cwd()))

from temaune.managers import (
    EventManager, Logger, ConfigManager, GlobalStore, 
    ThreadManager, TaskScheduler
)
from temaune.file import (
    FileManager, file_hash, compress_auto
)
from temaune.network import ping_host, UDPClient
from temaune.aml import AMLRuntime

def main():
    # Отримуємо інстанси менеджерів
    em = EventManager.get_instance()
    logger = Logger.get_instance()
    cfg = ConfigManager.get_instance()
    fm = FileManager.get_instance()
    tm = ThreadManager.get_instance()
    scheduler = TaskScheduler.get_instance()
    store = GlobalStore.get_instance()

    # --- ConfigManager ---
    cfg.set("app.workspace", str(Path.cwd()), save=False)
    logger.info(f"Workspace: {cfg.get('app.workspace')}")

    # --- GlobalStore ---
    store.set_constant("version", "1.0.0")
    store.set_data("user", "admin")
    logger.info(f"Store: version={store.get_constant('version')}, user={store.get_data('user')}")

    # --- Файли ---
    demo_dir = Path("demo_files")
    demo_dir.mkdir(exist_ok=True)
    
    note_path = demo_dir / "note.txt"
    fm.write_text(note_path, "Hello from TFramework.\nLine2.")
    logger.info(f"note.txt content: {fm.read_text(note_path)}")

    json_path = demo_dir / "config.json"
    fm.write_json(json_path, {"enabled": True, "count": 1})
    logger.info(f"config.json content: {fm.read_json(json_path)}")

    # --- Хеші та архіви ---
    h = file_hash(str(note_path), algorithm="sha256")
    logger.info(f"SHA256(note.txt) = {h}")

    archive_path = str(demo_dir / "demo.zip")
    compress_auto([str(note_path), str(json_path)], archive_path, format="zip")
    logger.info(f"Archive created: {archive_path}")

    # --- ThreadManager & Scheduler ---
    scheduler.add_once(0.5, lambda: logger.info("Scheduled task executed"))
    
    def simple_task():
        logger.info("Thread task running...")
        time.sleep(0.2)
        logger.info("Thread task done.")

    tm.start_thread("worker", simple_task)
    time.sleep(1.0)

    # --- Network ---
    logger.info(f"Ping google.com:80: {ping_host('google.com', 80, timeout=2)}")

    # --- UDPClient (якщо сервер запущений) ---
    client = UDPClient("127.0.0.1", 9999, "DEMO", "Tester")
    logger.info("UDPClient initialized. Use it to communicate between your apps.")

    # --- AML Scripting ---
    runtime = AMLRuntime()
    logger.info("AML Runtime initialized. Executing test script...")
    runtime.run_source('print("AML is alive in TFramework!")')

    logger.info("Demo complete.")

if __name__ == "__main__":
    main()
