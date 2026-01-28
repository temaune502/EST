import os, sys, ctypes
import json
from PySide6.QtCore import Qt, QPoint, QRect, QEvent, QTimer, QPropertyAnimation, QEasingCurve, QParallelAnimationGroup, Slot
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, 
                              QScrollArea, QComboBox, QFileDialog, QPushButton, QLineEdit, 
                              QSystemTrayIcon, QMenu, QStyle, QApplication, QGraphicsOpacityEffect)
from PySide6.QtGui import QIcon, QAction, QPixmap, QPalette, QBrush
from src.widgets.launcher_area import LauncherArea
from src.widgets.settings_page import SettingsPage
from src.widgets.add_program_dialog import AddProgramDialog
from src.widgets.editor import FastEditor

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PySide6 Launcher")
        self.resize(1000, 700)
        self.setMinimumSize(600, 400)
        
        self.bg_image = None
        self.bg_color = None
        
        self.central_widget = QWidget()
        self.central_widget.setObjectName("CentralWidget")
        self.setCentralWidget(self.central_widget)
        self.central_widget.installEventFilter(self)
        self.central_widget.setMouseTracking(True)
        
        self.layout = QVBoxLayout(self.central_widget)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        
        self.init_header()
        
        self.scroll = QScrollArea()
        self.scroll.installEventFilter(self)
        self.scroll.setMouseTracking(True)
        self.scroll.viewport().installEventFilter(self)
        self.scroll.viewport().setMouseTracking(True)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
            /* Стилізація смуги прокрутки */
            QScrollBar:vertical {
                border: none;
                background: rgba(0, 0, 0, 0.1);
                width: 10px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.2);
                min-height: 20px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(255, 255, 255, 0.3);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        
        self.launcher_area = LauncherArea()
        self.launcher_area.installEventFilter(self)
        self.launcher_area.setMouseTracking(True)
        self.scroll.setWidget(self.launcher_area)
        self.scroll.viewport().setStyleSheet("background: transparent;")
        
        self.layout.addWidget(self.scroll)

        # Settings Page
        self.settings_page = SettingsPage()
        self.settings_page.settings_changed.connect(self.apply_settings)
        self.settings_page.back_requested.connect(self.show_launcher)
        self.settings_page.edit_config_requested.connect(self.open_launcher_settings_editor)
        self.settings_page.hide()
        self.layout.addWidget(self.settings_page)
        
        # Editors tracking
        self.editors = []
        
        # Load settings (includes theme)
        self.load_settings()
        self.init_tray()
        
        # Initial tiles
        self.load_programs()
        
        # Process monitor timer
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.check_programs_status)
        self.status_timer.start(5000) # Check every 5 seconds

    def check_programs_status(self):
        for tile in self.launcher_area.tiles:
            tile.check_status()

    def init_header(self):
        self.header = QFrame()
        self.header.setFixedHeight(50) # Reduced from 60
        self.header.setObjectName("Header")
        self.header.installEventFilter(self)
        self.header.setMouseTracking(True)
        
        # Header with buttons
        header_layout = QHBoxLayout(self.header)
        header_layout.setContentsMargins(15, 0, 15, 0)

        # Settings Button (Left)
        self.btn_settings = QPushButton("⚙")
        self.btn_settings.setObjectName("WindowControlButton")
        self.btn_settings.setFixedSize(30, 30)
        self.btn_settings.setToolTip("Налаштування")
        self.btn_settings.clicked.connect(self.toggle_settings)
        header_layout.addWidget(self.btn_settings)

        self.title_label = QLabel("EST Launcher")
        self.title_label.setObjectName("HeaderTitle")
        header_layout.addWidget(self.title_label)

        # Search Bar
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Пошук програм...")
        self.search_input.setObjectName("SearchInput")
        self.search_input.setFixedWidth(200)
        self.search_input.textChanged.connect(self.on_search_changed)
        header_layout.addWidget(self.search_input)

        # Add Program Button
        self.btn_add_program = QPushButton("➕")
        self.btn_add_program.setObjectName("WindowControlButton")
        self.btn_add_program.setFixedSize(30, 30)
        self.btn_add_program.setToolTip("Додати програму")
        self.btn_add_program.clicked.connect(self.add_program)
        header_layout.addWidget(self.btn_add_program)

        # Editor Button
        self.btn_open_editor = QPushButton("📝")
        self.btn_open_editor.setObjectName("WindowControlButton")
        self.btn_open_editor.setFixedSize(30, 30)
        self.btn_open_editor.setToolTip("Відкрити редактор")
        self.btn_open_editor.clicked.connect(lambda: self.open_editor(None))
        header_layout.addWidget(self.btn_open_editor)
        
        header_layout.addStretch()
        
        self.layout.addWidget(self.header)

    def eventFilter(self, obj, event):
        return super().eventFilter(obj, event)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            if self.search_input.text():
                self.search_input.clear()
            elif self.settings_page.isVisible():
                self.show_launcher()
            else:
                self.hide()
        elif event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
            if self.search_input.hasFocus() and self.search_input.text():
                # Launch the first visible tile
                visible_tiles = [t for t in self.launcher_area.tiles if t.isVisible()]
                if visible_tiles:
                    visible_tiles[0].run_program()
        elif not self.search_input.hasFocus() and event.text().isprintable() and len(event.text()) == 1:
            # If user starts typing while window is focused but search isn't
            self.search_input.setFocus()
            self.search_input.setText(self.search_input.text() + event.text())
        super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_background()

    def update_background(self):
        if self.bg_image:
            pixmap = QPixmap(self.bg_image)
            if not pixmap.isNull():
                scaled_pixmap = pixmap.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                palette = self.central_widget.palette()
                palette.setBrush(QPalette.Window, QBrush(scaled_pixmap))
                self.central_widget.setPalette(palette)
                self.central_widget.setAutoFillBackground(True)
        elif self.bg_color:
            self.central_widget.setAutoFillBackground(False)
            self.central_widget.setStyleSheet(f"#CentralWidget {{ background-color: {self.bg_color}; }}")
        else:
            self.central_widget.setPalette(QPalette())
            self.central_widget.setAutoFillBackground(False)
            self.central_widget.setStyleSheet("#CentralWidget { background-color: transparent; }")

    def apply_dark_title_bar(self, dark):
        if sys.platform != "win32":
            return
            
        try:
            hwnd = self.winId().__int__()
            DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 
                DWMWA_USE_IMMERSIVE_DARK_MODE, 
                ctypes.byref(ctypes.c_int(1 if dark else 0)), 
                ctypes.sizeof(ctypes.c_int)
            )
        except Exception as e:
            print(f"Failed to set dark title bar: {e}")

    def load_settings(self):
        import os, json
        
        # Populate themes in settings page
        themes_dir = os.path.join("config", "themes")
        available_themes = []
        if os.path.exists(themes_dir):
            for f in os.listdir(themes_dir):
                if f.endswith(".qss"):
                    available_themes.append(f[:-4])
        
        if not available_themes:
            available_themes = ["dark"]
            
        self.settings_page.theme_combo.blockSignals(True)
        self.settings_page.theme_combo.clear()
        self.settings_page.theme_combo.addItems(available_themes)
        self.settings_page.theme_combo.blockSignals(False)

        settings_path = os.path.join("config", "settings.json")
        if os.path.exists(settings_path):
            try:
                with open(settings_path, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                    theme = settings.get("theme", "dark")
                    bg_image = settings.get("bg_image", None)
                    show_bg = settings.get("show_bg", True)
                    window_title = settings.get("window_title", "EST Launcher")
                    
                    # Update settings page UI
                    self.settings_page.theme_combo.blockSignals(True)
                    if theme in available_themes:
                        self.settings_page.theme_combo.setCurrentIndex(available_themes.index(theme))
                    self.settings_page.theme_combo.blockSignals(False)
                    
                    self.settings_page.show_bg_check.blockSignals(True)
                    self.settings_page.show_bg_check.setChecked(show_bg)
                    self.settings_page.show_bg_check.blockSignals(False)
                    
                    self.settings_page.title_input.blockSignals(True)
                    self.settings_page.title_input.setText(window_title)
                    self.settings_page.title_input.blockSignals(False)
                    
                    tile_size = settings.get("tile_size", 120)
                    self.settings_page.tile_size_combo.setCurrentText(str(tile_size))
                    if hasattr(self, 'launcher_area'):
                        self.launcher_area.set_tile_size(tile_size)
                    
                    tray_icon_path = settings.get("tray_icon")
                    if tray_icon_path and os.path.exists(tray_icon_path):
                        self.settings_page.tray_icon_label.setText(f"Іконка: {tray_icon_path}")
                        if hasattr(self, 'tray_icon'):
                            self.tray_icon.setIcon(QIcon(tray_icon_path))
                    else:
                        # Fallback to default if not set or not exists
                        default_icon = os.path.join("assets", "icon.png")
                        if os.path.exists(default_icon) and hasattr(self, 'tray_icon'):
                            self.tray_icon.setIcon(QIcon(default_icon))
                    
                    if bg_image:
                        self.settings_page.bg_path_label.setText(f"Шлях: {bg_image}")

                    # Apply settings
                    self.load_theme(theme)
                    self.title_label.setText(window_title)
                    
                    if show_bg and bg_image:
                        self.bg_image = bg_image
                        self.update_background()
                    else:
                        self.bg_image = None
                        self.update_background()
            except Exception as e:
                print(f"Error loading settings: {e}")
                self.load_theme("dark")
        else:
            self.load_theme("dark")

    def save_settings(self):
        import os, json
        settings = {
            "theme": self.settings_page.theme_combo.currentText(),
            "bg_image": self.settings_page.bg_path_label.text().replace("Шлях: ", ""),
            "show_bg": self.settings_page.show_bg_check.isChecked(),
            "window_title": self.settings_page.title_input.text(),
            "tray_icon": self.settings_page.tray_icon_label.text().replace("Іконка: ", ""),
            "tile_size": int(self.settings_page.tile_size_combo.currentText())
        }
        if settings["bg_image"] == "Не вибрано":
            settings["bg_image"] = None
        if settings.get("tray_icon") == "Не вибрано":
            settings["tray_icon"] = None
            
        settings_path = os.path.join("config", "settings.json")
        try:
            with open(settings_path, "w", encoding="utf-8") as f:
                json.dump(settings, f, indent=4)
        except Exception as e:
            print(f"Error saving settings: {e}")

    def apply_settings(self):
        theme = self.settings_page.theme_combo.currentText()
        window_title = self.settings_page.title_input.text()
        show_bg = self.settings_page.show_bg_check.isChecked()
        bg_image = self.settings_page.bg_path_label.text().replace("Шлях: ", "")
        if bg_image == "Не вибрано":
            bg_image = None

        self.load_theme(theme)
        self.setWindowTitle(window_title)
        self.title_label.setText(window_title)

        # Update Tray Icon
        tray_icon_text = self.settings_page.tray_icon_label.text()
        if "Іконка: " in tray_icon_text:
            path = tray_icon_text.replace("Іконка: ", "")
            if os.path.exists(path):
                self.tray_icon.setIcon(QIcon(path))
        
        # Tile Size
        tile_size = int(self.settings_page.tile_size_combo.currentText())
        self.launcher_area.set_tile_size(tile_size)

        if show_bg and bg_image:
            self.bg_image = bg_image
        else:
            self.bg_image = None
        
        self.update_background()
        self.save_settings()

    def toggle_settings(self):
        if self.settings_page.isVisible():
            self.show_launcher()
        else:
            self.show_settings()

    def show_settings(self):
        if self.settings_page.isVisible():
            self.show_launcher()
            return

        # 1. Clean up ANY existing effects immediately
        self.cleanup_effects(self.scroll, self.settings_page)
        
        # 2. Instant switch
        self.scroll.hide()
        self.settings_page.show()
        self.btn_settings.setText("🏠")

    def show_launcher(self):
        if not self.settings_page.isVisible():
            return

        # 1. Clean up ANY existing effects immediately
        self.cleanup_effects(self.scroll, self.settings_page)
        
        # 2. Instant switch
        self.settings_page.hide()
        self.scroll.show()
        self.btn_settings.setText("⚙️")

    def cleanup_effects(self, *widgets):
        for w in widgets:
            w.setGraphicsEffect(None)

    def add_program(self):
        dialog = AddProgramDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            self.add_program_from_data(data)

    @Slot(dict)
    def add_program_from_data(self, data):
        import json, os
        
        # Переконуємось, що ім'я не порожнє
        name = data.get("name", "Unknown Program")
        if not name or name == ".":
            # Спробуємо взяти ім'я з шляху до файлу, якщо основне ім'я некоректне
            path = data.get("path", "")
            if path:
                name = os.path.basename(path).replace(".exe", "").replace(".EXE", "")
            else:
                name = "Unnamed Program"
        
        data["name"] = name
        
        # Переконуємось, що директорія існує
        programs_dir = os.path.abspath(os.path.join(os.getcwd(), "config", "programs"))
        if not os.path.exists(programs_dir):
            os.makedirs(programs_dir)
            
        # Формуємо безпечне ім'я файлу
        # Дозволяємо кирилицю та інші символи, але видаляємо небезпечні для файлової системи
        import re
        safe_name = re.sub(r'[<>:"/\\|?*]', '', name).strip()
        if not safe_name:
            safe_name = "program"
            
        filename = safe_name.lower().replace(" ", "_") + ".json"
        config_path = os.path.join(programs_dir, filename)
        
        # Забезпечуємо унікальність імені файлу
        counter = 1
        base_filename = safe_name.lower().replace(" ", "_")
        while os.path.exists(config_path):
            config_path = os.path.join(programs_dir, f"{base_filename}_{counter}.json")
            counter += 1
        
        # Зберігаємо JSON
        try:
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
            print(f"DEBUG: Program '{name}' saved to {config_path}")
        except Exception as e:
            print(f"ERROR: Failed to save program '{name}': {e}")
            return
        
        # Додаємо плитку в інтерфейс
        tile = self.launcher_area.add_tile(
            data["name"], 
            data["color"], 
            data["icon"], 
            config_path
        )
        tile.edit_requested.connect(self.open_script_editor)
        tile.tile_edit_requested.connect(self.open_tile_parameters_editor)
        tile.config_edit_requested.connect(self.open_config_editor)
        
        # Автозапуск, якщо це фоновий воркер
        if data.get("background_worker", False):
            QTimer.singleShot(500, tile.run_program)

    def load_programs(self):
        # Clear existing tiles
        for tile in self.launcher_area.tiles:
            tile.setParent(None)
        self.launcher_area.tiles = []
        
        programs_dir = os.path.join("config", "programs")
        if not os.path.exists(programs_dir):
            os.makedirs(programs_dir)
            
        for f in os.listdir(programs_dir):
            if f.endswith(".json"):
                path = os.path.join(programs_dir, f)
                with open(path, "r", encoding="utf-8") as file:
                    data = json.load(file)
                    tile = self.launcher_area.add_tile(
                        data.get("name", "Unnamed"),
                        data.get("color", "#3498db"),
                        data.get("icon", "🚀"),
                        path
                    )
                    tile.edit_requested.connect(self.open_script_editor)
                    tile.tile_edit_requested.connect(self.open_tile_parameters_editor)
                    tile.config_edit_requested.connect(self.open_config_editor)
                    
                    # Auto-start background workers
                    if data.get("background_worker", False):
                        QTimer.singleShot(500, tile.run_program)

    def open_script_editor(self, tile):
        # Open script directly in editor
        data = tile.get_config_data()
        path = data.get("path")
        if path and os.path.exists(path):
            self.open_editor(path)
        else:
            # If path doesn't exist or not set, maybe open tile parameters instead?
            # Or just show a message. For now, let's just try to open it.
            pass

    def open_tile_parameters_editor(self, tile):
        dialog = AddProgramDialog(self, edit_data=tile.get_config_data())
        if dialog.exec():
            if dialog.delete_requested:
                self.delete_program(tile)
                return
            
            # Save updated data
            data = dialog.get_data()
            with open(tile.config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
            
            # Update tile UI
            tile.name = data["name"]
            tile.color = data["color"]
            tile.icon_data = data["icon"]
            tile.name_label.setText(tile.name)
            tile.set_icon(tile.icon_data)
            tile.update_style()

    def delete_program(self, tile):
        if os.path.exists(tile.config_path):
            os.remove(tile.config_path)
        tile.setParent(None)
        self.launcher_area.tiles.remove(tile)
        self.launcher_area.update_layout()

    def open_config_editor(self, tile):
        if os.path.exists(tile.config_path):
            self.open_editor(tile.config_path)

    def open_launcher_settings_editor(self):
        settings_path = os.path.join("config", "settings.json")
        if os.path.exists(settings_path):
            self.open_editor(settings_path)

    def open_editor(self, file_path):
        # Check if editor for this file is already open
        for editor in self.editors:
            if editor.file_path == file_path:
                editor.activateWindow()
                editor.raise_()
                return editor
        
        # Create new editor window
        editor = FastEditor(file_path, parent=None) # No parent so it's a top-level window
        editor.show()
        self.editors.append(editor)
        
        # Clean up when closed
        editor.destroyed.connect(lambda: self.editors.remove(editor) if editor in self.editors else None)
        
        return editor

    @Slot(str)
    def load_theme(self, theme_name):
        qss_path = os.path.join("config", "themes", f"{theme_name}.qss")
        if os.path.exists(qss_path):
            with open(qss_path, "r", encoding="utf-8") as f:
                self.setStyleSheet(f.read())
        
        # Apply dark title bar if not a light theme
        is_dark = "light" not in theme_name.lower()
        self.apply_dark_title_bar(is_dark)
        
        self.save_settings()

    def change_theme(self, index):
        theme_name = self.theme_combo.currentText()
        self.load_theme(theme_name)

    def select_background(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Виберіть фон", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if file_path:
            self.launcher_area.set_background_image(file_path)
            self.save_settings()

    def on_search_changed(self, text):
        if hasattr(self, 'launcher_area'):
            self.launcher_area.filter_tiles(text)

    def init_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        
        # Apply icon from settings right away
        settings_path = os.path.join("config", "settings.json")
        if os.path.exists(settings_path):
            try:
                with open(settings_path, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                    tray_icon_path = settings.get("tray_icon")
                    if tray_icon_path and os.path.exists(tray_icon_path):
                        self.tray_icon.setIcon(QIcon(tray_icon_path))
                    else:
                        icon = QIcon("assets/icon.png") if os.path.exists("assets/icon.png") else self.style().standardIcon(QStyle.SP_ComputerIcon)
                        self.tray_icon.setIcon(icon)
            except:
                icon = QIcon("assets/icon.png") if os.path.exists("assets/icon.png") else self.style().standardIcon(QStyle.SP_ComputerIcon)
                self.tray_icon.setIcon(icon)
        else:
            icon = QIcon("assets/icon.png") if os.path.exists("assets/icon.png") else self.style().standardIcon(QStyle.SP_ComputerIcon)
            self.tray_icon.setIcon(icon)
        
        tray_menu = QMenu()
        show_action = QAction("Розгорнути", self)
        show_action.triggered.connect(self.show_window)
        
        quit_action = QAction("Вихід", self)
        quit_action.triggered.connect(QApplication.instance().quit)
        
        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()

    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            if self.isVisible():
                self.hide()
            else:
                self.show_window()

    def show_window(self):
        # 1. Restore the state correctly
        if hasattr(self, 'was_maximized_before_hide') and self.was_maximized_before_hide:
            self.showMaximized()
        else:
            self.setWindowState(Qt.WindowNoState)
            self.showNormal()
            # Force normal size if it was lost
            if self.width() >= QApplication.primaryScreen().availableGeometry().width():
                self.resize(1000, 700)
        
        # 2. Bring to front
        self.activateWindow()
        self.raise_()
        
        # 3. Refresh UI
        self.update_background()
        
        # 4. Final geometry sync
        QApplication.processEvents()
        
        # 5. QoL: Focus search input
        self.search_input.setFocus()
        self.search_input.selectAll()

    def closeEvent(self, event):
        if self.tray_icon.isVisible():
            # Save if window was maximized before hiding
            self.was_maximized_before_hide = self.isMaximized()
            self.hide()
            event.ignore()

    def update_controls_style(self, is_dark=True):
        pass # Styles are now handled by QSS
