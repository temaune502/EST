import os, sys, ctypes
from PySide6.QtCore import Qt, Signal, QSize, QSortFilterProxyModel
from PySide6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont, QIcon
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, 
                             QPushButton, QLabel, QFrame, QMessageBox, QApplication,
                             QTabWidget, QSplitter, QFileSystemModel, QTreeView, QMenu)

class FilteredFileSystemModel(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.hidden_folders = ["src", "__pycache__", ".git", ".vscode"]

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        index = model.index(source_row, 0, source_parent)
        name = model.fileName(index)
        
        if name in self.hidden_folders:
            return False
            
        return super().filterAcceptsRow(source_row, source_parent)

class CodeHighlighter(QSyntaxHighlighter):
    def __init__(self, parent=None, mode="fast"):
        super().__init__(parent)
        self.mode = mode
        self.highlighting_rules = []

        if mode == "fast":
            self.setup_fast_rules()
        elif mode == "json":
            self.setup_json_rules()

    def setup_fast_rules(self):
        # Keywords format
        keyword_format = QTextCharFormat()
        keyword_format.setForeground(QColor("#569CD6"))
        keyword_format.setFontWeight(QFont.Bold)
        keywords = [
            "def", "namespace", "if", "else", "for", "while", "return", 
            "import", "try", "except", "class", "print", "sleep", "notify",
            "run", "stop", "status", "hide", "show", "close", "set_theme"
        ]
        for word in keywords:
            pattern = f"\\b{word}\\b"
            self.highlighting_rules.append((pattern, keyword_format))

        # String format
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#CE9178"))
        self.highlighting_rules.append(("\"[^\"]*\"", string_format))
        self.highlighting_rules.append(("'[^']*'", string_format))

        # Comment format
        comment_format = QTextCharFormat()
        comment_format.setForeground(QColor("#6A9955"))
        self.highlighting_rules.append(("#.*", comment_format))

        # Function format
        function_format = QTextCharFormat()
        function_format.setForeground(QColor("#DCDCAA"))
        self.highlighting_rules.append(("\\b[A-Za-z0-9_]+(?=\\()", function_format))

    def setup_json_rules(self):
        # Key format
        key_format = QTextCharFormat()
        key_format.setForeground(QColor("#9CDCFE"))
        self.highlighting_rules.append(("\"[^\"]*\"(?=\\s*:)", key_format))

        # Value format (string)
        string_format = QTextCharFormat()
        string_format.setForeground(QColor("#CE9178"))
        self.highlighting_rules.append(("(?<=:\\s*)\"[^\"]*\"", string_format))

        # Number format
        number_format = QTextCharFormat()
        number_format.setForeground(QColor("#B5CEA8"))
        self.highlighting_rules.append(("\\b\\d+(\\.\\d+)?\\b", number_format))

        # Boolean and null format
        bool_format = QTextCharFormat()
        bool_format.setForeground(QColor("#569CD6"))
        self.highlighting_rules.append(("\\b(true|false|null)\\b", bool_format))

    def highlightBlock(self, text):
        import re
        for pattern, format in self.highlighting_rules:
            for match in re.finditer(pattern, text):
                self.setFormat(match.start(), match.end() - match.start(), format)

class EditorTab(QWidget):
    def __init__(self, file_path=None, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.is_modified = False
        self.init_ui()
        if file_path:
            self.load_file(file_path)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.editor = QTextEdit()
        self.editor.setObjectName("CodeEditor")
        self.editor.setAcceptRichText(False)
        self.editor.setLineWrapMode(QTextEdit.NoWrap)
        
        font = QFont("Consolas", 11)
        if not font.fixedPitch():
            font = QFont("Courier New", 11)
        self.editor.setFont(font)
        
        layout.addWidget(self.editor)
        self.editor.textChanged.connect(self.on_text_changed)

    def on_text_changed(self):
        if not self.is_modified:
            self.is_modified = True
            # Notify parent to update tab text
            parent_window = self.window()
            if hasattr(parent_window, "update_tab_title"):
                parent_window.update_tab_title(self)

    def load_file(self, path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
                self.editor.setPlainText(content)
            self.file_path = path
            
            mode = "fast"
            if path.endswith(".json"):
                mode = "json"
            self.highlighter = CodeHighlighter(self.editor.document(), mode)
            self.is_modified = False
        except Exception as e:
            QMessageBox.critical(self, "Помилка", f"Не вдалося прочитати файл: {e}")

    def save_file(self):
        if not self.file_path:
            return False

        try:
            content = self.editor.toPlainText()
            with open(self.file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            self.is_modified = False
            parent_window = self.window()
            if hasattr(parent_window, "update_tab_title"):
                parent_window.update_tab_title(self)
            return True
        except Exception as e:
            QMessageBox.critical(self, "Помилка", f"Не вдалося зберегти файл: {e}")
            return False

class FastEditor(QMainWindow):
    def __init__(self, file_path=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Редактор коду")
        self.resize(1000, 700)
        self.setAttribute(Qt.WA_DeleteOnClose)
        
        if os.path.exists("assets/icon.png"):
            self.setWindowIcon(QIcon("assets/icon.png"))
            
        self.init_ui()
        if file_path:
            self.open_file(file_path)
            
        self.apply_theme()

    def init_ui(self):
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Toolbar
        self.toolbar = QFrame()
        self.toolbar.setFixedHeight(40)
        self.toolbar.setObjectName("EditorToolbar")
        toolbar_layout = QHBoxLayout(self.toolbar)
        toolbar_layout.setContentsMargins(10, 0, 10, 0)

        self.lbl_info = QLabel("Редактор")
        self.lbl_info.setObjectName("EditorTitle")
        toolbar_layout.addWidget(self.lbl_info)

        toolbar_layout.addStretch()

        self.btn_save = QPushButton("Зберегти")
        self.btn_save.setObjectName("EditorButton")
        self.btn_save.clicked.connect(self.save_current_tab)
        toolbar_layout.addWidget(self.btn_save)

        self.btn_close = QPushButton("Закрити")
        self.btn_close.setObjectName("EditorButton")
        self.btn_close.clicked.connect(self.close)
        toolbar_layout.addWidget(self.btn_close)

        self.main_layout.addWidget(self.toolbar)

        # Splitter for Explorer and Tabs
        self.splitter = QSplitter(Qt.Horizontal)
        
        # Explorer
        self.explorer_container = QWidget()
        explorer_layout = QVBoxLayout(self.explorer_container)
        explorer_layout.setContentsMargins(5, 5, 5, 5)
        
        explorer_label = QLabel("Провідник (examples / config)")
        explorer_label.setStyleSheet("font-weight: bold; margin-bottom: 5px;")
        explorer_layout.addWidget(explorer_label)
        
        self.tree = QTreeView()
        self.tree.setObjectName("FileExplorer")
        self.model = QFileSystemModel()
        self.model.setRootPath(os.getcwd())
        
        self.proxy_model = FilteredFileSystemModel()
        self.proxy_model.setSourceModel(self.model)
        
        # Filters for examples and config
        self.model.setNameFilters(["*.fast", "*.json"])
        self.model.setNameFilterDisables(False)
        
        self.tree.setModel(self.proxy_model)
        # We need to map the index from source model to proxy model
        root_index = self.model.index(os.getcwd())
        proxy_root_index = self.proxy_model.mapFromSource(root_index)
        self.tree.setRootIndex(proxy_root_index)
        
        # Hide extra columns
        for i in range(1, 4):
            self.tree.hideColumn(i)
        
        self.tree.setHeaderHidden(True)
        self.tree.doubleClicked.connect(self.on_tree_double_clicked)
        
        explorer_layout.addWidget(self.tree)
        
        self.splitter.addWidget(self.explorer_container)

        # Tab Widget
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.on_tab_changed)
        
        self.splitter.addWidget(self.tabs)
        self.splitter.setStretchFactor(1, 4)
        
        self.main_layout.addWidget(self.splitter)
        
        # Status bar
        self.statusBar().showMessage("Готово")

    def open_file(self, path):
        path = os.path.abspath(path)
        # Check if already open
        for i in range(self.tabs.count()):
            tab = self.tabs.widget(i)
            if tab.file_path == path:
                self.tabs.setCurrentIndex(i)
                return

        tab = EditorTab(path)
        index = self.tabs.addTab(tab, os.path.basename(path))
        self.tabs.setCurrentIndex(index)
        self.update_tab_title(tab)

    def on_tree_double_clicked(self, index):
        # Map proxy index back to source index
        source_index = self.proxy_model.mapToSource(index)
        path = self.model.filePath(source_index)
        if os.path.isfile(path):
            # Check if it's in examples or config
            rel_path = os.path.relpath(path, os.getcwd())
            if rel_path.startswith("examples") or rel_path.startswith("config"):
                self.open_file(path)

    def close_tab(self, index):
        tab = self.tabs.widget(index)
        if tab.is_modified:
            reply = QMessageBox.question(
                self, "Зберегти зміни?",
                f"Файл '{os.path.basename(tab.file_path)}' було змінено. Зберегти зміни перед закриттям?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel
            )
            if reply == QMessageBox.Save:
                if tab.save_file():
                    self.tabs.removeTab(index)
            elif reply == QMessageBox.Discard:
                self.tabs.removeTab(index)
        else:
            self.tabs.removeTab(index)

    def save_current_tab(self):
        tab = self.tabs.currentWidget()
        if tab:
            tab.save_file()
            self.statusBar().showMessage(f"Збережено: {tab.file_path}", 3000)

    def update_tab_title(self, tab):
        index = self.tabs.indexOf(tab)
        if index >= 0:
            base_name = os.path.basename(tab.file_path) if tab.file_path else "Новий файл"
            modified_str = "*" if tab.is_modified else ""
            self.tabs.setTabText(index, f"{base_name}{modified_str}")
            if tab == self.tabs.currentWidget():
                self.setWindowTitle(f"Редактор - {base_name}{modified_str}")

    def on_tab_changed(self, index):
        tab = self.tabs.widget(index)
        if tab:
            self.update_tab_title(tab)
        else:
            self.setWindowTitle("Редактор коду")

    def apply_theme(self):
        try:
            settings_path = os.path.join("config", "settings.json")
            theme_name = "dark"
            if os.path.exists(settings_path):
                import json
                with open(settings_path, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                    theme_name = settings.get("theme", "dark")
            
            qss_path = os.path.join("config", "themes", f"{theme_name}.qss")
            if os.path.exists(qss_path):
                with open(qss_path, "r", encoding="utf-8") as f:
                    self.setStyleSheet(f.read())
            
            if sys.platform == "win32":
                is_dark = "light" not in theme_name.lower()
                hwnd = self.winId().__int__()
                DWMWA_USE_IMMERSIVE_DARK_MODE = 20
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 
                    DWMWA_USE_IMMERSIVE_DARK_MODE, 
                    ctypes.byref(ctypes.c_int(1 if is_dark else 0)), 
                    ctypes.sizeof(ctypes.c_int)
                )
        except Exception as e:
            print(f"Error applying theme to editor: {e}")

    def closeEvent(self, event):
        # Check all tabs for modifications
        for i in range(self.tabs.count()):
            tab = self.tabs.widget(i)
            if tab.is_modified:
                self.tabs.setCurrentIndex(i)
                reply = QMessageBox.question(
                    self, "Зберегти зміни?",
                    f"Файл '{os.path.basename(tab.file_path)}' було змінено. Зберегти всі зміни перед закриттям?",
                    QMessageBox.SaveAll | QMessageBox.Discard | QMessageBox.Cancel
                )
                if reply == QMessageBox.SaveAll:
                    # Try to save all
                    for j in range(self.tabs.count()):
                        t = self.tabs.widget(j)
                        if t.is_modified:
                            t.save_file()
                    event.accept()
                    return
                elif reply == QMessageBox.Discard:
                    event.accept()
                    return
                else:
                    event.ignore()
                    return
        event.accept()


