from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QHBoxLayout
from PyQt6.QtCore import QTimer
import time
import math


def calculate_distance(lat1, lon1, lat2, lon2):
    """
    Calculate distance between two points on Earth using Haversine formula.
    Returns distance in miles.
    """
    # Radius of Earth in miles
    R = 3958.8
    
    # Convert to radians
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    # Haversine formula
    a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    distance = R * c
    return distance


class AircraftDetailDialog(QDialog):
    def __init__(self, icao, decoder, parent=None):
        super().__init__(parent)
        self.icao = icao
        self.decoder = decoder
        self.parent_tab = parent  # Store reference to ADSBTab for home location
        
        self.setWindowTitle(f"Aircraft Details - {icao}")
        self.setMinimumWidth(350)
        
        layout = QVBoxLayout(self)
        
        # Create labels
        self.lbl_icao = QLabel()
        self.lbl_callsign = QLabel()
        self.lbl_lat = QLabel()
        self.lbl_lon = QLabel()
        self.lbl_alt = QLabel()
        self.lbl_distance = QLabel()
        self.lbl_speed = QLabel()
        
        layout.addWidget(self.lbl_icao)
        layout.addWidget(self.lbl_callsign)
        layout.addWidget(self.lbl_lat)
        layout.addWidget(self.lbl_lon)
        layout.addWidget(self.lbl_alt)
        layout.addWidget(self.lbl_distance)
        layout.addWidget(self.lbl_speed)
        
        # Timer for updates
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_info)
        self.timer.start(1000)  # Update every second
        
        self.update_info()
    
    def update_info(self):
        if self.icao in self.decoder.aircrafts:
            ac = self.decoder.aircrafts[self.icao]
            
            self.lbl_icao.setText(f"<b>ICAO:</b> {self.icao}")
            
            callsign = ac.get("callsign", "")
            self.lbl_callsign.setText(f"<b>Callsign:</b> {callsign if callsign else 'Unknown'}")
            
            lat = ac.get("lat", 0)
            lon = ac.get("lon", 0)
            self.lbl_lat.setText(f"<b>Latitude:</b> {lat:.6f}°" if lat != 0 else "<b>Latitude:</b> Waiting...")
            self.lbl_lon.setText(f"<b>Longitude:</b> {lon:.6f}°" if lon != 0 else "<b>Longitude:</b> Waiting...")
            
            alt = ac.get("alt", 0)
            self.lbl_alt.setText(f"<b>Altitude:</b> {alt:,} ft" if alt > 0 else "<b>Altitude:</b> Unknown")
            
            # Calculate distance from user's location
            if lat != 0 and lon != 0 and hasattr(self.parent_tab, 'home_lat'):
                distance_miles = calculate_distance(
                    self.parent_tab.home_lat, 
                    self.parent_tab.home_lon,
                    lat, 
                    lon
                )
                self.lbl_distance.setText(f"<b>Distance:</b> {distance_miles:.2f} miles from you")
            else:
                self.lbl_distance.setText(f"<b>Distance:</b> Calculating...")
            
            # Placeholder for speed (not implemented yet)
            self.lbl_speed.setText(f"<b>Speed:</b> N/A")
        else:
            # Aircraft no longer in dataset
            self.timer.stop()
            self.lbl_icao.setText(f"<b>ICAO:</b> {self.icao} (Lost)")
    
    def closeEvent(self, event):
        self.timer.stop()
        event.accept()
