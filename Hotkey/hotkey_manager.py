import json
import os
import sys
import threading
import time
import subprocess
import plyer
from pynput import keyboard
from PIL import Image, ImageDraw
import pystray

# Функція для отримання базового шляху (працює і для EXE)
def get_base_path():
    if getattr(sys, 'frozen', False):
        # Якщо запущено як EXE, повертаємо шлях до папки з EXE
        return os.path.dirname(sys.executable)
    # Якщо запущено як скрипт, повертаємо шлях до скрипта
    return os.path.dirname(os.path.abspath(__file__))

BASE_PATH = get_base_path()

# Додаємо шлях до Fast, щоб імпортувати рантайм
fast_path = os.path.join(BASE_PATH, 'Fast')
if fast_path not in sys.path:
    sys.path.append(fast_path)

try:
    from fast_runtime import FastRuntime, FastManager
except ImportError:
    print("Помилка: Не вдалося знайти компоненти Fast. Переконайтеся, що папка 'Fast' знаходиться в поточному каталозі.")
    sys.exit(1)

class HotkeyManager:
    # Мапа для перетворення символів у VK коди (для незалежності від розкладки)
    VK_MAP = {
        'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45, 'f': 0x46, 'g': 0x47, 'h': 0x48,
        'i': 0x49, 'j': 0x4A, 'k': 0x4B, 'l': 0x4C, 'm': 0x4D, 'n': 0x4E, 'o': 0x4F, 'p': 0x50,
        'q': 0x51, 'r': 0x52, 's': 0x53, 't': 0x54, 'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58,
        'y': 0x59, 'z': 0x5A,
        '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34, '5': 0x35, '6': 0x36, '7': 0x37,
        '8': 0x38, '9': 0x39
    }

    def __init__(self, config_path=None):
        if config_path is None:
            self.config_path = os.path.join(BASE_PATH, 'hotkeys.json')
        else:
            self.config_path = config_path
        self.hotkeys = {}
        self.manager = FastManager()
        self.manager.add_global_path(fast_path)
        self.manager.add_global_path(os.path.join(fast_path, 'lib'))
        self.manager.add_global_path(os.path.join(fast_path, 'res'))
        self.listener = None
        self.active_hotkeys = [] # Список об'єктів keyboard.HotKey
        self.icon = None
        self.last_config_mtime = 0
        self.running = True
        self.load_config()

    def parse_hotkey_string(self, combo_str):
        """Перетворює рядок хоткея у множину об'єктів Key/KeyCode, незалежну від розкладки."""
        parts = combo_str.lower().split('+')
        keys = set()
        
        for part in parts:
            part = part.strip()
            # Спеціальні клавіші
            if part == '<ctrl>': keys.add(keyboard.Key.ctrl)
            elif part == '<shift>': keys.add(keyboard.Key.shift)
            elif part == '<alt>': keys.add(keyboard.Key.alt)
            elif part == '<cmd>': keys.add(keyboard.Key.cmd)
            elif part == '<enter>': keys.add(keyboard.Key.enter)
            elif part == '<space>': keys.add(keyboard.Key.space)
            elif part == '<tab>': keys.add(keyboard.Key.tab)
            elif part == '<backspace>': keys.add(keyboard.Key.backspace)
            elif part == '<delete>': keys.add(keyboard.Key.delete)
            elif part.startswith('<f') and part.endswith('>'):
                try:
                    f_num = int(part[2:-1])
                    keys.add(getattr(keyboard.Key, f'f{f_num}'))
                except: pass
            # Звичайні літери та цифри (використовуємо VK коди)
            elif len(part) == 1 and part in self.VK_MAP:
                keys.add(keyboard.KeyCode.from_vk(self.VK_MAP[part]))
            else:
                # Якщо не в мапі, пробуємо як є (може бути специфічний символ)
                keys.add(keyboard.KeyCode.from_char(part))
        
        return keys

    def load_config(self):
        if not os.path.exists(self.config_path):
            print(f"Попередження: Конфігураційний файл {self.config_path} не знайдено.")
            return False

        try:
            mtime = os.path.getmtime(self.config_path)
            if mtime <= self.last_config_mtime:
                return False

            with open(self.config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.hotkeys = data
                self.last_config_mtime = mtime
                print(f"Завантажено {len(self.hotkeys)} хоткеїв.")
                return True
        except Exception as e:
            print(f"Помилка завантаження конфігурації: {e}")
            return False

    def reload_listener(self):
        """Перезавантажує слухача клавіш при зміні конфігурації."""
        if self.listener:
            try:
                # Використовуємо stop() замість завершення потоку
                self.listener.stop()
                self.listener.join() # Чекаємо завершення
            except Exception as e:
                print(f"Помилка при зупинці слухача: {e}")

        if not self.hotkeys:
            print("Немає хоткеїв для реєстрації.")
            return

        self.active_hotkeys = []
        self.pressed_keys = set()
        
        for combo, config in self.hotkeys.items():
            if isinstance(config, str):
                script_path = config
                mode = 'native'
                hide_console = True
                args = []
            else:
                script_path = config.get('path')
                mode = config.get('mode', 'native')
                hide_console = config.get('hide_console', True)
                args = config.get('args', [])
            
            try:
                keys = self.parse_hotkey_string(combo)
                self.active_hotkeys.append({
                    'keys': keys,
                    'action': lambda p=script_path, m=mode, h=hide_console, a=args: self.run_fast_script(p, m, h, a),
                    'combo': combo,
                    'triggered': False
                })
                print(f"Зареєстровано хоткей: {combo}")
            except Exception as e:
                print(f"Помилка при парсингу хоткея {combo}: {e}")

        def get_key_id(key):
            """Нормалізує клавішу до ID (VK код або Key)."""
            # Для спеціальних клавіш (modifiers)
            if key == keyboard.Key.ctrl_l or key == keyboard.Key.ctrl_r or key == keyboard.Key.ctrl:
                return keyboard.Key.ctrl
            if key == keyboard.Key.shift_l or key == keyboard.Key.shift_r or key == keyboard.Key.shift:
                return keyboard.Key.shift
            if key == keyboard.Key.alt_l or key == keyboard.Key.alt_r or key == keyboard.Key.alt:
                return keyboard.Key.alt
            if key == keyboard.Key.cmd_l or key == keyboard.Key.cmd_r or key == keyboard.Key.cmd:
                return keyboard.Key.cmd
            
            # Для звичайних клавіш - використовуємо VK код
            vk = getattr(key, 'vk', None)
            if vk is not None:
                return vk
            return key

        def on_press(key):
            try:
                k_id = get_key_id(key)
                # print(f"Натиснуто клавішу: {key} (ID: {k_id})") # Вимкнено логування для чистоти консолі
                
                self.pressed_keys.add(k_id)
                
                # Перевіряємо всі хоткеї
                for hk in self.active_hotkeys:
                    # Отримуємо ID клавіш хоткея
                    hk_ids = set()
                    for k in hk['keys']:
                        hk_ids.add(get_key_id(k))
                    
                    # Якщо всі клавіші хоткея натиснуті
                    if hk_ids.issubset(self.pressed_keys):
                        if not hk['triggered']:
                            hk['triggered'] = True
                            print(f"🔥 Хоткей спрацював: {hk['combo']}")
                            hk['action']()
            except Exception as e:
                print(f"Помилка в on_press: {e}")

        def on_release(key):
            try:
                k_id = get_key_id(key)
                if k_id in self.pressed_keys:
                    self.pressed_keys.remove(k_id)
                
                # Скидаємо прапор спрацювання
                for hk in self.active_hotkeys:
                    hk_ids = set()
                    for k in hk['keys']:
                        hk_ids.add(get_key_id(k))
                    
                    if not hk_ids.issubset(self.pressed_keys):
                        hk['triggered'] = False
            except Exception as e:
                print(f"Помилка в on_release: {e}")

        try:
            # Створюємо слухача, але не стартуємо його одразу через GlobalHotKeys
            # Використовуємо звичайний Listener для Layout Independence
            self.listener = keyboard.Listener(on_press=on_press, on_release=on_release)
            self.listener.start()
            print("Слухач хоткеїв (Layout Independent) оновлений.")
        except Exception as e:
            print(f"Непередбачена помилка при запуску слухача: {e}")
            import traceback
            traceback.print_exc()

    def watch_config(self):
        """Фоновий потік для відстеження змін у конфігураційному файлі."""
        while self.running:
            if self.load_config():
                self.reload_listener()
            time.sleep(5)

    def create_tray_icon(self):
        """Створює іконку в треї."""
        # Створюємо просту іконку (червоний квадрат з літерою F)
        width = 64
        height = 64
        image = Image.new('RGB', (width, height), color=(200, 0, 0))
        dc = ImageDraw.Draw(image)
        dc.rectangle([10, 10, 54, 54], fill=(255, 255, 255))
        dc.text((22, 12), "F", fill=(200, 0, 0), font=None) # Дефолтний шрифт може бути малим

        def on_exit(icon, item):
            self.running = False
            icon.stop()
            if self.listener:
                self.listener.stop()
            os._exit(0)

        menu = pystray.Menu(
            pystray.MenuItem('Reload Config', lambda: (self.load_config() and self.reload_listener())),
            pystray.MenuItem('Exit', on_exit)
        )

        self.icon = pystray.Icon("FastHotkey", image, "Fast Hotkey Manager", menu)
        self.icon.run()

    def run_fast_script(self, script_path, mode='native', hide_console=True, args=None):
        """Виконує Fast скрипт у вказаному режимі (native або external)."""
        if args is None: args = []
        if not os.path.exists(script_path):
            self.log_error(f"Скрипт {script_path} не знайдено.")
            return

        print(f"Запуск скрипта ({mode}, hide_console={hide_console}, args={args}): {script_path}")
        
        def task():
            try:
                # Використовуємо абсолютний шлях
                abs_script_path = os.path.abspath(script_path)
                
                if mode == 'native':
                    # Створюємо ізольований рантайм для кожного запуску
                    runtime = FastRuntime(script_args=args)
                    runtime.vm.globals['argv'] = args
                    
                    runtime.add_search_path(fast_path)
                    runtime.add_search_path(os.path.join(fast_path, "lib"))
                    runtime.add_search_path(os.path.join(fast_path, "res"))
                    
                    if abs_script_path.endswith('.fastc'):
                        from vm import Bytecode
                        bytecode = Bytecode.load(abs_script_path)
                        result = runtime.run(bytecode)
                    else:
                        with open(abs_script_path, 'r', encoding='utf-8') as f:
                            source = f.read()
                        result = runtime.run(source)
                    
                    print(f"Скрипт {script_path} завершено з результатом: {result}")
                else:
                    # Зовнішній запуск через cli.py
                    cli_path = os.path.join(fast_path, 'cli.py')
                    
                    creation_flags = 0
                    if sys.platform == 'win32':
                        if hide_console:
                            # CREATE_NO_WINDOW
                            creation_flags = 0x08000000
                        else:
                            # CREATE_NEW_CONSOLE для запуску в окремому вікні
                            creation_flags = 0x00000010
                    
                    cmd = ['py', cli_path, 'run', script_path] + [str(a) for a in args]
                    
                    # Якщо консоль прихована, зчитуємо вивід. Якщо ні — просто запускаємо процес окремо.
                    if hide_console:
                        process = subprocess.Popen(
                            cmd,
                            creationflags=creation_flags,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,
                            text=True,
                            cwd=BASE_PATH
                        )
                        stdout, stderr = process.communicate()
                        if stdout: print(f"STDOUT ({script_path}): {stdout.strip()}")
                        if stderr: 
                            print(f"STDERR ({script_path}): {stderr.strip()}")
                            self.log_error(f"Помилка у зовнішньому скрипті {script_path}: {stderr.strip()}")
                    else:
                        # Запуск у новому вікні без перехоплення потоків
                        subprocess.Popen(
                            cmd,
                            creationflags=creation_flags,
                            cwd=BASE_PATH
                        )
                    
                    print(f"Скрипт {script_path} (external) запущено.")
            except Exception as e:
                error_msg = f"Помилка під час виконання {script_path}: {e}"
                print(error_msg)
                self.log_error(error_msg)

        threading.Thread(target=task, daemon=True).start()

    def log_error(self, message):
        """Записує помилку у файл log.txt та показує сповіщення."""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        log_path = os.path.join(BASE_PATH, "error_log.txt")
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {message}\n")
            
            # Показуємо сповіщення про помилку
            plyer.notification.notify(
                title="Fast Hotkey Error",
                message=message,
                app_name="FastHotkey",
                timeout=5
            )
        except:
            pass

    def start(self):
        """Запускає менеджер з усіма функціями."""
        # 1. Початковий запуск слухача
        self.reload_listener()
        
        # 2. Запуск потоку спостереження за конфігурацією
        threading.Thread(target=self.watch_config, daemon=True).start()
        
        # 3. Запуск іконки в треї (блокуючий виклик)
        print("Менеджер запущено. Іконка доступна в системному треї.")
        self.create_tray_icon()

if __name__ == "__main__":
    manager = HotkeyManager()
    manager.start()
