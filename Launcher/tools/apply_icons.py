import os
import json
import re

def clean_name(name):
    """Очищує ім'я для полегшення пошуку збігів"""
    return re.sub(r'[^a-zA-Z0-9а-яА-Я]', '', name).lower()

def apply_icons():
    """Співставляє іконки з папки icons з конфігураціями програм у config/programs"""
    project_root = os.getcwd()
    programs_dir = os.path.join(project_root, "config", "programs")
    icons_dir = os.path.join(project_root, "icons")

    if not os.path.exists(programs_dir):
        print(f"Помилка: Директорія {programs_dir} не знайдена.")
        return

    if not os.path.exists(icons_dir):
        print(f"Помилка: Директорія {icons_dir} не знайдена. Створіть її та додайте іконки.")
        os.makedirs(icons_dir)
        return

    # Збираємо всі доступні іконки
    available_icons = {}
    for f in os.listdir(icons_dir):
        if f.lower().endswith(('.png', '.jpg', '.jpeg', '.ico', '.svg')):
            name_without_ext = os.path.splitext(f)[0]
            available_icons[clean_name(name_without_ext)] = f
            # Також додаємо оригінальне ім'я без розширення
            available_icons[name_without_ext.lower()] = f

    print(f"Знайдено іконок: {len(available_icons)}")
    
    updated_count = 0
    
    # Проходимо по всіх конфігураціях програм
    for filename in os.listdir(programs_dir):
        if filename.endswith(".json"):
            config_path = os.path.join(programs_dir, filename)
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                
                program_name = config.get("name", "")
                exe_path = config.get("path", "")
                exe_name = os.path.splitext(os.path.basename(exe_path))[0] if exe_path else ""
                
                # Варіанти для пошуку збігу
                search_terms = [
                    clean_name(program_name),
                    program_name.lower(),
                    clean_name(exe_name),
                    exe_name.lower(),
                    clean_name(os.path.splitext(filename)[0]), # ім'я самого файлу конфігурації
                    os.path.splitext(filename)[0].lower()
                ]
                
                found_icon = None
                for term in search_terms:
                    if term in available_icons:
                        found_icon = available_icons[term]
                        break
                
                if found_icon:
                    icon_relative_path = os.path.join("icons", found_icon)
                    # Оновлюємо лише якщо іконка змінилася
                    if config.get("icon") != icon_relative_path:
                        config["icon"] = icon_relative_path
                        with open(config_path, "w", encoding="utf-8") as f:
                            json.dump(config, f, indent=4, ensure_ascii=False)
                        print(f"✅ Встановлено іконку для '{program_name}': {found_icon}")
                        updated_count += 1
                else:
                    # Якщо іконку не знайдено, залишаємо як є
                    pass
                    
            except Exception as e:
                print(f"❌ Помилка при обробці {filename}: {e}")

    print(f"\nЗавершено! Оновлено програм: {updated_count}")

if __name__ == "__main__":
    apply_icons()
