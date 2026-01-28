import sys
import os
import pickle
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QListWidget, QTextEdit, QLabel, 
                             QPushButton, QFileDialog, QSplitter, QListWidgetItem)
from PySide6.QtGui import QFont, QColor, QBrush
from PySide6.QtCore import Qt

# Import Bytecode from our VM to unpickle
from vm import Bytecode, DSLFunction

class BytecodeViewer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fast Bytecode Visualizer")
        self.resize(1100, 750)
        self.colors = [
            QColor("#2d2d2d"), # Main (dark)
            QColor("#1e3a5f"), # Func 1 (blue-ish)
            QColor("#3d5a3d"), # Func 2 (green-ish)
            QColor("#5a3d3d"), # Func 3 (red-ish)
            QColor("#5a5a3d"), # Func 4 (yellow-ish)
            QColor("#4b3d5a"), # Func 5 (purple-ish)
        ]
        self.setup_ui()

    def setup_ui(self):
        central_widget = QWidget()
        central_widget.setStyleSheet("background-color: #1e1e1e; color: #d4d4d4;")
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(1)

        # Toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(1) # Reduced spacing
        
        open_btn = QPushButton(" Open .fastc File ")
        open_btn.setMinimumHeight(10)
        open_btn.setFixedWidth(120) # Set fixed width to prevent stretching
        open_btn.setStyleSheet("""
            QPushButton {
                background-color: #0e639c;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
                padding: 0 15px;
            }
            QPushButton:hover { background-color: #1177bb; }
            QPushButton:pressed { background-color: #0d5181; }
        """)
        open_btn.clicked.connect(self.open_file)
        
        self.file_label = QLabel("No file loaded")
        self.file_label.setStyleSheet("font-size: 13px; font-weight: bold; color: #858585;")
        
        toolbar.addWidget(open_btn)
        toolbar.addWidget(self.file_label)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        # Main content area with splitter
        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet("QSplitter::handle { background-color: #333; }")
        
        # Left side: Instructions list
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 10, 0)
        
        label_instr = QLabel("BYTECODE INSTRUCTIONS")
        label_instr.setStyleSheet("color: #569cd6; font-weight: bold; margin-bottom: 5px;")
        left_layout.addWidget(label_instr)
        
        self.instr_list = QListWidget()
        self.instr_list.setFont(QFont("Consolas", 11))
        self.instr_list.setStyleSheet("""
            QListWidget {
                background-color: #252526;
                border: 1px solid #333;
                padding: 5px;
            }
            QListWidget::item {
                padding: 3px;
                border-bottom: 1px solid #2d2d2d;
            }
            QListWidget::item:selected {
                background-color: #37373d;
                color: #fff;
            }
        """)
        left_layout.addWidget(self.instr_list)
        splitter.addWidget(left_widget)

        # Right side: Details
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(10, 0, 0, 0)
        right_layout.setSpacing(15)
        
        # Constants Section
        const_box = QWidget()
        const_vbox = QVBoxLayout(const_box)
        const_vbox.setContentsMargins(0,0,0,0)
        label_const = QLabel("CONSTANTS TABLE")
        label_const.setStyleSheet("color: #ce9178; font-weight: bold;")
        const_vbox.addWidget(label_const)
        
        self.const_edit = QTextEdit()
        self.const_edit.setReadOnly(True)
        self.const_edit.setFont(QFont("Consolas", 10))
        self.const_edit.setStyleSheet("background-color: #252526; border: 1px solid #333; color: #dcdcaa;")
        const_vbox.addWidget(self.const_edit)
        right_layout.addWidget(const_box)
        
        # Names Section
        name_box = QWidget()
        name_vbox = QVBoxLayout(name_box)
        name_vbox.setContentsMargins(0,0,0,0)
        label_names = QLabel("NAMES TABLE")
        label_names.setStyleSheet("color: #4ec9b0; font-weight: bold;")
        name_vbox.addWidget(label_names)
        
        self.names_edit = QTextEdit()
        self.names_edit.setReadOnly(True)
        self.names_edit.setFont(QFont("Consolas", 10))
        self.names_edit.setStyleSheet("background-color: #252526; border: 1px solid #333; color: #9cdcfe;")
        name_vbox.addWidget(self.names_edit)
        right_layout.addWidget(name_box)

        # Metadata Section
        meta_box = QWidget()
        meta_vbox = QVBoxLayout(meta_box)
        meta_vbox.setContentsMargins(0,0,0,0)
        label_meta = QLabel("METADATA")
        label_meta.setStyleSheet("color: #d7ba7d; font-weight: bold;")
        meta_vbox.addWidget(label_meta)
        
        self.meta_edit = QTextEdit()
        self.meta_edit.setReadOnly(True)
        self.meta_edit.setFont(QFont("Consolas", 9))
        self.meta_edit.setStyleSheet("background-color: #252526; border: 1px solid #333; color: #858585;")
        self.meta_edit.setMaximumHeight(200)
        meta_vbox.addWidget(self.meta_edit)
        right_layout.addWidget(meta_box)
        
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter)

    def open_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open Fast Compiled File", "", "Fast Compiled Files (*.fastc)")
        if file_path:
            self.load_bytecode(file_path)

    def load_bytecode(self, path):
        try:
            with open(path, 'rb') as f:
                bytecode = pickle.load(f)
            
            self.file_label.setText(f" File: {os.path.basename(path)} ")
            self.instr_list.clear()
            self.display_bytecode_recursive(bytecode, 0, "Main")
            
            # Display Constants
            self.update_tables(bytecode)
        except Exception as e:
            self.file_label.setText(f" Error: {str(e)} ")

    def update_tables(self, bc):
        # Display Constants
        consts_text = ""
        for idx, c in enumerate(bc.constants):
            if isinstance(c, Bytecode):
                consts_text += f"[{idx}]: <Nested Bytecode Object>\n"
            else:
                consts_text += f"[{idx}]: {repr(c)}\n"
        self.const_edit.setText(consts_text)

        # Display Names
        names_text = ""
        for idx, n in enumerate(bc.names):
            names_text += f"[{idx}]: {n}\n"
        self.names_edit.setText(names_text)
        
        # Display Metadata
        meta_text = ""
        if hasattr(bc, 'metadata') and bc.metadata:
            m = bc.metadata
            meta_text += f"Version: {m.get('version', 'N/A')}\n"
            meta_text += f"Time: {m.get('compilation_time', 'N/A')}\n"
            meta_text += f"Path: {m.get('compilation_path', 'N/A')}\n"
            
            files = m.get('included_files', [])
            if files:
                meta_text += "\nIncluded Files:\n"
                for f in files:
                    meta_text += f" - {os.path.basename(f)}\n"
        else:
            meta_text = "No metadata available for this file."
        self.meta_edit.setText(meta_text)

    def display_bytecode_recursive(self, bc, depth, func_name):
        color = self.colors[depth % len(self.colors)]
        
        # Header for the block
        header_item = QListWidgetItem(f"--- Scope: {func_name} {'-' * (40 - len(func_name))}")
        header_item.setForeground(QBrush(QColor("#ffffff")))
        header_item.setBackground(QBrush(color.darker(120)))
        font = header_item.font()
        font.setBold(True)
        header_item.setFont(font)
        self.instr_list.addItem(header_item)

        i = 0
        code = bc.code
        labels = {}
        if hasattr(bc, 'metadata') and bc.metadata:
            # Create inverse map: PC -> Function Name
            labels = {v: k for k, v in bc.metadata.get('labels', {}).items()}

        while i < len(code):
            addr = i
            
            # Check if this address is a label
            if addr in labels:
                label_item = QListWidgetItem(f"  [{labels[addr]}:]")
                label_item.setForeground(QBrush(QColor("#dcdcaa")))
                font = label_item.font()
                font.setItalic(True)
                label_item.setFont(font)
                self.instr_list.addItem(label_item)

            instr = code[i]
            i += 1
            
            arg_str = ""
            current_bytecode_to_expand = None
            current_func_name = "unknown"

            # Instruction decoding
            if instr in ('PUSH_CONST', 'LOAD_NAME', 'STORE_NAME', 'LOAD_ATTR', 'MAKE_FUNCTION', 'BUILD_LIST', 'BUILD_NAMESPACE'):
                arg_idx = code[i]
                i += 1
                if instr == 'PUSH_CONST':
                    val = bc.constants[arg_idx]
                    if isinstance(val, Bytecode):
                        arg_str = f"idx:{arg_idx} (<Bytecode Object>)"
                        current_bytecode_to_expand = val
                    else:
                        arg_str = f"idx:{arg_idx} ({repr(val)})"
                elif instr in ('LOAD_NAME', 'STORE_NAME', 'LOAD_ATTR', 'BUILD_NAMESPACE', 'MAKE_FUNCTION'):
                    arg_str = f"idx:{arg_idx} ({bc.names[arg_idx]})"
                    if instr == 'MAKE_FUNCTION':
                        current_func_name = bc.names[arg_idx]
                else:
                    arg_str = f"val:{arg_idx}"
            elif instr in ('CALL_FUNCTION', 'BINARY_OP', 'POP_JUMP_IF_FALSE', 'JUMP_ABSOLUTE', 'FOR_ITER'):
                arg_val = code[i]
                i += 1
                arg_str = f"val:{arg_val}"
            
            item_text = f"  {addr:04}  {instr:<20} {arg_str}"
            item = QListWidgetItem(item_text)
            item.setBackground(QBrush(color))
            self.instr_list.addItem(item)

            # If we just pushed a bytecode object, and next instructions might be MAKE_FUNCTION,
            # we can't easily link them here without more complex analysis.
            # But we can look at all constants and if they are Bytecode, we'll list them after the current block.

        # Now, find all Bytecode objects in constants and display them
        for idx, c in enumerate(bc.constants):
            if isinstance(c, Bytecode):
                # We need to find the name of this function. Usually it's followed by MAKE_FUNCTION
                # For simplicity, we'll just label it as "Nested Block"
                self.display_bytecode_recursive(c, depth + 1, f"Nested Func (const[{idx}])")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = BytecodeViewer()
    window.show()
    sys.exit(app.exec())
