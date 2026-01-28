import math
import random
import os
import sys
import importlib.util
import inspect
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import  QPainter, QColor, QLinearGradient, QBrush, QPen, QFont, QRadialGradient

def get_resource_path(relative_path):
    """ Отримує шлях до ресурсу, працює як для скрипта, так і для PyInstaller exe """
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

# Додаємо шлях до програми в sys.path, щоб плагіни могли імпортувати BaseEffect
base_dir = os.path.dirname(os.path.abspath(__file__))
if base_dir not in sys.path:
    sys.path.append(base_dir)

class BaseEffect:
    def __init__(self):
        self.cache = {}
        self.show_background = True

    def set_show_background(self, show: bool):
        self.show_background = show

    def draw(self, p: QPainter, w: int, h: int, phase: float):
        pass

    def reset_cache(self):
        self.cache = {}

class PluginEffectWrapper(BaseEffect):
    """ Обертка для динамічного завантаження та Hot Reload ефектів """
    def __init__(self, file_path, class_name):
        super().__init__()
        self.file_path = file_path
        self.class_name = class_name
        self.instance = None
        self.last_mtime = 0
        self._reload_if_needed()

    def _reload_if_needed(self):
        try:
            mtime = os.path.getmtime(self.file_path)
            if mtime > self.last_mtime:
                # Видаляємо старий модуль з кешу, щоб імпортувати заново
                mod_name = f"plugin_{os.path.basename(self.file_path)}"
                if mod_name in sys.modules:
                    del sys.modules[mod_name]
                
                spec = importlib.util.spec_from_file_location(mod_name, self.file_path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                cls = getattr(module, self.class_name)
                new_instance = cls()
                # Зберігаємо налаштування тла
                new_instance.show_background = self.show_background
                self.instance = new_instance
                self.last_mtime = mtime
                print(f"Ефект {self.class_name} перезавантажено з {os.path.basename(self.file_path)}")
        except Exception as e:
            # Якщо вже є інстанс, продовжуємо використовувати його при помилці в новому коді
            if self.instance is None:
                print(f"Помилка завантаження плагіна {self.file_path}: {e}")

    def draw(self, p, w, h, phase):
        self._reload_if_needed()
        if self.instance:
            self.instance.show_background = self.show_background
            try:
                self.instance.draw(p, w, h, phase)
            except Exception as e:
                # Виводимо помилку в консоль, але не "палимо" всю програму
                print(f"Помилка виконання ефекту {self.class_name}: {e}")

class EffectRegistry:
    def __init__(self):
        self.effects = {}
        self._load_plugins()

    def _load_plugins(self):
        plugins_dir = get_resource_path("plugins")
        if not os.path.exists(plugins_dir):
            try:
                os.makedirs(plugins_dir)
            except: pass
            return

        print(f"Сканування плагінів у {plugins_dir}...")
        for file in os.listdir(plugins_dir):
            if file.endswith(".py"):
                file_path = os.path.join(plugins_dir, file)
                try:
                    # Тимчасово імпортуємо, щоб знайти класи
                    mod_name = f"scan_{file}"
                    spec = importlib.util.spec_from_file_location(mod_name, file_path)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    
                    for name, obj in inspect.getmembers(module):
                        if inspect.isclass(obj) and issubclass(obj, BaseEffect) and obj != BaseEffect:
                            # Шукаємо назву в EFFECT_NAME або генеруємо з імені класу
                            effect_id = getattr(obj, 'EFFECT_NAME', name.lower().replace('effect', ''))
                            self.effects[effect_id] = PluginEffectWrapper(file_path, name)
                            print(f"Зареєстровано ефект: {effect_id} (клас {name})")
                except Exception as e:
                    print(f"Не вдалося завантажити плагін {file}: {e}")

    def get_effect(self, name):
        if name == "none":
            return None
        # Повертаємо вибраний ефект або намагаємося знайти 'glitch' як дефолтний
        return self.effects.get(name, self.effects.get("glitch", None))

# Compatibility functions (if needed)
def draw_glitch(p, w, h, phase): 
    # This is now just a placeholder or could use registry
    pass
