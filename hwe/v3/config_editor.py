import sys
import json
import os

def get_resource_path(relative_path):
    """ Отримує шлях до ресурсу, працює як для скрипта, так і для PyInstaller exe """
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QLabel, QComboBox, QListWidget, QSpinBox, 
                             QFileDialog, QGraphicsView, QGraphicsScene, QGraphicsRectItem,
                             QGraphicsTextItem, QGroupBox, QFormLayout, QLineEdit, QCheckBox,
                             QInputDialog, QMessageBox, QScrollArea)
from PySide6.QtGui import QColor, QBrush, QPen, QFont, QPainter, QPixmap
from effects import EffectRegistry
from widgets import WidgetRegistry

class ZoomableGraphicsView(QGraphicsView):
    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.current_effect = None
        self.phase = 0.0
        self.bg_pixmap = None
        self.bg_config = {"type": "none", "path": ""}

    def set_background(self, bg_config):
        self.bg_config = bg_config
        if bg_config.get("type") == "image" and bg_config.get("path"):
            path = bg_config["path"]
            if os.path.exists(path):
                self.bg_pixmap = QPixmap(path)
            else:
                self.bg_pixmap = None
        else:
            self.bg_pixmap = None
        self.viewport().update()

    def wheelEvent(self, event):
        zoom_in_factor = 1.25
        zoom_out_factor = 1 / zoom_in_factor
        if event.angleDelta().y() > 0:
            zoom_factor = zoom_in_factor
        else:
            zoom_factor = zoom_out_factor
        self.scale(zoom_factor, zoom_factor)

    def drawBackground(self, painter, rect):
        scene_rect = self.scene().sceneRect()
        
        # Fill background color
        painter.fillRect(rect, QColor(20, 20, 20))
        
        # Draw background image if available
        if self.bg_pixmap and not self.bg_pixmap.isNull():
            painter.drawPixmap(scene_rect.toRect(), self.bg_pixmap)
        
        # Draw effect if active
        if self.current_effect:
            # We need to draw the effect in the coordinate system of the scene
            # The effects are written for screen coords (0,0 to w,h)
            # So we use the scene rect size
            self.current_effect.draw(painter, int(scene_rect.width()), int(scene_rect.height()), self.phase)

class DraggableWidget(QGraphicsRectItem):
    def __init__(self, name, config, parent_view, list_index):
        super().__init__(0, 0, 150, 50)
        self.name = name
        self.config = config
        self.parent_view = parent_view
        self.list_index = list_index
        
        self.setFlags(QGraphicsRectItem.ItemIsMovable | 
                      QGraphicsRectItem.ItemIsSelectable | 
                      QGraphicsRectItem.ItemSendsGeometryChanges)
        self.setBrush(QBrush(QColor(100, 100, 250, 150)))
        self.setPen(QPen(Qt.white, 2))
        
        self.text_item = QGraphicsTextItem(name, self)
        self.text_item.setDefaultTextColor(Qt.white)
        self.text_item.setPos(5, 5)
        
        self._update_from_config()

    def _update_from_config(self):
        self.setPos(self.config.get('x', 30), self.config.get('y', 30))

    def itemChange(self, change, value):
        if change == QGraphicsRectItem.ItemPositionChange:
            new_pos = value
            self.config['x'] = int(new_pos.x())
            self.config['y'] = int(new_pos.y())
            if hasattr(self.parent_view, 'on_widget_moved'):
                self.parent_view.on_widget_moved(self.list_index)
        
        if change == QGraphicsRectItem.ItemSelectedChange:
            if value is True: # Selected
                if hasattr(self.parent_view, 'on_widget_selected_in_scene'):
                    self.parent_view.on_widget_selected_in_scene(self.list_index)
                    
        return super().itemChange(change, value)

