import os
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QPushButton, QFileDialog, QColorDialog, QCheckBox, QComboBox)
from PySide6.QtGui import QColor

class AddProgramDialog(QDialog):
    def __init__(self, parent=None, edit_data=None):
        super().__init__(parent)
        self.setWindowTitle("Додати елемент" if not edit_data else "Редагувати елемент")
        self.setFixedWidth(450)
        self.result_data = None
        self.edit_data = edit_data
        self.delete_requested = False
        self.init_ui()
        if edit_data:
            self.load_edit_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        # Type Selection
        layout.addWidget(QLabel("Тип елемента:"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(["Програма (.exe, .bat, ...)", "Fast DSL Скрипт (.fast)"])
        self.type_combo.currentIndexChanged.connect(self.on_type_changed)
        layout.addWidget(self.type_combo)

        # Name
        layout.addWidget(QLabel("Назва:"))
        self.name_input = QLineEdit()
        layout.addWidget(self.name_input)

        # Path
        self.path_label = QLabel("Шлях до файлу:")
        layout.addWidget(self.path_label)
        path_layout = QHBoxLayout()
        self.path_input = QLineEdit()
        path_layout.addWidget(self.path_input)
        btn_browse_path = QPushButton("Обзор...")
        btn_browse_path.clicked.connect(self.browse_path)
        path_layout.addWidget(btn_browse_path)
        layout.addLayout(path_layout)

        # Working Dir
        self.workdir_label = QLabel("Робоча папка:")
        layout.addWidget(self.workdir_label)
        workdir_layout = QHBoxLayout()
        self.workdir_input = QLineEdit()
        workdir_layout.addWidget(self.workdir_input)
        btn_browse_workdir = QPushButton("Обзор...")
        btn_browse_workdir.clicked.connect(self.browse_workdir)
        workdir_layout.addWidget(btn_browse_workdir)
        layout.addLayout(workdir_layout)

        # Arguments
        self.args_label = QLabel("Аргументи:")
        layout.addWidget(self.args_label)
        self.args_input = QLineEdit()
        layout.addWidget(self.args_input)

        # Background Worker Option
        self.background_check = QCheckBox("Фоновий воркер")
        self.background_check.setToolTip("Запускати в окремому фоновому потоці. Лаунчер буде відстежувати його стан.")
        layout.addWidget(self.background_check)

        # Hidden Option
        self.hidden_check = QCheckBox("Приховати з лаунчера")
        self.hidden_check.setToolTip("Програма не буде відображатися в головному вікні, але її можна буде запустити через пошук або скрипти.")
        layout.addWidget(self.hidden_check)

        # Fast DSL Native Option
        self.native_check = QCheckBox("Нативний запуск (в процесі лаунчера)")
        self.native_check.setToolTip("Виконувати скрипт безпосередньо в лаунчері. Швидше, але помилки скрипта можуть вплинути на лаунчер.")
        self.native_check.setChecked(True)
        self.native_check.hide() 
        layout.addWidget(self.native_check)

        # Icon and Color
        icon_color_layout = QHBoxLayout()
        
        v_icon = QVBoxLayout()
        v_icon.addWidget(QLabel("Іконка (Emoji або шлях):"))
        icon_input_layout = QHBoxLayout()
        self.icon_input = QLineEdit("🚀")
        icon_input_layout.addWidget(self.icon_input)
        btn_browse_icon = QPushButton("...")
        btn_browse_icon.setFixedWidth(30)
        btn_browse_icon.clicked.connect(self.browse_icon)
        icon_input_layout.addWidget(btn_browse_icon)
        v_icon.addLayout(icon_input_layout)
        icon_color_layout.addLayout(v_icon)

        v_color = QVBoxLayout()
        v_color.addWidget(QLabel("Колір плитки:"))
        self.color_btn = QPushButton()
        self.selected_color = "#3498db"
        self.color_btn.setStyleSheet(f"background-color: {self.selected_color}; height: 25px;")
        self.color_btn.clicked.connect(self.choose_color)
        v_color.addWidget(self.color_btn)
        icon_color_layout.addLayout(v_color)

        layout.addLayout(icon_color_layout)

        # Buttons
        btns_layout = QHBoxLayout()
        
        if self.edit_data:
            btn_delete = QPushButton("Видалити")
            btn_delete.clicked.connect(self.on_delete)
            btn_delete.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; padding: 10px;")
            btns_layout.addWidget(btn_delete)
            btns_layout.addStretch()

        btn_save = QPushButton("Зберегти")
        btn_save.clicked.connect(self.accept)
        btn_save.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold; padding: 10px;")
        
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.clicked.connect(self.reject)
        btn_cancel.setStyleSheet("padding: 10px;")
        
        btns_layout.addWidget(btn_cancel)
        btns_layout.addWidget(btn_save)
        layout.addLayout(btns_layout)

    def on_type_changed(self, index):
        is_fast = index == 1
        self.native_check.setVisible(is_fast)
        if is_fast:
            self.path_label.setText("Шлях до .fast файлу:")
            self.icon_input.setText("📜")
            self.selected_color = "#f1c40f" # Yellow for scripts
        else:
            self.path_label.setText("Шлях до .exe / .bat файлу:")
            self.icon_input.setText("🚀")
            self.selected_color = "#3498db" # Blue for programs
            
        self.color_btn.setStyleSheet(f"background-color: {self.selected_color}; height: 25px;")

    def browse_path(self):
        is_fast = self.type_combo.currentIndex() == 1
        filter = "Fast Scripts (*.fast *.fastc)" if is_fast else "Executables (*.exe *.bat *.cmd *.ps1 *.lnk);;All Files (*.*)"
        file_path, _ = QFileDialog.getOpenFileName(self, "Виберіть файл", "", filter)
        if file_path:
            self.path_input.setText(file_path)
            if not self.name_input.text():
                self.name_input.setText(os.path.basename(file_path).rsplit('.', 1)[0])
            if not self.workdir_input.text():
                self.workdir_input.setText(os.path.dirname(file_path))

    def browse_workdir(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Виберіть робочу папку")
        if dir_path:
            self.workdir_input.setText(dir_path)

    def browse_icon(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Виберіть іконку", "", "Images (*.png *.jpg *.jpeg *.ico *.svg);;All Files (*.*)")
        if file_path:
            self.icon_input.setText(file_path)

    def choose_color(self):
        color = QColorDialog.getColor(QColor(self.selected_color), self)
        if color.isValid():
            self.selected_color = color.name()
            self.color_btn.setStyleSheet(f"background-color: {self.selected_color}; height: 25px;")

    def load_edit_data(self):
        data = self.edit_data
        self.name_input.setText(data.get("name", ""))
        self.path_input.setText(data.get("path", ""))
        self.workdir_input.setText(data.get("workdir", ""))
        self.args_input.setText(data.get("args", ""))
        self.icon_input.setText(data.get("icon", "🚀"))
        self.selected_color = data.get("color", "#3498db")
        self.color_btn.setStyleSheet(f"background-color: {self.selected_color}; height: 25px;")
        
        is_native = data.get("run_native", False)
        self.native_check.setChecked(is_native)
        
        self.background_check.setChecked(data.get("background_worker", False))
        self.hidden_check.setChecked(data.get("hidden", False))
        
        # Determine type based on extension or native flag
        path = data.get("path", "").lower()
        if path.endswith(".fast") or path.endswith(".fastc") or is_native:
            self.type_combo.setCurrentIndex(1)
        else:
            self.type_combo.setCurrentIndex(0)

    def on_delete(self):
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(self, 'Видалення', 'Ви впевнені, що хочете видалити цю програму?',
                                   QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.delete_requested = True
            self.accept()

    def get_data(self):
        return {
            "name": self.name_input.text(),
            "path": self.path_input.text(),
            "workdir": self.workdir_input.text(),
            "args": self.args_input.text(),
            "icon": self.icon_input.text(),
            "color": self.selected_color,
            "run_native": self.native_check.isChecked() if self.type_combo.currentIndex() == 1 else False,
            "background_worker": self.background_check.isChecked(),
            "hidden": self.hidden_check.isChecked(),
            "launches": self.edit_data.get("launches", 0) if self.edit_data else 0
        }
