import json
import subprocess
import os
import sys
import time

def get_base_dir():
    """Визначає базову директорію програми (враховує компіляцію в .exe)."""
    if getattr(sys, 'frozen', False):
        # Якщо програма скомпільована (наприклад, PyInstaller),
        # sys.executable вказує на шлях до .exe файлу.
        return os.path.dirname(sys.executable)
    # Якщо запущено як скрипт .py
    return os.path.dirname(os.path.abspath(__file__))

def resolve_path(base_dir, path):
    """
    Перетворює шлях у абсолютний.
    1. Якщо шлях абсолютний — повертає його.
    2. Якщо шлях починається з ./ або ../ — розв'язує відносно base_dir.
    3. Якщо файл існує відносно base_dir — повертає повний шлях.
    4. В іншому випадку повертає оригінальний шлях (для системних команд у PATH).
    """
    if not path:
        return path
    
    if os.path.isabs(path):
        return path
    
    # Спроба розв'язати відносно базової директорії
    local_path = os.path.abspath(os.path.join(base_dir, path))
    
    # Якщо шлях явно відносний або файл існує локально
    if path.startswith(("./", "..\\", ".\\")) or os.path.exists(local_path):
        return local_path
        
    # Повертаємо як є для системних утиліт (notepad, cmd тощо)
    return path

def load_config(config_path):
    """Завантажує конфігурацію з JSON файлу."""
    if not os.path.exists(config_path):
        print(f"Помилка: Файл {config_path} не знайдено.")
        return None
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Помилка при читанні JSON: {e}")
        return None

def execute_apps(config, base_dir):
    """Запускає програми згідно з черговістю."""
    if not config or 'apps' not in config:
        print("Конфігурація порожня або некоректна.")
        return

    # Групуємо програми за полем 'order'
    groups = {}
    for app in config['apps']:
        order = app.get('order', 1)
        if order not in groups:
            groups[order] = []
        groups[order].append(app)

    # Сортуємо ключі (черговість від 1 до 10)
    sorted_orders = sorted(groups.keys())

    processes = []

    for order in sorted_orders:
        #print(f"\n--- Запуск програм з черговістю: {order} ---")
        current_group = groups[order]
        
        for app in current_group:
            name = app.get('name', 'Unknown')
            path = app.get('path')
            args = app.get('args', [])
            cwd = app.get('cwd', '.')
            hidden = app.get('hidden', False)

            if not path:
                continue

            # Розв'язуємо відносні шляхи відносно базової директорії екзекутора
            full_path = resolve_path(base_dir, path)
            full_cwd = resolve_path(base_dir, cwd)

            # Налаштування для приховування консолі (тільки для Windows)
            # CREATE_NO_WINDOW приховує консольне вікно, але дозволяє GUI вікнам з'являтися.
            creation_flags = 0
            if sys.platform == "win32":
                if hidden:
                    creation_flags = subprocess.CREATE_NO_WINDOW
                else:
                    # Якщо hidden=false, ми можемо явно дозволити створення нового вікна
                    creation_flags = subprocess.CREATE_NEW_CONSOLE

            try:
                print(f"Запуск: {name}")
                if not hidden:
                    print(f"  Шлях: {full_path}")
                
                # Запускаємо процес
                process = subprocess.Popen(
                    [full_path] + args,
                    cwd=full_cwd,
                    creationflags=creation_flags,
                    # Якщо hidden=true, перенаправляємо вивід, щоб він не "смітив" у консоль екзекутора
                    stdout=subprocess.DEVNULL if hidden else None,
                    stderr=subprocess.DEVNULL if hidden else None,
                    shell=False
                )
                processes.append(process)
                
            except Exception as e:
                print(e)

        # Невелика затримка між групами для стабільності
        #time.sleep(0.5)

    #print("\nУсі програми ініційовані. Завершення роботи екзекутора.")

if __name__ == "__main__":
    BASE_DIR = get_base_dir()
    CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

    config_data = load_config(CONFIG_FILE)
    if config_data:
        execute_apps(config_data, BASE_DIR)