class ConfigEditor(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HWE Config Generator")
        self.resize(1100, 800)
        
        self.effect_registry = EffectRegistry()
        self.widget_registry = WidgetRegistry()
        self.config = {
            "effect": "glitch",
            "effects_playlist": [],
            "playlist_interval": 30000,
            "background": {"type": "none", "path": ""},
            "widgets": []
        }
        
        self.available_effects = list(self.effect_registry.effects.keys()) + ["none"]
        self.available_widgets = list(self.widget_registry.available_classes.keys())
        
        self.presets = self._load_presets()
        
        self._init_ui()
        self._load_current_config()

    def _load_presets(self):
        preset_dir = get_resource_path("presets")
        if not os.path.exists(preset_dir):
            os.makedirs(preset_dir)
            return {}
        
        presets = {}
        for file in os.listdir(preset_dir):
            if file.endswith('.json'):
                try:
                    with open(os.path.join(preset_dir, file), 'r', encoding='utf-8') as f:
                        presets[os.path.splitext(file)[0]] = json.load(f)
                except Exception as e:
                    print(f"Error loading preset {file}: {e}")
        return presets

    def _save_preset_to_folder(self, name, config):
        preset_dir = get_resource_path("presets")
        if not os.path.exists(preset_dir):
            os.makedirs(preset_dir)
        
        file_path = os.path.join(preset_dir, f"{name}.json")
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)
            return True
        except Exception as e:
            print(f"Error saving preset {name}: {e}")
            return False

    def _delete_preset_from_folder(self, name):
        preset_dir = get_resource_path("presets")
        file_path = os.path.join(preset_dir, f"{name}.json")
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                return True
            except Exception as e:
                print(f"Error deleting preset {name}: {e}")
                return False
        return False

    def _update_preview(self):
        self.view.phase += 0.05
        self.view.viewport().update()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        
        # --- Left Panel: Controls (with ScrollArea) ---
        scroll_area = QScrollArea()
        scroll_area.setFixedWidth(380) # Trochi bilshe dlya zapasu
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setFrameShape(QScrollArea.NoFrame)
        main_layout.addWidget(scroll_area)

        sidebar = QWidget()
        side_layout = QVBoxLayout(sidebar)
        scroll_area.setWidget(sidebar)
        
        # Preset Group
        preset_group = QGroupBox("Presets")
        preset_layout = QVBoxLayout()
        
        self.preset_combo = QComboBox()
        self._refresh_preset_combo()
        
        preset_btn_layout = QVBoxLayout()
        self.save_preset_btn = QPushButton("Save As New...")
        self.overwrite_preset_btn = QPushButton("Save (Overwrite)")
        self.delete_preset_btn = QPushButton("Delete")
        
        preset_btn_layout.addWidget(self.save_preset_btn)
        preset_btn_layout.addWidget(self.overwrite_preset_btn)
        preset_btn_layout.addWidget(self.delete_preset_btn)
        
        preset_layout.addWidget(QLabel("Select Theme:"))
        preset_layout.addWidget(self.preset_combo)
        preset_layout.addLayout(preset_btn_layout)
        preset_group.setLayout(preset_layout)
        side_layout.addWidget(preset_group)

        # Background Group
        bg_group = QGroupBox("Background")
        bg_layout = QFormLayout()
        self.bg_type_combo = QComboBox()
        self.bg_type_combo.addItems(["none", "image", "gif", "video"])
        self.bg_path_edit = QLineEdit()
        self.bg_browse_btn = QPushButton("...")
        self.bg_browse_btn.setFixedWidth(30)
        
        path_layout = QHBoxLayout()
        path_layout.addWidget(self.bg_path_edit)
        path_layout.addWidget(self.bg_browse_btn)
        
        bg_layout.addRow("Type:", self.bg_type_combo)
        bg_layout.addRow("Path:", path_layout)
        bg_group.setLayout(bg_layout)
        side_layout.addWidget(bg_group)
        
        # Effect Group
        eff_group = QGroupBox("Effects & Preview")
        eff_layout = QFormLayout()
        self.main_effect_combo = QComboBox()
        self.main_effect_combo.addItems(self.available_effects)
        
        self.playlist_list = QListWidget()
        self.playlist_list.setSelectionMode(QListWidget.MultiSelection)
        self.playlist_list.addItems(self.available_effects)
        
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1000, 3600000)
        self.interval_spin.setSingleStep(5000)
        self.interval_spin.setValue(30000)
        
        eff_layout.addRow("Main Effect:", self.main_effect_combo)
        eff_layout.addRow("Playlist:", self.playlist_list)
        eff_layout.addRow("Interval (ms):", self.interval_spin)
        eff_group.setLayout(eff_layout)
        side_layout.addWidget(eff_group)
        
        # Widget Group
        widget_group = QGroupBox("Widgets")
        widget_layout = QVBoxLayout()
        self.add_widget_combo = QComboBox()
        self.add_widget_combo.addItems(self.available_widgets)
        self.add_widget_btn = QPushButton("Add Widget")
        
        self.widgets_list = QListWidget()
        
        # Widget Properties
        prop_layout = QFormLayout()
        self.anchor_combo = QComboBox()
        self.anchor_combo.addItems(["top-left", "top-right", "bottom-left", "bottom-right", "center"])
        self.w_x_spin = QSpinBox()
        self.w_x_spin.setRange(0, 4000)
        self.w_y_spin = QSpinBox()
        self.w_y_spin.setRange(0, 4000)
        
        prop_layout.addRow("Anchor:", self.anchor_combo)
        prop_layout.addRow("X Offset:", self.w_x_spin)
        prop_layout.addRow("Y Offset:", self.w_y_spin)
        
        # Additional Dynamic Params
        self.params_group = QGroupBox("Widget Parameters")
        self.params_layout = QFormLayout()
        self.params_group.setLayout(self.params_layout)
        widget_layout.addWidget(self.params_group)
        
        self.remove_widget_btn = QPushButton("Remove Selected (Del)")
        
        widget_layout.addWidget(self.add_widget_combo)
        widget_layout.addWidget(self.add_widget_btn)
        widget_layout.addWidget(self.widgets_list)
        widget_layout.addLayout(prop_layout)
        widget_layout.addWidget(self.remove_widget_btn)
        widget_group.setLayout(widget_layout)
        side_layout.addWidget(widget_group)
        
        side_layout.addStretch()
        
        self.save_btn = QPushButton("Save Config")
        self.save_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; height: 40px;")
        side_layout.addWidget(self.save_btn)
        
        # --- Right Panel: Canvas ---
        canvas_container = QWidget()
        canvas_layout = QVBoxLayout(canvas_container)
        main_layout.addWidget(canvas_container)
        
        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("Widget Positioner (Drag to move, Wheel to zoom)"))
        self.reset_zoom_btn = QPushButton("Reset Zoom")
        header_layout.addWidget(self.reset_zoom_btn)
        canvas_layout.addLayout(header_layout)

        self.scene = QGraphicsScene(0, 0, 1920, 1080)
        
        # Початкова червона рамка
        border = QGraphicsRectItem(0, 0, 1920, 1080)
        border.setPen(QPen(QColor(255, 0, 0), 4))
        border.setZValue(1000)
        border.setAcceptedMouseButtons(Qt.NoButton)
        self.scene.addItem(border)

        self.view = ZoomableGraphicsView(self.scene)
        canvas_layout.addWidget(self.view)
        
        # Initial zoom
        self.view.scale(0.4, 0.4) 
        
        # Connect signals
        self.bg_browse_btn.clicked.connect(self._browse_bg)
        self.add_widget_btn.clicked.connect(self._add_widget)
        self.remove_widget_btn.clicked.connect(self._remove_widget)
        self.save_btn.clicked.connect(self._save_config)
        self.widgets_list.currentRowChanged.connect(self._on_widget_selected_in_list)
        self.anchor_combo.currentTextChanged.connect(self._on_prop_changed)
        self.w_x_spin.valueChanged.connect(self._on_prop_changed)
        self.w_y_spin.valueChanged.connect(self._on_prop_changed)
        self.main_effect_combo.currentTextChanged.connect(self._on_effect_changed)
        self.reset_zoom_btn.clicked.connect(lambda: self.view.resetTransform() or self.view.scale(0.4, 0.4))
        
        self.preset_combo.currentIndexChanged.connect(self._on_preset_selected)
        self.save_preset_btn.clicked.connect(self._save_new_preset)
        self.overwrite_preset_btn.clicked.connect(self._overwrite_current_preset)
        self.delete_preset_btn.clicked.connect(self._delete_preset)
        
        # Background changes
        self.bg_type_combo.currentTextChanged.connect(self._on_bg_changed)
        self.bg_path_edit.textChanged.connect(self._on_bg_changed)

        # Timer for effect preview
        self.preview_timer = QTimer()
        self.preview_timer.timeout.connect(self._update_preview)
        self.preview_timer.start(33) # ~30 FPS

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Delete:
            self._remove_widget()
        super().keyPressEvent(event)

    def _on_effect_changed(self, effect_name):
        self.view.current_effect = self.effect_registry.get_effect(effect_name)
        self.config["effect"] = effect_name

    def on_widget_selected_in_scene(self, index):
        self.widgets_list.blockSignals(True)
        self.widgets_list.setCurrentRow(index)
        self._update_prop_fields(index)
        self.widgets_list.blockSignals(False)

    def _on_widget_selected_in_list(self, index):
        if index < 0 or index >= len(self.config["widgets"]):
            return
        
        # Select in scene
        for item in self.scene.items():
            if isinstance(item, DraggableWidget) and item.list_index == index:
                item.setSelected(True)
            else:
                item.setSelected(False)
        
        self._update_prop_fields(index)

    def _update_prop_fields(self, index):
        w_conf = self.config["widgets"][index]
        self.anchor_combo.blockSignals(True)
        self.w_x_spin.blockSignals(True)
        self.w_y_spin.blockSignals(True)
        
        self.anchor_combo.setCurrentText(w_conf.get("anchor", "top-left"))
        self.w_x_spin.setValue(w_conf.get("x", 0))
        self.w_y_spin.setValue(w_conf.get("y", 0))
        
        self.anchor_combo.blockSignals(False)
        self.w_x_spin.blockSignals(False)
        self.w_y_spin.blockSignals(False)

        # Clear and rebuild dynamic parameters
        while self.params_layout.count():
            child = self.params_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        
        # Add common and specific parameters based on widget type
        self._add_dynamic_param(index, "font_size", "int", w_conf.get("font_size", 14), 8, 100)
        
        if w_conf["type"] == "text":
            self._add_dynamic_param(index, "text", "str", w_conf.get("text", "System Active"))
        elif w_conf["type"] == "weather":
            self._add_dynamic_param(index, "city", "str", w_conf.get("city", "Kyiv"))
            self._add_dynamic_param(index, "temp", "int", w_conf.get("temp", 22), -50, 50)
            combo = self._add_dynamic_param(index, "condition", "list", w_conf.get("condition", "Sunny"))
            if combo: combo.addItems(["Sunny", "Cloudy", "Rainy"])
        elif w_conf["type"] == "clock":
            self._add_dynamic_param(index, "time_format", "str", w_conf.get("time_format", "HH:mm"))
            self._add_dynamic_param(index, "date_format", "str", w_conf.get("date_format", "ddd, d MMM"))

    def _add_dynamic_param(self, widget_index, key, p_type, current_val, min_v=0, max_v=1000):
        if p_type == "int":
            widget = QSpinBox()
            widget.setRange(min_v, max_v)
            widget.setValue(current_val)
            # Використовуємо partial для передачі поточного індексу
            from functools import partial
            widget.valueChanged.connect(partial(self._update_widget_param, widget_index, key))
        elif p_type == "str":
            widget = QLineEdit()
            widget.setText(str(current_val))
            from functools import partial
            widget.textChanged.connect(partial(self._update_widget_param, widget_index, key))
        elif p_type == "list":
            widget = QComboBox()
            widget.setCurrentText(current_val)
            from functools import partial
            widget.currentTextChanged.connect(partial(self._update_widget_param, widget_index, key))
            
        self.params_layout.addRow(f"{key.replace('_', ' ').title()}:", widget)
        return widget

    def _update_widget_param(self, index, key, value):
        if index < len(self.config["widgets"]):
            self.config["widgets"][index][key] = value

    def _on_prop_changed(self):
        index = self.widgets_list.currentRow()
        if index < 0 or index >= len(self.config["widgets"]):
            return
            
        w_conf = self.config["widgets"][index]
        w_conf["anchor"] = self.anchor_combo.currentText()
        w_conf["x"] = self.w_x_spin.value()
        w_conf["y"] = self.w_y_spin.value()
        
    def _refresh_preset_combo(self):
        self.preset_combo.blockSignals(True)
        self.preset_combo.clear()
        self.preset_combo.addItem("-- Select Preset --")
        self.preset_combo.addItems(sorted(self.presets.keys()))
        self.preset_combo.blockSignals(False)

    def _on_bg_changed(self):
        self.config["background"]["type"] = self.bg_type_combo.currentText()
        self.config["background"]["path"] = self.bg_path_edit.text()
        self.view.set_background(self.config["background"])

    def _overwrite_current_preset(self):
        name = self.preset_combo.currentText()
        if name in self.presets:
            reply = QMessageBox.question(self, 'Overwrite Preset', f"Overwrite existing preset '{name}'?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.Yes:
                config_copy = json.loads(json.dumps(self.config)) # Deep copy
                if self._save_preset_to_folder(name, config_copy):
                    self.presets[name] = config_copy
                    QMessageBox.information(self, "Success", f"Preset '{name}' updated!")
        else:
            QMessageBox.warning(self, "Warning", "Select a preset to overwrite or use 'Save As New'")

    def _save_new_preset(self):
        name, ok = QInputDialog.getText(self, "Save Preset", "Enter preset name:")
        if ok and name:
            config_copy = json.loads(json.dumps(self.config)) # Deep copy
            if self._save_preset_to_folder(name, config_copy):
                self.presets[name] = config_copy
                self._refresh_preset_combo()
                self.preset_combo.setCurrentText(name)

    def _delete_preset(self):
        name = self.preset_combo.currentText()
        if name in self.presets:
            reply = QMessageBox.question(self, 'Delete Preset', f"Delete preset '{name}'?",
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.Yes:
                if self._delete_preset_from_folder(name):
                    del self.presets[name]
                    self._refresh_preset_combo()

    def _on_preset_selected(self, index):
        if index <= 0: return # Skip placeholder
        
        name = self.preset_combo.currentText()
        if name in self.presets:
            self.config = json.loads(json.dumps(self.presets[name])) # Deep copy
            self._update_ui_from_config()

    def _update_ui_from_config(self):
        # Update main effect
        self.main_effect_combo.setCurrentText(self.config.get("effect", "none"))
        
        # Update background
        bg = self.config.get("background", {"type": "none", "path": ""})
        self.bg_type_combo.blockSignals(True)
        self.bg_path_edit.blockSignals(True)
        self.bg_type_combo.setCurrentText(bg.get("type", "none"))
        self.bg_path_edit.setText(bg.get("path", ""))
        self.bg_type_combo.blockSignals(False)
        self.bg_path_edit.blockSignals(False)
        self.view.set_background(bg)
        
        # Update playlist
        self.playlist_list.blockSignals(True)
        self.playlist_list.clearSelection()
        playlist = self.config.get("effects_playlist", [])
        for i in range(self.playlist_list.count()):
            item = self.playlist_list.item(i)
            if item.text() in playlist:
                item.setSelected(True)
        self.playlist_list.blockSignals(False)
        
        self.interval_spin.setValue(self.config.get("playlist_interval", 30000))
        
        # Update widgets list and scene
        self.widgets_list.clear()
        self.scene.clear()
        
        # Додаємо червону рамку по краях екрану (1920x1080)
        border = QGraphicsRectItem(0, 0, 1920, 1080)
        border.setPen(QPen(QColor(255, 0, 0), 4))
        border.setZValue(1000) # Завжди зверху
        border.setAcceptedMouseButtons(Qt.NoButton) # Не перехоплює кліки миші
        self.scene.addItem(border)

        for i, w_conf in enumerate(self.config.get("widgets", [])):
            w_type = w_conf.get("type", "unknown")
            self.widgets_list.addItem(f"{w_type} ({w_conf.get('anchor', 'top-left')})")
            item = DraggableWidget(w_type, w_conf, self, i)
            self.scene.addItem(item)
            
        # Reset effect in view
        self._on_effect_changed(self.config.get("effect", "none"))

    def _rebuild_scene(self):
        # This is now part of _update_ui_from_config
        pass

    def _load_current_config(self):
        if os.path.exists("config.json"):
            try:
                with open("config.json", "r", encoding="utf-8") as f:
                    self.config = json.load(f)
                self._update_ui_from_config()
                # Set initial effect for preview
                self._on_effect_changed(self.config.get("effect", "glitch"))
            except Exception as e:
                print(f"Error loading config: {e}")

    def _update_config_from_ui(self):
        self.config["background"]["type"] = self.bg_type_combo.currentText()
        self.config["background"]["path"] = self.bg_path_edit.text()
        self.config["effect"] = self.main_effect_combo.currentText()
        self.config["playlist_interval"] = self.interval_spin.value()
        self.config["effects_playlist"] = [item.text() for item in self.playlist_list.selectedItems()]
        
        # Переконуємося, що властивості поточного віджета збережені
        self._on_prop_changed()

    def on_widget_moved(self, index):
        if index >= 0:
            w_conf = self.config["widgets"][index]
            self.w_x_spin.blockSignals(True)
            self.w_y_spin.blockSignals(True)
            self.w_x_spin.setValue(w_conf["x"])
            self.w_y_spin.setValue(w_conf["y"])
            self.w_x_spin.blockSignals(False)
            self.w_y_spin.blockSignals(False)

    def _browse_bg(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Background", "", "Images/Videos (*.jpg *.png *.gif *.mp4 *.avi)")
        if file_path:
            # Спробуємо зробити шлях відносним
            try:
                rel_path = os.path.relpath(file_path, os.getcwd())
                if not rel_path.startswith(".."):
                    file_path = rel_path
            except ValueError:
                pass
            
            self.bg_path_edit.setText(file_path)
            self._on_bg_changed()

    def _add_widget(self):
        w_type = self.add_widget_combo.currentText()
        w_conf = {"type": w_type, "anchor": "top-left", "x": 100, "y": 100}
        self.config["widgets"].append(w_conf)
        self._update_ui_from_config()
        self.widgets_list.setCurrentRow(len(self.config["widgets"]) - 1)

    def _remove_widget(self):
        selected = self.widgets_list.currentRow()
        if selected >= 0:
            self.config["widgets"].pop(selected)
            self._update_ui_from_config()
            # Restore selection if possible
            new_count = self.widgets_list.count()
            if new_count > 0:
                self.widgets_list.setCurrentRow(min(selected, new_count - 1))

    def _save_config(self):
        self._update_config_from_ui()
        try:
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4)
            QMessageBox.information(self, "Success", "Main configuration saved to config.json!")
            self.save_btn.setText("Saved!")
            QTimer.singleShot(2000, lambda: self.save_btn.setText("Save Config"))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save config: {e}")
            print(f"Error saving config: {e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    editor = ConfigEditor()
    editor.show()
    sys.exit(app.exec())
