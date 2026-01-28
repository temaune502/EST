from PySide6.QtCore import Qt, QMimeData, Signal, QPropertyAnimation, QEasingCurve, QRect, QThread, Slot
from PySide6.QtGui import QColor, QDrag, QPixmap
from PySide6.QtWidgets import QFrame, QVBoxLayout, QLabel, QApplication, QMenu, QGraphicsDropShadowEffect
import os, json, subprocess, sys

try:
    from src.fast import FastRuntime
    FAST_AVAILABLE = True
except ImportError:
    FAST_AVAILABLE = False

class NativeScriptThread(QThread):
    finished_signal = Signal(object)
    
    def __init__(self, path, args=None, launcher_window=None):
        super().__init__()
        self.path = path
        self.args = args.split() if args else []
        self.runtime = None
        self.launcher_window = launcher_window
        
    def run(self):
        if not FAST_AVAILABLE:
            self.finished_signal.emit("Fast DSL Runtime not available")
            return
            
        try:
            extra_builtins = {}
            if self.launcher_window:
                extra_builtins["launcher"] = self.launcher_window
            
            self.runtime = FastRuntime(script_args=self.args, extra_builtins=extra_builtins)
            # Add current directory to search paths
            self.runtime.add_search_path(os.getcwd())
            
            if self.path.endswith('.fastc'):
                from src.fast import Bytecode
                bytecode = Bytecode.load(self.path)
                self.runtime.run(bytecode)
            else:
                with open(self.path, 'r', encoding='utf-8') as f:
                    source = f.read()
                self.runtime.run(source)
            self.finished_signal.emit(None)
        except Exception as e:
            self.finished_signal.emit(str(e))

    def stop(self):
        if self.runtime:
            self.runtime.stop()
        # Wait for thread to finish naturally instead of terminate()
        self.quit()
        if not self.wait(2000): # Wait up to 2 seconds
            self.terminate() # Force terminate only if it doesn't stop
            self.wait()

class BackgroundProcessThread(QThread):
    finished_signal = Signal(object)
    
    def __init__(self, cmd, cwd=None):
        super().__init__()
        self.cmd = cmd
        self.cwd = cwd
        self.process = None
        
    def run(self):
        try:
            self.process = subprocess.Popen(
                self.cmd,
                cwd=self.cwd,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )
            self.process.wait()
            self.finished_signal.emit(None)
        except Exception as e:
            self.finished_signal.emit(str(e))

    def stop(self):
        if self.process:
            try:
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.process.pid)], 
                             creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
            except:
                pass
        self.terminate()

