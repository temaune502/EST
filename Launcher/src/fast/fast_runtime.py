import os
import sys
import time
import shutil
import platform
import subprocess
import importlib
from PySide6.QtCore import QMetaObject, Qt, Q_ARG
from .vm import VM, Bytecode, FastExit
from .compiler import Compiler
from .shared import shared_memory

def get_base_path():
    """Returns the base path for the application, handling PyInstaller bundling."""
    if hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class FastRuntime:
    """
    Централізований виконавець для Fast DSL.
    Керує оточенням, шляхами пошуку модулів та виконанням коду.
    """
    
    def __init__(self, script_args=None, extra_builtins=None, name=None):
        self.name = name or f"Runtime_{id(self)}"
        
        base_path = get_base_path()
        # Fast standard library is now in src/fast/lib
        fast_lib_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib")
        
        self.search_paths = [
            os.getcwd(),
            fast_lib_path,
        ]
        
        self.script_args = script_args or []
        self.env = self._setup_env(extra_builtins)
        # Кожен рантайм має свій власний словник locals, що не перетинається з іншими
        self.runtime_globals = self.env.copy()
        self.vm = VM(self.runtime_globals, locals_dict=self.runtime_globals)
        self.is_running = False

        # Автоматично завантажуємо стандартну бібліотеку, якщо вона є
        self._load_std_lib()

    def _load_std_lib(self):
        """Завантажує std.fast у глобальне оточення."""
        std_path = self.resolve_fast_module("std")
        if std_path:
            try:
                with open(std_path, 'r', encoding='utf-8') as f:
                    source = f.read()
                # Виконуємо без оптимізації для швидкості ініціалізації
                self.run(source, optimize=False)
            except Exception as e:
                print(f"Error loading std.fast: {e}")

    def _sync_sys_path(self):
        """Синхронізує внутрішні шляхи пошуку з системним sys.path."""
        # Для ізоляції ми не повинні змінювати глобальний sys.path кожного разу
        # Замість цього ми будемо використовувати ці шляхи лише при імпорті через цей рантайм
        pass

    def add_search_path(self, path):
        """Додає новий шлях для пошуку модулів."""
        abs_path = os.path.abspath(path)
        if abs_path not in self.search_paths:
            self.search_paths.append(abs_path)

    def _setup_env(self, extra_builtins):
        """Створює стандартне оточення для Fast DSL."""
        
        def terminate(code=0):
            """Завершує виконання лише цього рантайму."""
            raise FastExit(code)

        def notify(title, message, icon="🚀"):
            """Показує сповіщення через системний трей лаунчера (якщо доступно)."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "tray_icon"):
                    # Використовуємо іменований аргумент або просто передаємо int
                    # QSystemTrayIcon.Information має значення 1
                    # Ми використовуємо "int" як тип аргументу, оскільки MessageIcon є перерахуванням,
                    # яке в C++ представлено цілим числом.
                    QMetaObject.invokeMethod(launcher.tray_icon, "showMessage",
                                           Qt.QueuedConnection,
                                           Q_ARG(str, title),
                                           Q_ARG(str, message),
                                           Q_ARG("QSystemTrayIcon::MessageIcon", 1),
                                           Q_ARG(int, 5000))
                    return True
            print(f"NOTIFICATION: {title} - {message}")
            return False

        def get_programs():
            """Повертає список всіх програм у лаунчері."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    return [t.name for t in launcher.launcher_area.tiles]
            return []

        def start_program(name):
            """Запускає програму за її ім'ям."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    for tile in launcher.launcher_area.tiles:
                        if tile.name == name:
                            QMetaObject.invokeMethod(tile, "run_program", Qt.QueuedConnection)
                            return True
            return False

        def stop_program(name):
            """Зупиняє програму за її ім'ям."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    for tile in launcher.launcher_area.tiles:
                        if tile.name == name:
                            QMetaObject.invokeMethod(tile, "stop_program", Qt.QueuedConnection)
                            return True
            return False

        def get_status(name):
            """Повертає статус програми (running/stopped)."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    for tile in launcher.launcher_area.tiles:
                        if tile.name == name:
                            return "running" if (tile.current_pid or (tile.native_thread and tile.native_thread.isRunning())) else "stopped"
            return "unknown"

        def launcher_hide():
            """Ховає вікно лаунчера."""
            if extra_builtins and "launcher" in extra_builtins:
                QMetaObject.invokeMethod(extra_builtins["launcher"], "hide", Qt.QueuedConnection)
                return True
            return False

        def launcher_show():
            """Показує вікно лаунчера."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                QMetaObject.invokeMethod(launcher, "show", Qt.QueuedConnection)
                QMetaObject.invokeMethod(launcher, "raise_", Qt.QueuedConnection)
                QMetaObject.invokeMethod(launcher, "activateWindow", Qt.QueuedConnection)
                return True
            return False

        def launcher_close():
            """Закриває лаунчер."""
            if extra_builtins and "launcher" in extra_builtins:
                QMetaObject.invokeMethod(extra_builtins["launcher"], "close", Qt.QueuedConnection)
                return True
            return False

        def launcher_set_theme(theme_name):
            """Змінює тему лаунчера (напр. 'dark', 'light')."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "load_theme"):
                    QMetaObject.invokeMethod(launcher, "load_theme", 
                                           Qt.QueuedConnection, 
                                           Q_ARG(str, theme_name))
                    return True
            return False

        def launcher_set_bg_color(color):
            """Змінює колір фону робочої області."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    QMetaObject.invokeMethod(launcher.launcher_area, "set_background_color", 
                                           Qt.QueuedConnection, 
                                           Q_ARG(str, color))
                    return True
            return False

        def launcher_set_bg_image(path):
            """Змінює зображення фону робочої області."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    full_path = os.path.abspath(path)
                    QMetaObject.invokeMethod(launcher.launcher_area, "set_background_image", 
                                           Qt.QueuedConnection, 
                                           Q_ARG(str, full_path))
                    return True
            return False

        def launcher_set_style(selector, property_name, value):
            """Змінює стиль QSS для певного селектора."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                current_qss = launcher.styleSheet()
                new_rule = f"\n{selector} {{ {property_name}: {value}; }}\n"
                QMetaObject.invokeMethod(launcher, "setStyleSheet", 
                                       Qt.QueuedConnection, 
                                       Q_ARG(str, current_qss + new_rule))
                return True
            return False

        def launcher_get_tile_info(name):
            """Повертає інформацію про плитку (колір, іконка, шлях)."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    for tile in launcher.launcher_area.tiles:
                        if tile.name == name:
                            return {
                                "name": tile.name,
                                "color": tile.color,
                                "icon": tile.icon_data,
                                "path": tile.config_path
                            }
            return None

        def launcher_set_tile_info(name, info):
            """Оновлює параметри плитки (color, icon)."""
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                if hasattr(launcher, "launcher_area"):
                    for tile in launcher.launcher_area.tiles:
                        if tile.name == name:
                            if "color" in info:
                                tile.color = info["color"]
                            if "icon" in info:
                                tile.icon_data = info["icon"]
                                QMetaObject.invokeMethod(tile, "set_icon", 
                                                       Qt.QueuedConnection, 
                                                       Q_ARG(str, tile.icon_data))
                            QMetaObject.invokeMethod(tile, "update_style", Qt.QueuedConnection)
                            return True
            return False

        def launcher_add_program(name, path, icon="🚀", color="#3498db", args="", workdir="", is_script=False, is_background=False, is_hidden=False):
            """Додає нову програму до лаунчера."""
            print(f"Додаю програму: {name} з шляхом: {path}")
            if extra_builtins and "launcher" in extra_builtins:
                launcher = extra_builtins["launcher"]
                data = {
                    "name": name,
                    "path": path,
                    "icon": icon,
                    "color": color,
                    "args": args,
                    "workdir": workdir,
                    "is_script": is_script,
                    "background_worker": is_background,
                    "hidden": is_hidden
                }
                
                # Використовуємо існуючий метод MainWindow.add_program_from_data
                if hasattr(launcher, "add_program_from_data"):
                    # Передаємо об'єкт безпосередньо, PySide6 зазвичай справляється з dict автоматично,
                    # але invokeMethod потребує правильної реєстрації типу.
                    # Спробуємо передати через Q_ARG(object, data) або просто виклик
                    # Оскільки ми вже в Python, ми можемо спробувати використати QTimer для виклику в головному потоці
                    from PySide6.QtCore import QTimer
                    QTimer.singleShot(0, lambda: launcher.add_program_from_data(data))
                    print(f"Програма {name} успішно додана до лаунчера.")
                    return True
            return False

        def shared_set(key, value):
            """Зберігає дані у спільній пам'яті."""
            shared_memory.set(key, value)
            return True

        def shared_get(key, default=None):
            """Отримує дані зі спільної пам'яті."""
            return shared_memory.get(key, default)

        def shared_keys():
            """Повертає всі ключі спільної пам'яті."""
            return shared_memory.keys()

        def safe_sleep(seconds):
            """Затримка, яка перевіряє чи не було перервано виконання."""
            start_time = time.time()
            while time.time() - start_time < seconds:
                if hasattr(self, 'vm') and self.vm.interrupted:
                    raise FastExit("Interrupted during sleep")
                # Sleep in small chunks to allow interruption
                time.sleep(0.1)
                
        def safe_path_exists(path):
            if path is None:
                return False
            try:
                return os.path.exists(path)
            except:
                return False

        env = {
            # Basic
            'print': print,
            'len': len,
            'range': range,
            'type': type,
            'str': str,
            'int': int,
            'float': float,
            'list': list,
            'dict': dict,
            'input': input,
            'round': round,
            'abs': abs,
            'max': max,
            'min': min,
            'open': open,
            'exit': sys.exit,
            'quit': sys.exit,
            'terminate': terminate,
            'argv': self.script_args,
            'notify': notify,
            'get_programs': get_programs,
            'run': start_program,
            'stop': stop_program,
            'status': get_status,
            'hide': launcher_hide,
            'show': launcher_show,
            'close': launcher_close,
            'set_theme': launcher_set_theme,
            'set_bg_color': launcher_set_bg_color,
            'set_bg_image': launcher_set_bg_image,
            'set_style': launcher_set_style,
            'add_program': launcher_add_program,
            'get_tile_info': launcher_get_tile_info,
            'set_tile_info': launcher_set_tile_info,
            
            # Shared Memory
            'shared_set': shared_set,
            'shared_get': shared_get,
            'shared_keys': shared_keys,
            
            
            # Python Interop
            'import_module': self._safe_import_module,
            'getattr': getattr,
            'setattr': setattr,
            'hasattr': hasattr,
            
            # System Info
            'sys': sys,
            'os': os,
            'platform': platform.system(),
            'cpu': platform.processor(),
            'cwd': os.getcwd,
            
            # File System
            'ls': os.listdir,
            'exists': safe_path_exists,
            'mkdir': os.makedirs,
            'rm': os.remove,
            'rmdir': shutil.rmtree,
            'mv': shutil.move,
            'cp': shutil.copy2,
            
            # Time
            'sleep': safe_sleep,
            'now': time.time,
            'date': lambda: time.strftime("%Y-%m-%d %H:%M:%S"),
            'log': lambda *args: print("[LOG]", *args),
            'true': True,
            'false': False,
            'None': None,
            
            # Shell
            'exec': lambda cmd: subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout,
            'shell': lambda cmd: os.system(cmd),
        }
        
        if extra_builtins:
            env.update(extra_builtins)
        return env

    def _safe_import_module(self, module_name):
        """Імпортує Python модуль з урахуванням ізольованих шляхів пошуку."""
        import sys
        original_path = sys.path.copy()
        try:
            # Тимчасово додаємо ізольовані шляхи для цього імпорту
            for path in reversed(self.search_paths):
                abs_path = os.path.abspath(path)
                if abs_path not in sys.path:
                    sys.path.insert(0, abs_path)
            
            return importlib.import_module(module_name)
        except ImportError as e:
            # Спробуємо знайти як Fast модуль через resolve_fast_module
            # але це для pyimport, тому зазвичай тут тільки Python модулі
            raise e
        finally:
            # Відновлюємо оригінальний шлях
            sys.path = original_path

    def resolve_fast_module(self, module_name):
        """Знаходить шлях до .fast файлу у всіх зареєстрованих шляхах пошуку."""
        for base_path in self.search_paths:
            filename = os.path.join(base_path, module_name + ".fast")
            if os.path.exists(filename):
                return filename
        return None

    def compile(self, source, optimize=True):
        """Компілює вихідний код у байткод, передаючи себе як контекст для пошуку імпортів."""
        compiler = Compiler(runtime=self)
        return compiler.compile(source, optimize=optimize)

    def run(self, source_or_bytecode, optimize=False):
        """Виконує вихідний код або байт-код. За замовчуванням оптимізація вимкнена для скриптів."""
        self.is_running = True
        try:
            if isinstance(source_or_bytecode, Bytecode):
                bytecode = source_or_bytecode
            else:
                bytecode = self.compile(source_or_bytecode, optimize=optimize)
            
            return self.vm.run(bytecode)
        except FastExit as e:
            # Повертаємо код виходу замість падіння всього Python
            return e.args[0] if e.args else 0
        finally:
            self.is_running = False

    def stop(self):
        """Примусово зупиняє виконання (безпечно для потоків)."""
        self.is_running = False
        if hasattr(self, 'vm'):
            self.vm.interrupted = True

