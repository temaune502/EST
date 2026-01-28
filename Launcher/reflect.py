"""
PySide6 Reflector & Debugger

Особливості:
- Інтерфейс з кнопками Start / Stop / Refresh / Pause/Resume / Search
- Автоматичне оновлення дерева об'єктів (~0.7 сек)
- Збір глобальних і локальних змінних усіх потоків
- Виведення атрибутів класів та екземплярів
- Детальний перегляд значень змінних
"""

import sys
import importlib
import threading
import traceback
import time
import gc
import inspect
from typing import Tuple

from PySide6 import QtCore, QtWidgets, QtGui

# --------------------------- Utilities ---------------------------

def safe_repr(obj, max_len=2000):
    try:
        r = repr(obj)
    except Exception:
        r = f"<unreprable {type(obj).__name__}>"
    if len(r) > max_len:
        return r[:max_len] + "..."
    return r

# --------------------------- Debug Runner ---------------------------

class DebugRunner(QtCore.QObject):
    log_signal = QtCore.Signal(str)
    finished_signal = QtCore.Signal()

    def __init__(self, import_path: str, target_name: str):
        super().__init__()
        self.import_path = import_path
        self.target_name = target_name
        self._thread = None
        self._stop_event = threading.Event()
        self.exception = None

    def start(self):
        if self._thread and self._thread.is_alive():
            self.log_signal.emit("Already running")
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self.log_signal.emit(f"Started thread for {self.import_path}:{self.target_name}")

    def stop(self):
        self._stop_event.set()
        self.log_signal.emit("Stop requested")

    def _run(self):
        try:
            module = importlib.import_module(self.import_path)
            target = getattr(module, self.target_name, None)
            if target is None or not callable(target):
                self.log_signal.emit(f"Function {self.target_name} not found in {self.import_path}")
                return
            target()
        except Exception:
            tb = traceback.format_exc()
            self.exception = tb
            self.log_signal.emit("Exception in target:\n" + tb)
        finally:
            self.finished_signal.emit()

# --------------------------- Introspector ---------------------------

class Introspector(QtCore.QObject):
    snapshot_signal = QtCore.Signal(dict)

    def __init__(self, target_module_name: str, interval: float = 0.7):
        super().__init__()
        self.target_module_name = target_module_name
        self.interval = interval
        self._timer = QtCore.QTimer()
        self._timer.timeout.connect(self._collect_snapshot)

    def start(self):
        if not self._timer.isActive():
            self._timer.start(int(self.interval * 1000))

    def stop(self):
        if self._timer.isActive():
            self._timer.stop()

    def _collect_snapshot(self):
        try:
            snapshot = {
                'modules': {},
                'classes': {},
                'instances': [],
                'globals': {},
                'locals': {},
                'threads': [],
            }

            # Modules
            for name, mod in list(sys.modules.items()):
                if mod is None:
                    continue
                try:
                    mname = getattr(mod, "__name__", None)
                except Exception:
                    continue
                if mname and (mname == self.target_module_name or mname.startswith(self.target_module_name + ".")):
                    snapshot['modules'][mname] = mod

            # Classes
            classes_found = {}
            for mname, mod in snapshot['modules'].items():
                for cname, cls in inspect.getmembers(mod, inspect.isclass):
                    if getattr(cls, "__module__", "").startswith(self.target_module_name):
                        classes_found[f"{cls.__module__}.{cls.__name__}"] = cls
            snapshot['classes'] = classes_found

            # Instances
            for obj in gc.get_objects():
                try:
                    cls = getattr(obj, "__class__", None)
                    key = f"{getattr(cls, '__module__', '')}.{getattr(cls, '__name__', '')}"
                    if key in classes_found:
                        snapshot['instances'].append((key, obj))
                except Exception:
                    continue

            # Globals
            for mname, mod in snapshot['modules'].items():
                try:
                    snapshot['globals'][mname] = dict(vars(mod))
                except Exception:
                    snapshot['globals'][mname] = {}

            # Locals
            frames = sys._current_frames()
            local_vars = {}
            for tid, frame in frames.items():
                local_copy = {}
                while frame:
                    try:
                        for k, v in frame.f_locals.items():
                            local_copy[k] = v
                    except Exception:
                        pass
                    frame = frame.f_back
                local_vars[tid] = local_copy
            snapshot['locals'] = local_vars

            # Threads
            snapshot['threads'] = [(t.name, t.ident, t.is_alive()) for t in threading.enumerate()]

            self.snapshot_signal.emit(snapshot)
        except Exception as e:
            print("Introspector error:", e)

