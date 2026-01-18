"""
Map tile provider for displaying OpenStreetMap background in pyqtgraph
"""
import numpy as np
import urllib.request
import math
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtCore import QThread, pyqtSignal
import pyqtgraph as pg


def lat_lon_to_tile(lat, lon, zoom):
    """Convert lat/lon to tile coordinates"""
    lat_rad = math.radians(lat)
    n = 2.0 ** zoom
    x_tile = int((lon + 180.0) / 360.0 * n)
    y_tile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return x_tile, y_tile


def tile_to_lat_lon(x_tile, y_tile, zoom):
    """Convert tile coordinates to lat/lon"""
    n = 2.0 ** zoom
    lon = x_tile / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * y_tile / n)))
    lat = math.degrees(lat_rad)
    return lat, lon


class MapTileLoader(QThread):
    """Background thread for loading map tiles"""
    tile_loaded = pyqtSignal(object, int, int)  # image, x_tile, y_tile
    
    def __init__(self, tiles_to_load, zoom):
        super().__init__()
        self.tiles_to_load = tiles_to_load
        self.zoom = zoom
        
    def run(self):
        for x_tile, y_tile in self.tiles_to_load:
            try:
                # Use dark CartoDB tiles (free, no API key needed)
                url = f"https://cartodb-basemaps-a.global.ssl.fastly.net/dark_all/{self.zoom}/{x_tile}/{y_tile}.png"
                
                # Add user agent to avoid blocking
                req = urllib.request.Request(url, headers={'User-Agent': 'HackGUI/1.0'})
                
                with urllib.request.urlopen(req, timeout=5) as response:
                    data = response.read()
                    
                # Convert to QImage
                image = QImage()
                image.loadFromData(data)
                
                self.tile_loaded.emit(image, x_tile, y_tile)
            except Exception as e:
                print(f"Failed to load tile {x_tile},{y_tile}: {e}")


class MapTileBackground:
    """Manages map tile background for pyqtgraph PlotWidget"""
    
    def __init__(self, plot_widget):
        self.plot_widget = plot_widget
        self.zoom = 10  # Default zoom level
        self.tile_items = {}  # (x_tile, y_tile) -> ImageItem
        self.loader = None
        
    def update_tiles(self, center_lat, center_lon, zoom=10):
        """Update map tiles based on current view"""
        self.zoom = zoom
        
        # Get visible range
        view_range = self.plot_widget.viewRange()
        lon_min, lon_max = view_range[0]
        lat_min, lat_max = view_range[1]
        
        # Calculate tile range
        x_min, y_max = lat_lon_to_tile(lat_min, lon_min, zoom)
        x_max, y_min = lat_lon_to_tile(lat_max, lon_max, zoom)
        
        # Expand slightly to cover edges
        x_min -= 1
        x_max += 1
        y_min -= 1
        y_max += 1
        
        # Generate list of tiles to load
        tiles_to_load = []
        for x in range(x_min, x_max + 1):
            for y in range(y_min, y_max + 1):
                if (x, y) not in self.tile_items:
                    tiles_to_load.append((x, y))
        
        # Load tiles in background
        if tiles_to_load and (self.loader is None or not self.loader.isRunning()):
            self.loader = MapTileLoader(tiles_to_load, zoom)
            self.loader.tile_loaded.connect(self.on_tile_loaded)
            self.loader.start()
    
    def on_tile_loaded(self, image, x_tile, y_tile):
        """Handle loaded tile"""
        if (x_tile, y_tile) in self.tile_items:
            return  # Already loaded
        
        # Get tile bounds in lat/lon
        lat_top, lon_left = tile_to_lat_lon(x_tile, y_tile, self.zoom)
        lat_bottom, lon_right = tile_to_lat_lon(x_tile + 1, y_tile + 1, self.zoom)
        
        # Convert to pixmap
        from PyQt6.QtWidgets import QGraphicsPixmapItem
        pixmap = QPixmap.fromImage(image)
        
        # Create pixmap item
        pixmap_item = QGraphicsPixmapItem(pixmap)
        pixmap_item.setZValue(-10)  # Behind other items
        pixmap_item.setOpacity(0.6)
        
        # Calculate scale and position
        # Tile is 256x256 pixels, need to scale to lat/lon range
        width_deg = lon_right - lon_left
        height_deg = lat_top - lat_bottom
        
        # Scale the pixmap
        scale_x = width_deg / 256.0
        scale_y = height_deg / 256.0
        
        pixmap_item.setScale(scale_x)  # This sets both x and y
        pixmap_item.setTransformOriginPoint(0, 0)
        
        # Position it (note: y-axis is inverted in graphics coordinates)
        pixmap_item.setPos(lon_left, lat_bottom)
        
        # Flip vertically because image coordinates are top-down but map is bottom-up
        from PyQt6.QtGui import QTransform
        transform = QTransform()
        transform.scale(scale_x, -scale_y)  # Negative y to flip
        transform.translate(0, -256)  # Adjust after flip
        pixmap_item.setTransform(transform)
        pixmap_item.setPos(lon_left, lat_top)
        
        self.plot_widget.addItem(pixmap_item)
        self.tile_items[(x_tile, y_tile)] = pixmap_item
        
        print(f"Loaded tile {x_tile},{y_tile} at lat:{lat_bottom:.4f}-{lat_top:.4f}, lon:{lon_left:.4f}-{lon_right:.4f}")
    
    def clear(self):
        """Clear all tiles"""
        for item in self.tile_items.values():
            self.plot_widget.removeItem(item)
        self.tile_items.clear()
