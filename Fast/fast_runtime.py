import os
import sys
import time
import shutil
import platform
import subprocess
import importlib
from vm2 import VM, Bytecode, FastExit
from compiler import Compiler

class FastRuntime:
    """
    Централізований виконавець для Fast DSL.
    Керує оточенням, шляхами пошуку модулів та виконанням коду.
    """
    
    def __init__(self, script_args=None, extra_builtins=None, name=None):
        self.name = name or f"Runtime_{id(self)}"
        self.search_paths = [
            os.getcwd(),
            os.path.join(os.getcwd(), "lib"),
        ]
        
        self.script_args = script_args or []
        self.env = self._setup_env(extra_builtins)
        # Кожен рантайм має свій власний словник locals, що не перетинається з іншими
        self.runtime_globals = self.env.copy()
        self.vm = VM(self.runtime_globals, locals_dict=self.runtime_globals)
        self.is_running = False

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
            'exit': sys.exit,
            'quit': sys.exit,
            'terminate': terminate,
            'argv': self.script_args,
            
            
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
            'exists': os.path.exists,
            'mkdir': os.makedirs,
            'rm': os.remove,
            'rmdir': shutil.rmtree,
            'mv': shutil.move,
            'cp': shutil.copy2,
            
            # Time
            'sleep': time.sleep,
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

    def compile(self, source, optimize=True, file_path=None):
        """Компілює вихідний код у байткод, передаючи себе як контекст для пошуку імпортів."""
        compiler = Compiler(runtime=self)
        if file_path:
            compiler.included_files.add(os.path.abspath(file_path))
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
        """Примусово зупиняє виконання (якщо можливо)."""
        # В однопотоковому режимі це важко зробити ззовні, 
        # але для багатопотоковості ми можемо виставити прапорець
        # VM має його перевіряти (реалізуємо пізніше за потреби)
        raise FastExit("Manual stop")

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
