import sys
import ctypes
import json
import os
from PySide6.QtCore import Qt, QTimer, QMetaObject, Slot, Signal
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from win import attach_to_workerw, is_occluded
from effects import EffectRegistry
from widgets import WidgetRegistry
from backgrounds import BackgroundManager
from client import UDPClient


def get_resource_path(relative_path):
    """ Отримує шлях до ресурсу, працює як для скрипта, так і для PyInstaller exe """
    if getattr(sys, 'frozen', False):
        # Якщо запущено як exe (PyInstaller)
        # sys._MEIPASS - це шлях до тимчасової папки з ресурсами (для --onefile)
        # Але для пресетів краще шукати поруч з exe файлом
        base_path = os.path.dirname(sys.executable)
    else:
        # Якщо запущено як скрипт
        base_path = os.path.dirname(os.path.abspath(__file__))
    
    return os.path.join(base_path, relative_path)

class DynamicWallpaper(QOpenGLWidget):
    remote_command_signal = Signal(dict)

    def __init__(self, config=None):
        super().__init__()
        
        # Connect remote command signal
        self.remote_command_signal.connect(self._process_remote_command)
        
        # Default configuration
        self.config = config or {
            "effect": "glitch",
            "effects_playlist": [],
            "playlist_interval": 30000, # 30 seconds
            "background": {"type": "none"},
            "widgets": [
                {"type": "clock", "anchor": "top-left", "x": 30, "y": 30}
            ],
            "remote": {
                "enabled": True,
                "group": "WALLPAPER",
                "name": socket.gethostname() if 'socket' in globals() else "Desktop"
            }
        }

        self.effect_registry = EffectRegistry()
        self.widget_registry = WidgetRegistry()
        self.bg_manager = BackgroundManager(self.config.get("background"))
        
        # Initialize effect management
        self.playlist = self.config.get("effects_playlist", [])
        self.playlist_interval = self.config.get("playlist_interval", 30000)
        self.current_playlist_idx = 0
        
        initial_effect = self.config.get("effect", "glitch")
        self.current_effect = self.effect_registry.get_effect(initial_effect)
        self.next_effect = None
        self.transition_alpha = 0.0 # 0.0 to 1.0
        self.is_transitioning = False
        
        # Initialize widgets
        self.active_widgets = []
        for i, w_conf in enumerate(self.config.get("widgets", [])):
            w_type = w_conf.get("type")
            widget = self.widget_registry.create_widget(w_type, w_conf)
            if widget:
                # Assign ID if not present
                if not hasattr(widget, 'id') or not widget.id:
                    widget.id = w_conf.get('id', f"widget_{i}")
                self.active_widgets.append(widget)

        self.setWindowFlags(
            Qt.Window | Qt.FramelessWindowHint | Qt.Tool | Qt.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        screen = QApplication.primaryScreen()
        size = screen.size()
        self.resize(size.width(), size.height())
        self.move(0, 0)

        self.phase = 0.0
        # Отримуємо FPS з конфігурації, за замовчуванням 22
        self.fps = self.config.get("fps", 22)
        self.frame_interval_ms = int(1000 / self.fps)
        self.frame_count_total = 0
        self.frame_count_second = 0
        self._last_fps_print_ms = 0

        # Initialize Remote Client
        self.client = None
        remote_conf = self.config.get("remote", {})
        if remote_conf.get("enabled", True):
            self._setup_remote(remote_conf)

        self.timer = QTimer(self)
        # Використовуємо PreciseTimer для більш точного фреймрейту
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.timer.start(self.frame_interval_ms)

        self.visibility_timer = QTimer(self)
        self.visibility_timer.timeout.connect(self._check_visibility)
        self.visibility_timer.start(800)

        # Playlist timer
        if self.playlist:
            self.playlist_timer = QTimer(self)
            self.playlist_timer.timeout.connect(self._next_playlist_effect)
            self.playlist_timer.start(self.playlist_interval)

    def _setup_remote(self, conf):
        try:
            import socket
            group = conf.get("group", "WALLPAPER")
            name = conf.get("name", socket.gethostname())
            full_name = f"{group}.{name}"
            
            # Initialize UDPClient with the new structure
            self.client = UDPClient(
                name=full_name,
                callback=self._handle_remote_message,
                server_host=conf.get("server_host", "127.0.0.1"),
                server_port=conf.get("server_port", 5000)
            )
            print(f"Remote control enabled: {full_name} connected to {self.client.server_addr[0]}:{self.client.server_addr[1]}")
        except Exception as e:
            print(f"Failed to setup remote control: {e}")

    def _handle_remote_message(self, payload):
        # Отримуємо повідомлення з іншого потоку (UDP)
        # Використовуємо сигнал, щоб виконати обробку в головному потоці.
        self.remote_command_signal.emit(payload)

    @Slot(object)
    def _process_remote_command(self, payload):
        if not isinstance(payload, dict):
            return

        cmd = payload.get("cmd")
        if not cmd:
            return

        print(f"Remote command received: {cmd}")

        if cmd == "switch_effect":
            effect_name = payload.get("name")
            if effect_name:
                self.next_effect = self.effect_registry.get_effect(effect_name)
                if self.next_effect:
                    self.is_transitioning = True
                    self.transition_alpha = 0.0
                    print(f"Switching to effect: {effect_name}")

        elif cmd == "update_config":
            new_params = payload.get("params", {})
            for k, v in new_params.items():
                if hasattr(self, k):
                    setattr(self, k, v)
                    print(f"Config updated: {k} = {v}")
                
                # Спеціальна обробка для FPS
                if k == "fps":
                    self.fps = int(v)
                    self.frame_interval_ms = int(1000 / self.fps)
                    if hasattr(self, 'timer'):
                        self.timer.setInterval(self.frame_interval_ms)
                    print(f"FPS changed to: {self.fps} (interval: {self.frame_interval_ms}ms)")
                
                if k == "playlist_interval" and hasattr(self, 'playlist_timer'):
                    self.playlist_timer.setInterval(v)

        elif cmd == "update_widget":
            w_id = payload.get("id")
            w_index = payload.get("index")
            new_w_conf = payload.get("config", {})
            
            target_widget = None
            if w_id:
                for w in self.active_widgets:
                    if getattr(w, 'id', None) == w_id:
                        target_widget = w
                        break
            elif w_index is not None and 0 <= w_index < len(self.active_widgets):
                target_widget = self.active_widgets[w_index]

            if target_widget:
                # Update widget config
                target_widget.config.update(new_w_conf)
                # Update position if x/y/anchor changed
                if 'x' in new_w_conf: target_widget.x = new_w_conf['x']
                if 'y' in new_w_conf: target_widget.y = new_w_conf['y']
                if 'anchor' in new_w_conf: target_widget.anchor = new_w_conf['anchor']
                print(f"Widget {getattr(target_widget, 'id', 'unnamed')} updated")

        elif cmd == "restart_render":
            self.phase = 0.0
            print("Render restarted")

        elif cmd == "set_background":
            bg_conf = payload.get("config")
            if bg_conf:
                if hasattr(self, 'bg_manager') and self.bg_manager:
                    self.bg_manager.cleanup()
                self.bg_manager = BackgroundManager(bg_conf)
                print("Background updated")
        
        elif cmd == "set_show_background":
            show = payload.get("show", True)
            if self.current_effect:
                self.current_effect.set_show_background(show)
                print(f"Show background set to: {show}")

        elif cmd == "load_preset":
            preset_name = payload.get("name")
            if preset_name:
                print(f"Remote command: Loading preset '{preset_name}'")
                self._load_preset(preset_name)

    def _load_preset(self, preset_name):
        # Allow both "name" and "name.json"
        if not preset_name.endswith('.json'):
            preset_name += '.json'
            
        preset_path = get_resource_path(os.path.join('presets', preset_name))
        if not os.path.exists(preset_path):
            print(f"Preset not found: {preset_path}")
            return

        try:
            with open(preset_path, 'r', encoding='utf-8') as f:
                new_config = json.load(f)
            
            print(f"Loading preset: {preset_name}")
            
            # 1. Update Effect
            effect_name = new_config.get("effect")
            if effect_name:
                self.next_effect = self.effect_registry.get_effect(effect_name)
                # Якщо ефект не знайдено, використовуємо порожній ефект замість ігнорування
                if not self.next_effect:
                    self.next_effect = self.effect_registry.get_effect("none")
                
                self.is_transitioning = True
                self.transition_alpha = 0.0
                
                # Apply background toggle if present
                show_bg = new_config.get("show_background", True)
                if self.next_effect:
                    self.next_effect.set_show_background(show_bg)

            # 2. Update FPS
            self.fps = new_config.get("fps", 22)
            self.frame_interval_ms = int(1000 / self.fps)
            if hasattr(self, 'timer'):
                self.timer.setInterval(self.frame_interval_ms)
            print(f"Preset loaded with FPS: {self.fps}")

            # 3. Update Background
            bg_conf = new_config.get("background")
            if bg_conf:
                self.bg_manager = BackgroundManager(bg_conf)

            # 4. Update Widgets
            widget_configs = new_config.get("widgets", [])
            # Спочатку очищуємо та видаляємо старі віджети
            for w in self.active_widgets:
                if hasattr(w, 'cleanup'):
                    w.cleanup()
            self.active_widgets = []
            for i, w_conf in enumerate(widget_configs):
                w_type = w_conf.get("type")
                widget = self.widget_registry.create_widget(w_type, w_conf)
                if widget:
                    if not hasattr(widget, 'id') or not widget.id:
                        widget.id = w_conf.get('id', f"widget_{i}")
                    self.active_widgets.append(widget)
            
            # 5. Update Playlist settings
            self.playlist = new_config.get("effects_playlist", [])
            self.playlist_interval = new_config.get("playlist_interval", 30000)
            self.current_playlist_idx = 0 # Скидаємо індекс
            
            if not hasattr(self, 'playlist_timer'):
                self.playlist_timer = QTimer(self)
                self.playlist_timer.timeout.connect(self._next_playlist_effect)
            
            self.playlist_timer.setInterval(self.playlist_interval)
            if self.playlist:
                self.playlist_timer.start()
            else:
                self.playlist_timer.stop()

            # 6. Update overall config
            self.config.update(new_config)
            
        except Exception as e:
            print(f"Error loading preset {preset_name}: {e}")

    def _next_playlist_effect(self):
        if not self.playlist or self.is_transitioning:
            return
            
        self.current_playlist_idx = (self.current_playlist_idx + 1) % len(self.playlist)
        next_effect_name = self.playlist[self.current_playlist_idx]
        self.next_effect = self.effect_registry.get_effect(next_effect_name)
        
        if self.next_effect != self.current_effect:
            self.is_transitioning = True
            self.transition_alpha = 0.0

    def closeEvent(self, event):
        # Очищуємо віджети
        for w in self.active_widgets:
            if hasattr(w, 'cleanup'):
                w.cleanup()
        
        # Очищуємо фоновий менеджер (важливо для відео)
        if hasattr(self, 'bg_manager') and self.bg_manager:
            self.bg_manager.cleanup()

        if hasattr(self, 'client') and self.client:
            self.client.close()
        super().closeEvent(event)

    def _tick(self):
        self.phase = (self.phase + 0.0035) % 1.0
        
        if self.is_transitioning:
            self.transition_alpha += 0.015 # Smooth transition speed
            if self.transition_alpha >= 1.0:
                self.transition_alpha = 1.0
                self.current_effect = self.next_effect
                self.next_effect = None
                self.is_transitioning = False
                
        self.update()

        self.frame_count_total += 1
        self.frame_count_second += 1
        now_ms = ctypes.windll.kernel32.GetTickCount64()
        if self._last_fps_print_ms == 0:
            self._last_fps_print_ms = now_ms
        elif now_ms - self._last_fps_print_ms >= 1000:
            print(f"FPS: {self.frame_count_second}, Total Frames: {self.frame_count_total}")
            self.frame_count_second = 0
            self._last_fps_print_ms = now_ms

    def paintGL(self):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            w, h = self.width(), self.height()

            # Render background
            self.bg_manager.draw(painter, w, h)

            # Render effects with cross-fade
            if self.is_transitioning and self.next_effect:
                # We need to render both effects and blend them
                # QPainter doesn't have a direct "blend two draws" easily without layers
                # but we can use opacity
                
                # 1. Draw current effect
                painter.setOpacity(1.0 - self.transition_alpha)
                if self.current_effect:
                    self.current_effect.draw(painter, w, h, self.phase)
                
                # 2. Draw next effect
                painter.setOpacity(self.transition_alpha)
                self.next_effect.draw(painter, w, h, self.phase)
                
                # Reset opacity for widgets
                painter.setOpacity(1.0)
            else:
                if self.current_effect:
                    self.current_effect.draw(painter, w, h, self.phase)

            # Render all active widgets
            for widget in self.active_widgets:
                widget.draw(painter, w, h, self.phase)
        finally:
            painter.end()

    def _check_visibility(self):
        my_hwnd = int(self.winId())
        occluded = is_occluded(my_hwnd, use_work_area=True, tolerance=4)
        if occluded:
            if self.timer.isActive():
                print("Desktop occluded: pause animation")
                self.timer.stop()
        else:
            if not self.timer.isActive():
                print("Desktop visible: resume animation")
                self.timer.start(self.frame_interval_ms)


def main():
    config = None
    
    # Try to load from --config argument
    for i, arg in enumerate(sys.argv):
        if arg == "--config" and i + 1 < len(sys.argv):
            config_path = sys.argv[i + 1]
            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    print(f"Loaded config from {config_path}")
                except Exception as e:
                    print(f"Error loading config: {e}")
        
        # Backward compatibility for --effect
        elif arg == "--effect" and i + 1 < len(sys.argv) and config is None:
            effect = sys.argv[i + 1].strip().lower()
            config = {
                "effect": effect,
                "widgets": [{"type": "clock", "anchor": "top-left", "x": 30, "y": 30}]
            }

    # If no config provided, try to load main.json from presets folder
    if config is None:
        default_preset = get_resource_path(os.path.join('presets', 'main.json'))
        if os.path.exists(default_preset):
            try:
                with open(default_preset, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                print(f"Loaded default preset: {default_preset}")
            except Exception as e:
                print(f"Error loading default preset: {e}")

    app = QApplication(sys.argv)
    wall = DynamicWallpaper(config=config)
    wall.show()

    attached = attach_to_workerw(int(wall.winId()))
    if not attached:
        print("[WARN] Не вдалося прив’язати до WorkerW. Показую у повноекранному режимі.")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()