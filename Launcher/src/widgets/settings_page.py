from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QComboBox, QLineEdit, QCheckBox, QFrame, QScrollArea)

class SettingsPage(QWidget):
    settings_changed = Signal()
    back_requested = Signal()
    edit_config_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SettingsPage")
        self.init_ui()

    def init_ui(self):
        # Main layout for the widget
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Header area (Title and Back button) - fixed at top
        header_widget = QWidget()
        header_widget.setFixedHeight(80)
        header_widget.setStyleSheet("background: rgba(0, 0, 0, 0.2); border-bottom: 1px solid rgba(255, 255, 255, 0.1);")
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(30, 0, 30, 0)

        title = QLabel("Налаштування")
        title.setObjectName("SettingsTitle")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: white;")
        header_layout.addWidget(title)
        header_layout.addStretch()
        
        main_layout.addWidget(header_widget)

        # Scroll Area for settings content
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("""
            QScrollArea { background: transparent; }
            QScrollBar:vertical {
                border: none;
                background: rgba(255, 255, 255, 0.05);
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: rgba(255, 255, 255, 0.2);
                border-radius: 4px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: rgba(255, 255, 255, 0.3);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)

        # Container for settings
        scroll_content = QWidget()
        scroll_content.setObjectName("SettingsScrollContent")
        scroll_content.setStyleSheet("background: transparent;")
        self.content_layout = QVBoxLayout(scroll_content)
        self.content_layout.setContentsMargins(30, 20, 30, 30)
        self.content_layout.setSpacing(15)

        # Window Title Settings
        title_group = self.create_group("📝 Заголовок вікна")
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Введіть назву лаунчера...")
        self.title_input.setFixedHeight(35)
        self.title_input.textChanged.connect(lambda: self.settings_changed.emit())
        title_group.layout().addWidget(self.title_input)
        self.content_layout.addWidget(title_group)

        # Theme Settings
        theme_group = self.create_group("🎨 Тема оформлення")
        self.theme_combo = QComboBox()
        self.theme_combo.setFixedHeight(35)
        self.theme_combo.currentIndexChanged.connect(lambda: self.settings_changed.emit())
        theme_group.layout().addWidget(self.theme_combo)
        self.content_layout.addWidget(theme_group)

        # Background Settings
        bg_group = self.create_group("🖼 Фонове зображення")
        
        self.show_bg_check = QCheckBox("Відображати фон")
        self.show_bg_check.setStyleSheet("QCheckBox { color: white; padding: 5px; }")
        self.show_bg_check.stateChanged.connect(lambda: self.settings_changed.emit())
        bg_group.layout().addWidget(self.show_bg_check)

        bg_path_layout = QHBoxLayout()
        self.bg_path_label = QLabel("Шлях: Не вибрано")
        self.bg_path_label.setStyleSheet("color: rgba(255, 255, 255, 0.5); font-size: 11px;")
        self.bg_path_label.setWordWrap(True)
        bg_path_layout.addWidget(self.bg_path_label, 1)
        
        btn_select_bg = QPushButton("Вибрати...")
        btn_select_bg.setFixedWidth(100)
        btn_select_bg.setFixedHeight(30)
        btn_select_bg.clicked.connect(self.select_bg)
        bg_path_layout.addWidget(btn_select_bg)
        
        bg_group.layout().addLayout(bg_path_layout)
        self.content_layout.addWidget(bg_group)

        # Tray Settings
        tray_group = self.create_group("📥 Системний трей")
        tray_icon_layout = QHBoxLayout()
        self.tray_icon_label = QLabel("Іконка трею: Не вибрано")
        self.tray_icon_label.setStyleSheet("color: rgba(255, 255, 255, 0.5); font-size: 11px;")
        self.tray_icon_label.setWordWrap(True)
        tray_icon_layout.addWidget(self.tray_icon_label, 1)
        
        btn_select_tray_icon = QPushButton("Вибрати...")
        btn_select_tray_icon.setFixedWidth(100)
        btn_select_tray_icon.setFixedHeight(30)
        btn_select_tray_icon.clicked.connect(self.select_tray_icon)
        tray_icon_layout.addWidget(btn_select_tray_icon)
        
        tray_group.layout().addLayout(tray_icon_layout)
        self.content_layout.addWidget(tray_group)

        # Tile Settings
        tile_group = self.create_group("🔳 Розмір плиток")
        self.tile_size_combo = QComboBox()
        self.tile_size_combo.setFixedHeight(35)
        self.tile_size_combo.addItems(["80", "100", "120", "140", "160"])
        self.tile_size_combo.setCurrentText("120")
        self.tile_size_combo.currentIndexChanged.connect(lambda: self.settings_changed.emit())
        tile_group.layout().addWidget(self.tile_size_combo)
        self.content_layout.addWidget(tile_group)

        # Advanced Settings
        advanced_group = self.create_group("🛠️ Розширені налаштування")
        btn_edit_json = QPushButton("Редагувати settings.json вручну")
        btn_edit_json.setFixedHeight(35)
        btn_edit_json.setObjectName("AdvancedButton")
        btn_edit_json.clicked.connect(lambda: self.edit_config_requested.emit())
        advanced_group.layout().addWidget(btn_edit_json)
        self.content_layout.addWidget(advanced_group)

        self.content_layout.addStretch()
        
        self.scroll.setWidget(scroll_content)
        main_layout.addWidget(self.scroll)

    def create_group(self, title_text):
        group = QFrame()
        group.setObjectName("SettingsGroup")
        group.setStyleSheet("""
            QFrame#SettingsGroup {
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
                padding: 12px;
            }
            QLabel#GroupTitle { 
                color: rgba(255, 255, 255, 0.9); 
                font-weight: bold; 
                font-size: 13px;
                margin-bottom: 5px;
            }
        """)
        group_layout = QVBoxLayout(group)
        group_layout.setContentsMargins(15, 12, 15, 15)
        group_layout.setSpacing(8)
        
        label = QLabel(title_text)
        label.setObjectName("GroupTitle")
        group_layout.addWidget(label)
        return group

    def select_bg(self):
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(self, "Виберіть фон", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if file_path:
            self.bg_path_label.setText(f"Шлях: {file_path}")
            self.settings_changed.emit()
            return file_path
        return None

    def select_tray_icon(self):
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(self, "Виберіть іконку трею", "", "Images (*.png *.jpg *.jpeg *.bmp *.ico)")
        if file_path:
            self.tray_icon_label.setText(f"Іконка: {file_path}")
            self.settings_changed.emit()
            return file_path
        return None