class FastManager:
    """
    Менеджер для керування багатьма екземплярами рантаймів.
    Дозволяє ізолювати середовища та шляхи імпорту.
    """
    
    def __init__(self):
        self.runtimes = {}
        self.global_search_paths = []

    def create_runtime(self, name=None, script_args=None, extra_builtins=None, use_global_paths=True):
        """Створює та реєструє новий рантайм."""
        runtime = FastRuntime(script_args=script_args, extra_builtins=extra_builtins, name=name)
        name = runtime.name
        
        if use_global_paths:
            for path in self.global_search_paths:
                runtime.add_search_path(path)
                
        self.runtimes[name] = runtime
        return runtime

    def add_global_path(self, path):
        """Додає шлях пошуку для всіх майбутніх рантаймів."""
        abs_path = os.path.abspath(path)
        if abs_path not in self.global_search_paths:
            self.global_search_paths.append(abs_path)
        
        # Оновлюємо вже існуючі рантайми
        for rt in self.runtimes.values():
            rt.add_search_path(abs_path)

    def get_runtime(self, name):
        """Отримати рантайм за іменем."""
        return self.runtimes.get(name)

    def remove_runtime(self, name):
        """Видалити рантайм з менеджеру."""
        if name in self.runtimes:
            rt = self.runtimes.pop(name)
            if rt.is_running:
                # Спроба зупинити, якщо він ще працює
                try:
                    rt.stop()
                except:
                    pass

    def run_parallel(self, code_map):
        """
        Запускає кілька скриптів паралельно (через Python Threads).
        code_map: {'runtime_name': 'code_or_file'}
        """
        import threading
        
        threads = []
        results = {}

        def thread_target(name, source):
            rt = self.get_runtime(name)
            if not rt:
                rt = self.create_runtime(name)
            
            # Якщо source - це файл, зчитуємо його
            if os.path.exists(source):
                with open(source, 'r', encoding='utf-8') as f:
                    source = f.read()
            
            results[name] = rt.run(source)

        for name, source in code_map.items():
            t = threading.Thread(target=thread_target, args=(name, source))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()
            
        return results

    def add_global_path(self, path):
        """Додає шлях пошуку для всіх майбутніх рантаймів."""
        abs_path = os.path.abspath(path)
        if abs_path not in self.global_search_paths:
            self.global_search_paths.append(abs_path)
        
        # Оновлюємо вже існуючі рантайми
        for rt in self.runtimes.values():
            rt.add_search_path(abs_path)

# Глобальний екземпляр для спрощеного доступу (опціонально)
_default_runtime = None

def get_runtime():
    global _default_runtime
    if _default_runtime is None:
        _default_runtime = FastRuntime()
    return _default_runtime
