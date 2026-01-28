import os
import json
import re
import win32com.client
import pythoncom
import sys
from PySide6.QtWidgets import QApplication, QFileIconProvider
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtCore import QFileInfo

# Створюємо QApplication для роботи з іконками
app = QApplication(sys.argv)

def get_shortcut_info(path):
    """Отримує детальну інформацію з ярлика .lnk"""
    try:
        pythoncom.CoInitialize()
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(path)
        
        return {
            "target": shortcut.TargetPath,
            "arguments": shortcut.Arguments,
            "workdir": shortcut.WorkingDirectory
        }
    except Exception as e:
        print(f"Помилка читання ярлика {path}: {e}")
        return None

def create_safe_filename(name):
    """Створює безпечне ім'я файлу з назви програми"""
    # Видаляємо небезпечні символи
    safe_name = re.sub(r'[<>:"/\\|?*]', '', name).strip()
    return safe_name

def extract_icon(target_path, name, icons_dir):
    """Вилучає іконку з файлу та зберігає її"""
    try:
        if not target_path or not os.path.exists(target_path):
            return "🚀"
            
        icon_provider = QFileIconProvider()
        icon = icon_provider.icon(QFileInfo(target_path))
        
        if icon.isNull():
            return "🚀"
            
        # Створюємо безпечне ім'я для іконки
        safe_name = create_safe_filename(name).lower().replace(" ", "_")
        icon_path = os.path.join(icons_dir, f"{safe_name}.png")
        
        # Захист від дублікатів
        counter = 1
        base_path = icon_path[:-4]
        while os.path.exists(icon_path):
            icon_path = f"{base_path}_{counter}.png"
            counter += 1
            
        # Зберігаємо іконку в найкращій якості (256x256)
        pixmap = icon.pixmap(256, 256)
        if not pixmap.isNull():
            pixmap.save(icon_path, "PNG")
            # Повертаємо шлях відносно кореня проекту для лаунчера
            return os.path.relpath(icon_path, os.getcwd())
            
        return "🚀"
    except Exception as e:
        print(f"Помилка вилучення іконки для {name}: {e}")
        return "🚀"

def save_program_config(name, info, output_dir, icons_dir):
    """Зберігає конфігурацію програми у форматі JSON"""
    path = info["target"]
    args = info["arguments"]
    workdir = info["workdir"]
    
    if not path or (not os.path.exists(path) and not path.startswith("{")):
        # Пропускаємо, якщо шлях не існує (крім специфічних Installer ID)
        if not path: return False
    
    # Вилучаємо іконку
    icon_val = extract_icon(path, name, icons_dir)
        
    data = {
        "name": name,
        "path": path,
        "icon": icon_val,
        "color": "#3498db",
        "args": args,
        "workdir": workdir if workdir else (os.path.dirname(path) if os.path.exists(path) else ""),
        "is_script": False,
        "background_worker": False,
        "hidden": False
    }

    safe_name = create_safe_filename(name)
    filename = safe_name.lower().replace(" ", "_") + ".json"
    if not filename.strip() or filename == ".json":
        filename = "program.json"
        
    config_path = os.path.join(output_dir, filename)

    # Захист від дублікатів імен файлів
    counter = 1
    base_name = filename[:-5] # без .json
    while os.path.exists(config_path):
        config_path = os.path.join(output_dir, f"{base_name}_{counter}.json")
        counter += 1

    try:
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"Помилка запису {config_path}: {e}")
        return False

def scan_start_menu():
    """Сканує меню Пуск та імпортує програми"""
    # Шляхи до меню Пуск
    user_start_menu = os.path.join(os.environ['APPDATA'], r'Microsoft\Windows\Start Menu\Programs')
    common_start_menu = os.path.join(os.environ['PROGRAMDATA'], r'Microsoft\Windows\Start Menu\Programs')
    
    output_dir = os.path.abspath(os.path.join(os.getcwd(), "config", "programs"))
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    icons_dir = os.path.abspath(os.path.join(os.getcwd(), "icons"))
    if not os.path.exists(icons_dir):
        os.makedirs(icons_dir)

    added_count = 0
    
    print(f"Сканування меню Пуск...")
    
    for start_path in [user_start_menu, common_start_menu]:
        if not os.path.exists(start_path):
            continue
            
        print(f"Пошук у: {start_path}")
        for root, dirs, files in os.walk(start_path):
            for file in files:
                if file.lower().endswith(".lnk"):
                    full_path = os.path.join(root, file)
                    name = file[:-4] # Назва без .lnk
                    info = get_shortcut_info(full_path)
                    
                    if info and info["target"] and (info["target"].lower().endswith(".exe") or info["target"].startswith("{")):
                        if save_program_config(name, info, output_dir, icons_dir):
                            added_count += 1
                            if added_count % 10 == 0:
                                print(f"Додано {added_count} програм...")

    print(f"\nІмпорт завершено!")
    print(f"Всього додано: {added_count} програм.")
    print(f"Файли конфігурації знаходяться у: {output_dir}")

if __name__ == "__main__":
    scan_start_menu()
