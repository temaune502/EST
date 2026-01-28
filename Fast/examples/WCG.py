
import sys
import os
import json
import socket
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QListWidget, 
                             QGroupBox, QFrame, QScrollArea)
from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtGui import QColor, QFont, QIcon, QPalette

from client import UDPClient
from effects import EffectRegistry

class ModernButton(QPushButton):
    def __init__(self, text, color="#3498db"):
        super().__init__(text)
        self.color = color
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.color};
                color: white;
                border-radius: 0px;
                padding: 6px;
                font-size: 12px;
                font-weight: bold;
                border: 1px solid rgba(255,255,255,0.1);
            }}
            QPushButton:hover {{
                background-color: {self._darken(self.color)};
                border: 1px solid rgba(255,255,255,0.3);
            }}
            QPushButton:pressed {{
                background-color: {self._darken(self.color, 40)};
            }}
        """)

    def _darken(self, hex_color, amount=20):
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        darkened = tuple(max(0, c - amount) for c in rgb)
        return '#%02x%02x%02x' % darkened

class WallpaperController(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HWE Control Center")
        self.resize(320, 550)
        self.setMinimumSize(300, 450)

        # UDP Client setup
        self.client = UDPClient( name="ADMIN.GUI_Controller")

        self.effect_registry = EffectRegistry()
        self.presets = self._get_presets_list()

        self._init_ui()
        
        # Connection status timer
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self._update_status)
        self.status_timer.start(1000)

    def _get_presets_list(self):
        presets = []
        preset_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets")
        if os.path.exists(preset_dir):
            for file in os.listdir(preset_dir):
                if file.endswith(".json"):
                    presets.append(file.replace(".json", ""))
        return presets

    def _init_ui(self):
        # Dark Theme Palette
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(25, 25, 28))
        palette.setColor(QPalette.WindowText, Qt.white)
        self.setPalette(palette)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)

        # Header
        header = QLabel("HWE CONTROL")
        header.setFont(QFont("Segoe UI", 14, QFont.Bold))
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)

        # Connection Status
        self.status_label = QLabel("STATUS: CONNECTING")
        self.status_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self.status_label.setStyleSheet("color: #f1c40f;")
        self.status_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(self.status_label)

        # Scroll Area for content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setSpacing(12)

        # 1. Effects Group
        fx_group = QGroupBox("EFFECTS")
        fx_group.setStyleSheet("""
            QGroupBox { 
                color: #888; 
                font-size: 10px;
                font-weight: bold; 
                border: 1px solid #333; 
                margin-top: 10px; 
                padding-top: 10px; 
                border-radius: 0px;
            }
        """)
        fx_layout = QVBoxLayout()
        
        self.fx_list = QListWidget()
        self.fx_list.setStyleSheet("""
            QListWidget { 
                background-color: #1e1e21; 
                border: 1px solid #333;
                border-radius: 0px; 
                color: #ccc; 
                font-size: 11px;
            }
            QListWidget::item { padding: 6px; border-bottom: 1px solid #282828; }
            QListWidget::item:selected { background-color: #3498db; color: white; }
        """)
        
        effects = sorted(self.effect_registry.effects.keys())
        self.fx_list.addItems(effects)
        self.fx_list.itemDoubleClicked.connect(self._on_effect_clicked)
        
        fx_layout.addWidget(self.fx_list)
        btn_switch = ModernButton("APPLY EFFECT", "#2980b9")
        btn_switch.clicked.connect(self._on_effect_clicked)
        fx_layout.addWidget(btn_switch)
        
        fx_group.setLayout(fx_layout)
        scroll_layout.addWidget(fx_group)

        # 2. Presets Group
        preset_group = QGroupBox("PRESETS")
        preset_group.setStyleSheet(fx_group.styleSheet())
        preset_layout = QVBoxLayout()
        
        self.preset_list = QListWidget()
        self.preset_list.setStyleSheet(self.fx_list.styleSheet())
        self.preset_list.addItems(self.presets)
        self.preset_list.itemDoubleClicked.connect(self._on_preset_clicked)
        
        preset_layout.addWidget(self.preset_list)
        btn_load = ModernButton("LOAD THEME", "#27ae60")
        btn_load.clicked.connect(self._on_preset_clicked)
        preset_layout.addWidget(btn_load)
        
        preset_group.setLayout(preset_layout)
        scroll_layout.addWidget(preset_group)

        # 3. Quick Actions
        actions_group = QGroupBox("ACTIONS")
        actions_group.setStyleSheet(fx_group.styleSheet())
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(5)
        
        btn_bg_toggle = ModernButton("TOGGLE BG", "#8e44ad")
        btn_bg_toggle.clicked.connect(self._toggle_background)
        actions_layout.addWidget(btn_bg_toggle)
        
        btn_restart = ModernButton("RESET", "#e67e22")
        btn_restart.clicked.connect(self._restart_render)
        actions_layout.addWidget(btn_restart)
        
        actions_group.setLayout(actions_layout)
        scroll_layout.addWidget(actions_group)

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll)

        # Footer
        footer = QLabel("temaune")
        footer.setStyleSheet("color: #7f8c8d; font-size: 10px;")
        footer.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(footer)

    def _update_status(self):
        if self.client and self.client.connected:
            self.status_label.setText("Status: Connected to Server")
            self.status_label.setStyleSheet("color: #2ecc71; font-weight: bold;")
        else:
            self.status_label.setText("Status: Disconnected / No Server")
            self.status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")

    def _on_effect_clicked(self, item=None):
        effect_name = self.fx_list.currentItem().text() if self.fx_list.currentItem() else None
        if effect_name:
            self.client.send("WALLPAPER.*", {"cmd": "switch_effect", "name": effect_name})
            print(f"Sent: switch_effect -> {effect_name}")

    def _on_preset_clicked(self, item=None):
        preset_name = self.preset_list.currentItem().text() if self.preset_list.currentItem() else None
        if preset_name:
            self.client.send("WALLPAPER.*", {"cmd": "load_preset", "name": preset_name})
            print(f"Sent: load_preset -> {preset_name}")

    def _toggle_background(self):
        # We don't track state locally, just send a toggle (this is a simplified logic)
        # For a real app, we might want to get the current state from the engine
        # Here we just flip it blindly or send a toggle command if the engine supports it.
        # Looking at control_walpaper.md, it supports 'set_show_background' with explicit bool.
        # For simplicity, we'll just send 'false' then 'true' alternatively in a real scenario,
        # but here we'll just use a local toggle.
        if not hasattr(self, '_bg_state'): self._bg_state = True
        self._bg_state = not self._bg_state
        self.client.send("WALLPAPER.*", {"cmd": "set_show_background", "show": self._bg_state})
        print(f"Sent: set_show_background -> {self._bg_state}")

    def _restart_render(self):
        self.client.send("WALLPAPER.*", {"cmd": "restart_render"})
        print("Sent: restart_render")

    def closeEvent(self, event):
        if self.client:
            self.client.running = False
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = WallpaperController()
    window.show()
    sys.exit(app.exec())