class TileWidget(QFrame):
    edit_requested = Signal(object) # Signal emitted when edit is requested (script)
    tile_edit_requested = Signal(object) # Signal emitted when tile parameters edit is requested
    config_edit_requested = Signal(object) # Signal emitted when config edit is requested
    delete_requested = Signal(object) # Signal emitted when delete is requested
    
    def __init__(self, name, color="#3498db", icon="🚀", config_path=None):
        super().__init__()
        self.name = name
        self.color = color
        self.icon_data = icon
        self.config_path = config_path
        self.current_pid = None
        self.worker_thread = None
        self.setObjectName("Tile")
        self.setFixedSize(120, 120)
        
        # Setup shadow effect for hover animation
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(15)
        self.shadow.setXOffset(0)
        self.shadow.setYOffset(4)
        self.shadow.setColor(QColor(0, 0, 0, 80))
        self.shadow.setEnabled(False)
        self.setGraphicsEffect(self.shadow)
        
        # Hover animation
        self.hover_anim = QPropertyAnimation(self.shadow, b"blurRadius")
        self.hover_anim.setDuration(200)
        self.hover_anim.setEasingCurve(QEasingCurve.OutQuad)

        self.init_ui()
        self.update_style()

    def enterEvent(self, event):
        self.shadow.setEnabled(True)
        self.hover_anim.setStartValue(15)
        self.hover_anim.setEndValue(25)
        self.hover_anim.start()
        
        # Move up slightly
        self.move(self.x(), self.y() - 4)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hover_anim.setStartValue(self.shadow.blurRadius())
        self.hover_anim.setEndValue(15)
        self.hover_anim.start()
        
        # Move back down
        self.move(self.x(), self.y() + 4)
        
        # We'll disable shadow after animation if needed, but keeping it enabled is fine
        super().leaveEvent(event)

    def set_size(self, size):
        self.setFixedSize(size, size)
        # Scale icon relative to tile size
        icon_size = int(size * 0.53) # ~64 for 120
        self.icon_label.setFixedSize(icon_size, icon_size)
        self.set_icon(self.icon_data)
        
    def get_config_data(self):
        if self.config_path and os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return {}

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(5)
        layout.setAlignment(Qt.AlignCenter)

        self.icon_label = QLabel()
        self.icon_label.setObjectName("TileIcon")
        self.icon_label.setFixedSize(64, 64)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.set_icon(self.icon_data)
        layout.addWidget(self.icon_label, 0, Qt.AlignCenter)

        self.name_label = QLabel(self.name)
        self.name_label.setObjectName("TileName")
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.setWordWrap(True)
        self.name_label.setStyleSheet("font-size: 12px; font-weight: bold;")
        layout.addWidget(self.name_label, 1, Qt.AlignCenter)
        
        # Status dot
        self.status_label = QLabel("●")
        self.status_label.setObjectName("StatusDot")
        self.status_label.setStyleSheet("color: transparent; font-size: 14px;")
        layout.addWidget(self.status_label, 0, Qt.AlignRight | Qt.AlignBottom)

    @Slot(str)
    def set_icon(self, icon_data):
        self.icon_data = icon_data
        icon_set = False
        icon_w = self.icon_label.width()
        icon_h = self.icon_label.height()
        
        if icon_data and os.path.exists(icon_data):
            pixmap = QPixmap(icon_data)
            if not pixmap.isNull():
                scaled_pixmap = pixmap.scaled(icon_w, icon_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.icon_label.setPixmap(scaled_pixmap)
                self.icon_label.setText("")
                icon_set = True

        if not icon_set:
            # Fallback to emoji or text
            self.icon_label.setPixmap(QPixmap())
            self.icon_label.setText(icon_data if icon_data else "🚀")
            # Scale font size relative to tile size
            font_size = int(self.height() * 0.26) # ~32 for 120
            self.icon_label.setStyleSheet(f"font-size: {font_size}px;")
            
        # Add tooltip with launch stats
        if self.config_path and os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    launches = data.get("launches", 0)
                    self.setToolTip(f"{self.name}\nЗапусків: {launches}")
            except:
                self.setToolTip(self.name)
        else:
            self.setToolTip(self.name)

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        
        is_running = self.check_status()
        
        run_action = menu.addAction("▶ Запустити")
        run_action.setEnabled(not is_running)
        run_action.triggered.connect(self.run_program)
        
        stop_action = menu.addAction("⏹ Зупинити")
        stop_action.setEnabled(is_running)
        stop_action.triggered.connect(self.stop_program)
        
        kill_tree_action = menu.addAction("🚫 Закрити всі процеси")
        kill_tree_action.setEnabled(is_running)
        kill_tree_action.triggered.connect(self.kill_process_tree)
        
        menu.addSeparator()
        
        edit_action = menu.addAction("✏ Редагувати скрипт")
        edit_action.triggered.connect(lambda: self.edit_requested.emit(self))
        
        edit_tile_action = menu.addAction("🖼 Редагувати плитку")
        edit_tile_action.triggered.connect(lambda: self.tile_edit_requested.emit(self))
        
        edit_config_action = menu.addAction("⚙ Редагувати конфіг (JSON)")
        edit_config_action.triggered.connect(lambda: self.config_edit_requested.emit(self))
        
        folder_action = menu.addAction("📁 Відкрити папку")
        folder_action.triggered.connect(self.open_folder)
        
        menu.exec(event.globalPos())

    def open_folder(self):
        if not self.config_path or not os.path.exists(self.config_path):
            return
            
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
            
        path = config.get("path")
        if path:
            folder = os.path.dirname(path)
            if os.path.exists(folder):
                os.startfile(folder)

    def mouseDoubleClickEvent(self, event):
        if self.check_status():
            self.stop_program()
        else:
            self.run_program()

    @Slot()
    def run_program(self):
        # If already running, don't start again
        if self.check_status():
            print(f"Program {self.name} is already running.")
            return

        if not self.config_path or not os.path.exists(self.config_path):
            return

        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        path = config.get("path")
        if not path:
            return

        args = config.get("args", "")
        workdir = config.get("workdir")
        run_native = config.get("run_native", False)
        is_background = config.get("background_worker", False)
        
        # Detect execution type
        is_file = os.path.exists(path)
        ext = os.path.splitext(path)[1].lower() if is_file else ""
        
        # Native execution for Fast DSL or Background Worker
        if (run_native or is_background) and (ext == ".fast" or ext == ".fastc"):
            if not FAST_AVAILABLE:
                print("Fast DSL Runtime not available")
                return
            
            # Use absolute path for native run
            abs_path = os.path.abspath(path)
            self.worker_thread = NativeScriptThread(abs_path, args, launcher_window=self.window())
            self.worker_thread.finished_signal.connect(self.on_worker_finished)
            self.worker_thread.start()
            
            # Update statistics
            config["launches"] = config.get("launches", 0) + 1
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)
            
            self.status_label.setStyleSheet("color: #2ecc71; font-size: 14px;")
            return

        # Regular process execution
        try:
            if is_file:
                if ext == ".bat":
                    cmd = f'"{path}" {args}'
                elif ext == ".ps1":
                    cmd = f'powershell -ExecutionPolicy Bypass -File "{path}" {args}'
                elif ext == ".fast" or ext == ".fastc":
                    cli_path = os.path.abspath(os.path.join(os.getcwd(), "Fast", "cli.py"))
                    cmd = f'"{sys.executable}" "{cli_path}" run "{path}" {args}'
                else: # .exe or other
                    cmd = f'"{path}" {args}'
            else:
                # Treat as a direct command
                cmd = path if not args else f"{path} {args}"

            if is_background:
                # Run in background thread to monitor
                self.worker_thread = BackgroundProcessThread(
                    cmd, 
                    cwd=workdir if workdir else (os.path.dirname(path) if is_file else None)
                )
                self.worker_thread.finished_signal.connect(self.on_worker_finished)
                self.worker_thread.start()
                
                # We don't have a PID immediately for QThread managed process in this simple way,
                # but the thread will stay alive.
            else:
                # Create process without keeping it attached
                process = subprocess.Popen(
                    cmd, 
                    cwd=workdir if workdir else (os.path.dirname(path) if is_file else None),
                    shell=True,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS if os.name == 'nt' else 0,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL
                )
                self.current_pid = process.pid
                self.save_to_temp()
            
            # Update statistics and tooltip
            config["launches"] = config.get("launches", 0) + 1
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)
            
            self.setToolTip(f"{self.name}\nЗапусків: {config['launches']}")
                
            self.status_label.setStyleSheet("color: #2ecc71; font-size: 14px;") # Green for running
        except Exception as e:
            print(f"Error starting program: {e}")

    def on_worker_finished(self, error):
        if error and error != "Execution interrupted":
            print(f"Worker error: {error}")
        
        # We don't set self.worker_thread = None here immediately 
        # because the thread might still be in its final stages of cleanup.
        # check_status() will handle it.
        self.status_label.setStyleSheet("color: transparent; font-size: 14px;")

    def save_to_temp(self):
        temp_path = os.path.join("config", "temp.json")
        temp_data = {}
        if os.path.exists(temp_path):
            try:
                with open(temp_path, 'r', encoding='utf-8') as f:
                    temp_data = json.load(f)
            except:
                pass
        
        if self.current_pid:
            temp_data[self.name] = {
                "pid": self.current_pid,
                "config_path": self.config_path
            }
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(temp_data, f, indent=4)

    def remove_from_temp(self):
        temp_path = os.path.join("config", "temp.json")
        if os.path.exists(temp_path):
            try:
                with open(temp_path, 'r', encoding='utf-8') as f:
                    temp_data = json.load(f)
                if self.name in temp_data:
                    del temp_data[self.name]
                    with open(temp_path, 'w', encoding='utf-8') as f:
                        json.dump(temp_data, f, indent=4)
            except:
                pass

    @Slot()
    def stop_program(self):
        if self.worker_thread:
            self.worker_thread.stop()
            # Wait a bit for it to actually stop before clearing
            if not self.worker_thread.isRunning():
                self.worker_thread = None
            self.status_label.setStyleSheet("color: transparent; font-size: 14px;")
            return

        if self.current_pid:
            try:
                # Use /T to kill the process tree because shell=True creates a cmd.exe wrapper
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.current_pid)], 
                             creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
            except:
                pass
            self.remove_from_temp()
            self.current_pid = None
            self.status_label.setStyleSheet("color: transparent; font-size: 14px;")

    def kill_process_tree(self):
        if self.worker_thread:
            self.worker_thread.stop()
            self.worker_thread = None
            self.status_label.setStyleSheet("color: transparent; font-size: 14px;")
            return

        if self.current_pid:
            try:
                # Kill process tree (/T flag)
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(self.current_pid)], 
                             creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
            except:
                pass
            self.remove_from_temp()
            self.current_pid = None
            self.status_label.setStyleSheet("color: transparent; font-size: 14px;")

    def check_status(self):
        # Called periodically from main window
        running = False
        
        # Check worker thread first
        if self.worker_thread:
            if self.worker_thread.isRunning():
                running = True
            else:
                # Thread finished, clean up
                self.worker_thread = None
        
        # Check if we have a PID and it's still running
        elif self.current_pid and self.is_pid_running(self.current_pid):
            running = True
        else:
            # If no local PID, check temp.json
            temp_path = os.path.join("config", "temp.json")
            if os.path.exists(temp_path):
                try:
                    with open(temp_path, 'r', encoding='utf-8') as f:
                        temp_data = json.load(f)
                    if self.name in temp_data:
                        pid = temp_data[self.name].get("pid")
                        if pid and self.is_pid_running(pid):
                            self.current_pid = pid
                            running = True
                        else:
                            self.remove_from_temp()
                except:
                    pass
        
        if running:
            self.status_label.setStyleSheet("color: #2ecc71; font-size: 14px;")
        else:
            self.status_label.setStyleSheet("color: transparent; font-size: 14px;")
        
        return running

    def is_pid_running(self, pid):
        import subprocess
        try:
            # For Windows
            output = subprocess.check_output(['tasklist', '/FI', f'PID eq {pid}'], creationflags=subprocess.CREATE_NO_WINDOW)
            return str(pid) in str(output)
        except:
            return False

    @Slot()
    def update_style(self, highlight=False):
        # We only set the background color here because it depends on the tile color
        # Other styles are handled by QSS
        self.setStyleSheet(f"""
            #Tile {{
                background-color: {self.get_rgba_color(self.color, 0.7)};
            }}
            #Tile:hover {{
                background-color: {self.get_rgba_color(self.color, 0.9)};
            }}
        """)

    def get_rgba_color(self, hex_color, alpha):
        color = QColor(hex_color)
        return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"

    def lighten_color(self, hex_color):
        color = QColor(hex_color)
        return color.lighter(110).name()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_start_pos = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.LeftButton):
            return
        if (event.position().toPoint() - self.drag_start_pos).manhattanLength() < QApplication.startDragDistance():
            return

        drag = QDrag(self)
        mime_data = QMimeData()
        mime_data.setData("application/x-tile-id", str(id(self)).encode())
        drag.setMimeData(mime_data)
        
        pixmap = self.grab()
        drag.setPixmap(pixmap)
        drag.setHotSpot(self.drag_start_pos)
        
        self.hide()
        if drag.exec(Qt.MoveAction) == Qt.IgnoreAction:
            self.show()