# --------------------------- MainWindow ---------------------------

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, import_path: str, target_name: str):
        super().__init__()
        self.setWindowTitle("PySide6 Reflector & Debugger")
        self.resize(1000, 700)

        self.import_path = import_path
        self.target_name = target_name

        self.runner = DebugRunner(import_path, target_name)
        self.introspector = Introspector(import_path)

        self._setup_ui()
        self._connect_signals()
        self.introspector.start()

    def _setup_ui(self):
        self.central = QtWidgets.QWidget()
        self.setCentralWidget(self.central)
        v = QtWidgets.QVBoxLayout(self.central)

        # Верхня панель кнопок
        btn_layout = QtWidgets.QHBoxLayout()
        self.start_btn = QtWidgets.QPushButton("Start target")
        self.stop_btn = QtWidgets.QPushButton("Stop (request)")
        self.refresh_btn = QtWidgets.QPushButton("Refresh now")
        self.pause_updates = QtWidgets.QPushButton("Pause updates")
        self.search_edit = QtWidgets.QLineEdit()
        self.search_edit.setPlaceholderText("Фільтр (модуль/клас/змінна)")
        for w in [self.start_btn, self.stop_btn, self.refresh_btn, self.pause_updates, self.search_edit]:
            btn_layout.addWidget(w)
        v.addLayout(btn_layout)

        # Splitter дерево / панель деталей
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.tree = QtWidgets.QTreeView()
        self.model = QtGui.QStandardItemModel()
        self.model.setHorizontalHeaderLabels(["Об'єкт", "Тип", "Значення"])
        self.tree.setModel(self.model)
        self.tree.setUniformRowHeights(True)
        self.tree.doubleClicked.connect(self.on_double_click)
        splitter.addWidget(self.tree)

        right = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right)
        self.details = QtWidgets.QTextEdit()
        self.details.setReadOnly(True)
        self.log_view = QtWidgets.QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(150)
        right_layout.addWidget(QtWidgets.QLabel("Details:"))
        right_layout.addWidget(self.details)
        right_layout.addWidget(QtWidgets.QLabel("Log:"))
        right_layout.addWidget(self.log_view)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        v.addWidget(splitter)

    def _connect_signals(self):
        self.start_btn.clicked.connect(self.runner.start)
        self.stop_btn.clicked.connect(self.runner.stop)
        self.refresh_btn.clicked.connect(self.introspector._collect_snapshot)
        self.pause_updates.clicked.connect(self._toggle_pause)
        self.search_edit.textChanged.connect(self._on_search)

        self.runner.log_signal.connect(self._append_log)
        self.runner.finished_signal.connect(lambda: self._append_log("Target finished"))
        self.introspector.snapshot_signal.connect(self._on_snapshot)

    def _append_log(self, text: str):
        ts = time.strftime("%H:%M:%S")
        self.log_view.append(f"[{ts}] {text}")

    def _toggle_pause(self):
        if self.introspector._timer.isActive():
            self.introspector.stop()
            self.pause_updates.setText("Resume updates")
        else:
            self.introspector.start()
            self.pause_updates.setText("Pause updates")

    def _on_search(self, _):
        self.introspector._collect_snapshot()

    def _on_snapshot(self, snapshot: dict):
        self.model.removeRows(0, self.model.rowCount())
        filter_text = self.search_edit.text().lower()

        # Modules
        modules_item = QtGui.QStandardItem("Modules")
        modules_item.setEditable(False)
        for mname, mod in sorted(snapshot["modules"].items()):
            if filter_text and filter_text not in mname.lower():
                continue
            m_item = QtGui.QStandardItem(mname)
            m_item.setEditable(False)
            m_item.setData(("module", mname), QtCore.Qt.UserRole)
            type_item = QtGui.QStandardItem("module")
            val_item = QtGui.QStandardItem(safe_repr(mod))
            modules_item.appendRow([m_item, type_item, val_item])
        self.model.appendRow([modules_item, QtGui.QStandardItem(), QtGui.QStandardItem()])

        # Classes
        classes_item = QtGui.QStandardItem("Classes")
        classes_item.setEditable(False)
        for cname, cls in sorted(snapshot["classes"].items()):
            if filter_text and filter_text not in cname.lower():
                continue
            c_item = QtGui.QStandardItem(cname)
            c_item.setEditable(False)
            c_item.setData(("class", cname), QtCore.Qt.UserRole)
            type_item = QtGui.QStandardItem("class")
            val_item = QtGui.QStandardItem(safe_repr(cls))
            # class attributes
            for k, v in inspect.getmembers(cls):
                if k.startswith("__") and k.endswith("__"):
                    continue
                a_item = QtGui.QStandardItem(k)
                a_item.setEditable(False)
                a_item.setData(("class_attr", (cname, k)), QtCore.Qt.UserRole)
                type_sub = QtGui.QStandardItem("attr")
                val_sub = QtGui.QStandardItem(safe_repr(v))
                c_item.appendRow([a_item, type_sub, val_sub])
            classes_item.appendRow([c_item, type_item, val_item])
        self.model.appendRow([classes_item, QtGui.QStandardItem(), QtGui.QStandardItem()])

        # Instances
        inst_item = QtGui.QStandardItem("Instances")
        inst_item.setEditable(False)
        for key, obj in snapshot["instances"]:
            display = f"{key} @ {hex(id(obj))}"
            if filter_text and filter_text not in display.lower():
                continue
            o_item = QtGui.QStandardItem(display)
            o_item.setEditable(False)
            o_item.setData(("instance", id(obj)), QtCore.Qt.UserRole)
            type_item = QtGui.QStandardItem("instance")
            val_item = QtGui.QStandardItem(safe_repr(obj))
            # attributes
            try:
                for k, v in inspect.getmembers(obj):
                    if k.startswith("__") and k.endswith("__"):
                        continue
                    a_item = QtGui.QStandardItem(k)
                    a_item.setEditable(False)
                    a_item.setData(("inst_attr", (id(obj), k)), QtCore.Qt.UserRole)
                    type_sub = QtGui.QStandardItem("attr")
                    val_sub = QtGui.QStandardItem(safe_repr(v))
                    o_item.appendRow([a_item, type_sub, val_sub])
            except Exception:
                pass
            inst_item.appendRow([o_item, type_item, val_item])
        self.model.appendRow([inst_item, QtGui.QStandardItem(), QtGui.QStandardItem()])

        # Globals
        globals_item = QtGui.QStandardItem("Globals")
        globals_item.setEditable(False)
        for mname, gmap in snapshot["globals"].items():
            if filter_text and filter_text not in mname.lower():
                continue
            m_item = QtGui.QStandardItem(mname)
            m_item.setEditable(False)
            for k, v in sorted(gmap.items()):
                if filter_text and filter_text not in k.lower() and filter_text not in mname.lower():
                    continue
                g_item = QtGui.QStandardItem(k)
                g_item.setEditable(False)
                g_item.setData(("global", (mname, k)), QtCore.Qt.UserRole)
                t_item = QtGui.QStandardItem(type(v).__name__)
                val_item = QtGui.QStandardItem(safe_repr(v))
                m_item.appendRow([g_item, t_item, val_item])
            globals_item.appendRow([m_item, QtGui.QStandardItem("module"), QtGui.QStandardItem("")])
        self.model.appendRow([globals_item, QtGui.QStandardItem(), QtGui.QStandardItem()])

        # Locals
        locals_item = QtGui.QStandardItem("Locals")
        locals_item.setEditable(False)
        for tid, lmap in snapshot["locals"].items():
            t_item = QtGui.QStandardItem(f"Thread {tid}")
            t_item.setEditable(False)
            for k, v in sorted(lmap.items()):
                if filter_text and filter_text not in k.lower():
                    continue
                t_item.appendRow([QtGui.QStandardItem(k), QtGui.QStandardItem(type(v).__name__), QtGui.QStandardItem(safe_repr(v))])
            locals_item.appendRow([t_item, QtGui.QStandardItem("thread"), QtGui.QStandardItem("")])
        self.model.appendRow([locals_item, QtGui.QStandardItem(), QtGui.QStandardItem()])

        # Threads
        threads_item = QtGui.QStandardItem("Threads")
        threads_item.setEditable(False)
        for name, ident, alive in snapshot["threads"]:
            t_item = QtGui.QStandardItem(name)
            t_item.setEditable(False)
            t_item2 = QtGui.QStandardItem(str(ident))
            t_item3 = QtGui.QStandardItem("alive" if alive else "stopped")
            threads_item.appendRow([t_item, t_item2, t_item3])
        self.model.appendRow([threads_item, QtGui.QStandardItem(), QtGui.QStandardItem()])

        self.tree.expandToDepth(0)

    def on_double_click(self, index: QtCore.QModelIndex):
        item = self.model.itemFromIndex(index)
        data = item.data(QtCore.Qt.UserRole)
        if not data:
            return
        dtype = data[0]
        if dtype == "global":
            mname, key = data[1]
            mod = sys.modules.get(mname)
            if mod:
                val = getattr(mod, key, "<not found>")
                self.details.setPlainText(f"Global {mname}.{key}:\nType: {type(val).__name__}\nValue: {safe_repr(val, 1000)}")
        elif dtype == "module":
            mname = data[1]
            mod = sys.modules.get(mname)
            self.details.setPlainText(f"Module {mname}:\n{safe_repr(mod, 1000)}")
        elif dtype == "class":
            cname = data[1]
            self.details.setPlainText(f"Class {cname}")
        elif dtype == "class_attr":
            cname, attr = data[1]
            cls = None
            for c in gc.get_objects():
                if isinstance(c, type) and f"{getattr(c,'__module__','')}.{getattr(c,'__name__','')}" == cname:
                    cls = c
                    break
            if cls:
                val = getattr(cls, attr, "<not found>")
                self.details.setPlainText(f"Class attribute {attr} of {cname}:\nType: {type(val).__name__}\nValue: {safe_repr(val,1000)}")
        elif dtype == "instance":
            obj_id = data[1]
            obj = None
            for o in gc.get_objects():
                if id(o) == obj_id:
                    obj = o
                    break
            if obj:
                attrs = "\n".join(f"{k}: {safe_repr(v,300)}" for k,v in inspect.getmembers(obj) if not (k.startswith("__") and k.endswith("__")))
                self.details.setPlainText(f"Instance {hex(obj_id)} of {type(obj).__module__}.{type(obj).__name__}:\n{attrs}")
        elif dtype == "inst_attr":
            obj_id, attr = data[1]
            obj = None
            for o in gc.get_objects():
                if id(o) == obj_id:
                    obj = o
                    break
            if obj:
                val = getattr(obj, attr, "<not found>")
                self.details.setPlainText(f"Attribute {attr} of {hex(obj_id)}:\nType: {type(val).__name__}\nValue: {safe_repr(val,1000)}")
        elif dtype == "thread":
            name, ident = data[1]
            self.details.setPlainText(f"Thread {name} (ident={ident})")

# --------------------------- CLI ---------------------------

def parse_target(arg: str) -> Tuple[str, str]:
    if ":" in arg:
        imp, func = arg.split(":",1)
        return imp, func
    return arg, "main"

def main():
    if len(sys.argv) < 2:
        print("Usage: python pyside6_reflector.py <module[:function]>")
        sys.exit(1)
    imp, func = parse_target(sys.argv[1])
    app = QtWidgets.QApplication(sys.argv)
    win = MainWindow(imp, func)
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
