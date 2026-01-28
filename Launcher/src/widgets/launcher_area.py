from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPixmap, QPalette, QBrush
from src.config import GRID_SIZE, MARGIN
from src.widgets.tile import TileWidget
import json, os

class LauncherArea(QWidget):
    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setMinimumSize(400, 400)
        self.setObjectName("LauncherArea")
        self.setAttribute(Qt.WA_StyledBackground)
        # Робимо область прозорою за замовчуванням
        self.setStyleSheet("#LauncherArea { background: transparent; }")
        self.tiles = []
        self.tile_size = 120
        
    def resizeEvent(self, event):
        super().resizeEvent(event)

    @Slot(str)
    def set_background_image(self, path):
        """Цей метод тепер викликається через MainWindow для фіксованого фону."""
        pass

    @Slot(str)
    def set_background_color(self, color):
        """Цей метод тепер викликається через MainWindow для фіксованого фону."""
        pass

    def filter_tiles(self, search_text):
        search_text = search_text.lower()
        for tile in self.tiles:
            # Load config to check if it's hidden
            is_hidden = False
            if tile.config_path and os.path.exists(tile.config_path):
                try:
                    with open(tile.config_path, "r", encoding="utf-8") as f:
                        config = json.load(f)
                        is_hidden = config.get("hidden", False)
                except:
                    pass
            
            # Show if matches search OR (it's not hidden and search is empty)
            if search_text:
                if search_text in tile.name.lower():
                    tile.show()
                else:
                    tile.hide()
            else:
                if is_hidden:
                    tile.hide()
                else:
                    tile.show()

    def set_tile_size(self, size):
        self.tile_size = size
        for tile in self.tiles:
            tile.set_size(size)
        # Update layout after size change
        self.reorganize_tiles()

    def reorganize_tiles(self):
        # We don't want to snap to a strict grid if user moved them, 
        # but we should at least ensure they are moved according to new size logic if needed.
        # For now, let's just make sure they stay within bounds or keep their relative positions.
        pass

    def add_tile(self, name, color="#3498db", icon="🚀", config_path=None, grid_pos=None):
        tile = TileWidget(name, color, icon, config_path)
        tile.set_size(self.tile_size)
        tile.edit_requested.connect(self.on_tile_edit_requested)
        self.tiles.append(tile)
        tile.setParent(self)
        
        # Determine position
        if grid_pos and isinstance(grid_pos, list) and len(grid_pos) == 2:
            x, y = grid_pos
        else:
            # Check if position is in config
            loaded_pos = None
            if config_path and os.path.exists(config_path):
                try:
                    with open(config_path, "r", encoding="utf-8") as f:
                        config = json.load(f)
                        loaded_pos = config.get("pos")
                except:
                    pass
            
            if loaded_pos and isinstance(loaded_pos, list) and len(loaded_pos) == 2:
                x, y = loaded_pos
            else:
                # Simple auto-placement
                count = len(self.tiles) - 1
                x = (count % 4) * GRID_SIZE + MARGIN
                y = (count // 4) * GRID_SIZE + MARGIN
                
                # Save auto-placed position to config
                if config_path and os.path.exists(config_path):
                    try:
                        with open(config_path, "r", encoding="utf-8") as f:
                            config = json.load(f)
                        config["pos"] = [x, y]
                        with open(config_path, "w", encoding="utf-8") as f:
                            json.dump(config, f, indent=4)
                    except:
                        pass
            
        tile.move(x, y)
        
        # Оновлюємо мінімальну висоту області, щоб працювала прокрутка
        self.update_min_height()
        
        # Check if tile should be hidden initially
        is_hidden = False
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                    is_hidden = config.get("hidden", False)
            except:
                pass
        
        if is_hidden:
            tile.hide()
        else:
            tile.show()
            
        return tile

    def update_min_height(self):
        """Оновлює мінімальну висоту області залежно від положення плиток."""
        max_y = 400
        for tile in self.tiles:
            bottom = tile.y() + tile.height() + MARGIN
            if bottom > max_y:
                max_y = bottom
        self.setMinimumHeight(max_y)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat("application/x-tile-id") or event.mimeData().hasUrls():
            event.accept()

    def dragMoveEvent(self, event):
        event.accept()

    def dragLeaveEvent(self, event):
        event.accept()

    def dropEvent(self, event):
        if event.mimeData().hasFormat("application/x-tile-id"):
            data = event.mimeData().data("application/x-tile-id")
            tile_ptr = int(bytes(data).decode())
            
            source_tile = next((t for t in self.findChildren(TileWidget) if id(t) == tile_ptr), None)
            
            if source_tile:
                pos = event.position().toPoint()
                grid_x = pos.x() // GRID_SIZE
                grid_y = pos.y() // GRID_SIZE
                
                snap_x = grid_x * GRID_SIZE + MARGIN
                snap_y = grid_y * GRID_SIZE + MARGIN
                
                source_tile.move(snap_x, snap_y)
                source_tile.show()
                
                # Оновлюємо висоту після перетягування
                self.update_min_height()
                
                # Save new position to config
                if source_tile.config_path and os.path.exists(source_tile.config_path):
                    try:
                        with open(source_tile.config_path, "r", encoding="utf-8") as f:
                            config = json.load(f)
                        config["pos"] = [snap_x, snap_y]
                        with open(source_tile.config_path, "w", encoding="utf-8") as f:
                            json.dump(config, f, indent=4)
                    except Exception as e:
                        print(f"Error saving tile position: {e}")

                if source_tile not in self.tiles:
                    self.tiles.append(source_tile)
                    
                event.acceptProposedAction()
        elif event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls:
                file_path = urls[0].toLocalFile()
                if os.path.exists(file_path):
                    from src.widgets.add_program_dialog import AddProgramDialog
                    # Get position for the new tile
                    pos = event.position().toPoint()
                    grid_x = pos.x() // GRID_SIZE
                    grid_y = pos.y() // GRID_SIZE
                    snap_pos = [grid_x * GRID_SIZE + MARGIN, grid_y * GRID_SIZE + MARGIN]
                    
                    name = os.path.basename(file_path).split('.')[0].capitalize()
                    dialog = AddProgramDialog(self.window(), edit_data={
                        "name": name,
                        "path": file_path,
                        "args": "",
                        "workdir": os.path.dirname(file_path),
                        "color": "#3498db",
                        "icon": "🚀",
                        "pos": snap_pos
                    })
                    if dialog.exec():
                        data = dialog.get_data()
                        # Save config and add tile
                        config_name = f"{data['name'].lower().replace(' ', '_')}.json"
                        config_path = os.path.join("config", "programs", config_name)
                        
                        # Handle duplicate filenames
                        counter = 1
                        while os.path.exists(config_path):
                            config_path = os.path.join("config", "programs", f"{data['name'].lower().replace(' ', '_')}_{counter}.json")
                            counter += 1
                            
                        with open(config_path, "w", encoding="utf-8") as f:
                            json.dump(data, f, indent=4)
                        
                        self.add_tile(data["name"], data["color"], data["icon"], config_path, data["pos"])
                        event.acceptProposedAction()

    def remove_tile(self, tile):
        if tile in self.tiles:
            self.tiles.remove(tile)
        tile.deleteLater()

    def on_tile_edit_requested(self, tile):
        from src.widgets.add_program_dialog import AddProgramDialog
        
        # Load current data
        with open(tile.config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        dialog = AddProgramDialog(self.window(), edit_data=data)
        if dialog.exec():
            if dialog.delete_requested:
                # Delete config file
                if os.path.exists(tile.config_path):
                    os.remove(tile.config_path)
                self.remove_tile(tile)
            else:
                new_data = dialog.get_data()
                # Update config file
                with open(tile.config_path, "w", encoding="utf-8") as f:
                    json.dump(new_data, f, indent=4)
                
                # Update tile UI
                tile.name = new_data["name"]
                tile.color = new_data["color"]
                tile.icon_data = new_data["icon"]
                tile.name_label.setText(tile.name)
                tile.set_icon(tile.icon_data)
                tile.update_style()
                
                # Update visibility
                if new_data.get("hidden", False):
                    tile.hide()
                else:
                    tile.show()
