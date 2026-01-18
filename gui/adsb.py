from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
                             QPushButton, QHBoxLayout, QHeaderView, QSplitter, QSlider, QLabel, QDialog)
from PyQt6.QtCore import QTimer, Qt
import pyqtgraph as pg
import numpy as np
import time

class ADSNDecoder:
    def __init__(self):
        self.aircrafts = {} # ICAO -> {callsign, lat, lon, alt, last_seen, history: [], cpr_even: None, cpr_odd: None}
    
    def store_cpr_frame(self, icao, f_flag, lat_enc, lon_enc):
        """
        f_flag: 0 = Even, 1 = Odd
        """
        if icao not in self.aircrafts:
            self.aircrafts[icao] = {
                "icao": icao, "lat": 0, "lon": 0, "callsign": "", "history": [],
                "cpr_even": None, "cpr_odd": None
            }
            
        ac = self.aircrafts[icao]
        
        from core.cpr import decode_cpr
        
        if f_flag == 0:
            ac["cpr_even"] = (lat_enc, lon_enc, time.time())
        else:
            ac["cpr_odd"] = (lat_enc, lon_enc, time.time())
            
        # Try decode if we have both recent
        if ac["cpr_even"] and ac["cpr_odd"]:
            # Check timestamps (should be close)
            # Simplified: just decode
            lat0, lon0 = ac["cpr_even"][0], ac["cpr_even"][1]
            lat1, lon1 = ac["cpr_odd"][0], ac["cpr_odd"][1]
            
            lat, lon = decode_cpr(lat0, lon0, lat1, lon1)
            
            if lat is not None and lon is not None:
                self.update_aircraft(icao, lat, lon, 0, ac["callsign"])

    def update_aircraft(self, icao, lat, lon, alt, callsign=""):
        if icao not in self.aircrafts:
            self.aircrafts[icao] = {
                "icao": icao, 
                "lat": lat, "lon": lon, "alt": alt, "callsign": callsign,
                "history": [],
                "cpr_even": None, "cpr_odd": None
            }
        
        ac = self.aircrafts[icao]
        if lat != 0: ac["lat"] = lat
        if lon != 0: ac["lon"] = lon
        if alt != 0: ac["alt"] = alt
        if callsign: ac["callsign"] = callsign
        
        if lat != 0 and lon != 0:
            ac["history"].append((lat, lon))
            if len(ac["history"]) > 100:
                ac["history"].pop(0)

class ADSBTab(QWidget):
    def __init__(self, device):
        super().__init__()
        self.device = device
        # In a real app, we would launch `dump1090` and parse its output (port 30003 or stdout)
        # Detailed DSP for 1090MHz in Python is hard.
        # We will prepare this structure to accept data.
        self.decoder = ADSNDecoder()
        self.is_running = False
        
        # Get user's real location
        self.get_user_location()
        
        self.init_ui()
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_loop)
        
        # Location update timer (every 10 seconds)
        self.location_timer = QTimer()
        self.location_timer.timeout.connect(self.get_user_location)
        # self.location_timer.start(10000)  # Only start when tracking begins

        # Map plot data containers
        self.scatters = {} # icao -> ScatterPlotItem
        self.texts = {} # icao -> TextItem
        self.aircraft_icao_list = [] # For click handling

    def get_user_location(self):
        """Get user's current location using geocoder"""
        try:
            import geocoder
            g = geocoder.ip('me')
            if g.ok and g.latlng:
                self.home_lat, self.home_lon = g.latlng
                print(f"Location updated: {self.home_lat}, {self.home_lon}")
            else:
                # Fallback to default (NYC)
                self.home_lat = 40.7128
                self.home_lon = -74.0060
        except Exception as e:
            print(f"Could not get location: {e}")
            # Fallback to default (NYC)
            self.home_lat = 40.7128
            self.home_lon = -74.0060
    
    def init_ui(self):
        layout = QVBoxLayout(self)

        # Controls
        controls = QHBoxLayout()
        self.btn_start = QPushButton("Start Tracking (Real)")
        self.btn_start.setCheckable(True)
        self.btn_start.clicked.connect(self.toggle_tracking)
        controls.addWidget(self.btn_start)
        
        # Gain Controls
        gain_layout = QVBoxLayout()
        self.lna_slider = QSlider(Qt.Orientation.Horizontal)
        self.lna_slider.setRange(0, 40)
        self.lna_slider.setValue(40)  # Max gain for ADS-B
        self.lna_slider.setToolTip("LNA Gain (Higher = More Sensitive)")
        self.lna_slider.valueChanged.connect(self.on_gain_changed)
        gain_layout.addWidget(QLabel("LNA Gain"))
        gain_layout.addWidget(self.lna_slider)
        controls.addLayout(gain_layout)

        controls.addStretch()
        layout.addLayout(controls)

        # Splitter for Table and Map
        splitter = QSplitter(Qt.Orientation.Vertical)
        layout.addWidget(splitter)

        # Map Container (with Zoom Buttons)
        map_container = QWidget()
        map_layout = QVBoxLayout(map_container)
        map_layout.setContentsMargins(0,0,0,0)
        
        # Zoom Toolbar
        zoom_layout = QHBoxLayout()
        btn_zoom_in = QPushButton("Zoom In")
        btn_zoom_in.clicked.connect(self.zoom_in)
        btn_zoom_out = QPushButton("Zoom Out")
        btn_zoom_out.clicked.connect(self.zoom_out)
        btn_auto = QPushButton("Auto Scale")
        btn_auto.clicked.connect(lambda: self.map_widget.autoRange())
        
        zoom_layout.addWidget(btn_zoom_in)
        zoom_layout.addWidget(btn_zoom_out)
        zoom_layout.addWidget(btn_auto)
        zoom_layout.addStretch()
        
        map_layout.addLayout(zoom_layout)
        
        # Map Widget
        self.map_widget = pg.PlotWidget(title="Aircraft Radar (Relative Lat/Lon)")
        self.map_widget.setAspectLocked(True)
        self.map_widget.showGrid(x=True, y=True)
        self.map_widget.setLabel('bottom', "Longitude")
        self.map_widget.setLabel('left', "Latitude")
        
        # Home Marker (will be set by get_user_location)
        if not hasattr(self, 'home_lat'):
            self.home_lat = 40.7128
            self.home_lon = -74.0060
        home_scatter = pg.ScatterPlotItem(x=[self.home_lon], y=[self.home_lat], symbol='+', pen='g', brush='g', size=15)
        self.map_widget.addItem(home_scatter)
        
        map_layout.addWidget(self.map_widget)
        
        # Add container to splitter
        splitter.addWidget(map_container)

        # Signal Strength
        self.signal_bar = pg.PlotWidget(title="Signal Strength")
        self.signal_bar.setMaximumHeight(100)
        self.signal_bar.setYRange(0, 1)
        self.signal_curve = self.signal_bar.plot()
        splitter.addWidget(self.signal_bar)

        # Table (Bottom)
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ICAO", "Callsign", "Lat", "Lon", "Altitude"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        splitter.addWidget(self.table)
        
        # Set initial sizes
        splitter.setSizes([400, 200])

    def on_gain_changed(self):
        if self.device.is_open():
            self.device.set_lna_gain(self.lna_slider.value())
            # VGA usually tracks or is separate, simplifying to LNA for now often helps.

    def toggle_tracking(self):
        if self.btn_start.isChecked():
            if not self.device.is_open():
                self.device.open()
            
            # For real ADS-B, we typically need to run a known decoder like dump1090
            # and read its stream.
            # Implementing a full Mode S decoder in Python here is huge.
            # We will assume we are receiving "Decoded" packets from an external process or stream 
            # if we were fully implementing.
            # However, since I must remove "Mock", I will add code to TRY to read from the device
            # using our raw driver, but acknowledge that raw IQ -> ADSB frames is non-trivial.
            # So I will tune the radio, and if we were parsing, we'd do it here.
            
            self.device.set_frequency(1090e6)
            self.device.set_sample_rate(2e6) # Standard ADS-B rate
            
            # Set optimal gains for ADS-B reception
            self.device.set_lna_gain(self.lna_slider.value())  # Use slider value
            self.device.set_vga_gain(20)  # VGA gain for better sensitivity
            self.device.set_amp_enable(True)  # Enable RF amplifier
            
            self.is_running = True
            self.btn_start.setText("Stop Tracking")
            self.timer.start(50)  # Faster updates (50ms instead of 100ms)
            self.location_timer.start(10000) # Start location updates when tracking
        else:
            self.is_running = False
            self.btn_start.setText("Start Tracking")
            self.timer.stop()
            self.location_timer.stop() # Stop location updates when idle
            self.device.stop_stream()

    def update_loop(self):
        if not self.is_running:
            return

        # 1. Real Data Acquisition
        # Read 131,072 samples (~65ms at 2MSps)
        # 50ms loop interval means we capture the full stream with some overlap.
        samples = self.device.read_samples(131072)
        
        if len(samples) > 0:
            # Show signal strength (time domain magnitude)
            # Just take first few samples to show "activity"
            mag = np.abs(samples)
            if len(mag) > 500:
                self.signal_curve.setData(mag[:500])
            
            # 2. Preamble Detection & Decoding
            from core.dsp import detect_mode_s_preamble, decode_mode_s
            peaks = detect_mode_s_preamble(mag)
            
            if len(peaks) > 0:
                self.signal_bar.setTitle(f"Signal Strength - {len(peaks)} Preambles | Decoding...")
                
                # Attempt decode
                msgs = decode_mode_s(mag, peaks)
                if msgs:
                     for m in msgs:
                         icao = m['icao']
                         tc = m.get('tc', 0)
                         payload = m.get('payload', [])
                         
                         alt_val = 0
                         
                         # Parse Position Frames (TC 9-18)
                         if 9 <= tc <= 18:
                             # Altitude (Bits 9-20 -> Index 8-19)
                             # Q-bit is at bit 16 (Index 15)
                             if len(payload) >= 56:
                                 # Decode Altitude
                                 # We extract 12 bits
                                 alt_bits = payload[8:20]
                                 q_bit = payload[15] # Index 15 is Q bit
                                 
                                 # Remove Q bit for value calculation
                                 val_bits = []
                                 for i, b in enumerate(alt_bits):
                                     if i != 7: # Skip Q bit (Index 7 relative to 8)
                                         val_bits.append(b)
                                 
                                 raw_alt = 0
                                 for b in val_bits:
                                     raw_alt = (raw_alt << 1) | b
                                     
                                 if q_bit == 1:
                                     alt_val = raw_alt * 25 - 1000
                                 else:
                                     alt_val = raw_alt * 100 # Gillham encoded (simplified)
                                 
                                 # CPR
                                 f_flag = payload[21]
                                 lat_cpr = 0
                                 for b in payload[22:39]:
                                     lat_cpr = (lat_cpr << 1) | b
                                 lon_cpr = 0
                                 for b in payload[39:56]:
                                     lon_cpr = (lon_cpr << 1) | b
                                     
                                 self.decoder.store_cpr_frame(icao, f_flag, lat_cpr, lon_cpr)

                         # Parse Identification Frames (TC 1-4)
                         elif 1 <= tc <= 4:
                             if len(payload) >= 56:
                                 char_bits = payload[8:56]
                                 callsign = ""
                                 charmap = "#ABCDEFGHIJKLMNOPQRSTUVWXYZ#####_###############0123456789######"
                                 for i in range(8):
                                     val = 0
                                     for b in char_bits[i*6 : (i+1)*6]:
                                         val = (val << 1) | b
                                     if 0 <= val < 64:
                                         callsign += charmap[val]
                                 callsign = callsign.replace('#', '').strip()
                                 self.decoder.update_aircraft(icao, 0, 0, 0, callsign=callsign)

                         # Update ICAO seen
                         self.decoder.update_aircraft(icao, 0, 0, alt_val, callsign="")
                         
                     self.signal_bar.setTitle(f"Sig: {len(peaks)} Peaks | Decoded {len(msgs)} Msgs | {len(self.decoder.aircrafts)} Planes")
                else:
                     self.signal_bar.setTitle(f"Signal Strength - {len(peaks)} Detects (Weak Signal)")
            else:
                self.signal_bar.setTitle("Signal Strength - Scanning...")
        
        self.update_ui()

    def update_ui(self):
        # Update Table
        self.table.setRowCount(0) # Clear for simplicity or optimize later
        
        row = 0
        for icao, ac in self.decoder.aircrafts.items():
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(icao))
            self.table.setItem(row, 1, QTableWidgetItem(ac.get("callsign", "")))
            
            lat = ac.get('lat', 0)
            lon = ac.get('lon', 0)
            lat_txt = f"{lat:.4f}" if lat != 0 else "Wait..."
            lon_txt = f"{lon:.4f}" if lon != 0 else "Wait..."
            
            # Check debug status for "Wait"
            status = ""
            if lat == 0:
                has_even = ac.get("cpr_even") is not None
                has_odd = ac.get("cpr_odd") is not None
                if has_even and not has_odd: status = " (Need Odd)"
                elif has_odd and not has_even: status = " (Need Even)"
                elif not has_odd and not has_even: status = " (Need Pos)"
            
            if status:
                lat_txt += status
            
            self.table.setItem(row, 2, QTableWidgetItem(lat_txt))
            self.table.setItem(row, 3, QTableWidgetItem(lon_txt))
            
            # Altitude
            alt = ac.get("alt", 0)
            alt_txt = f"{alt} ft" if alt > 0 else "Active"
            self.table.setItem(row, 4, QTableWidgetItem(alt_txt))
            row += 1
            
        # Update Map - Clear old items except home marker
        # Store home position
        home_items = []
        for item in self.map_widget.items():
            if isinstance(item, pg.ScatterPlotItem):
                # Check if it's the home marker by position
                data = item.data
                if len(data) > 0 and abs(data['x'][0] - self.home_lon) < 0.0001:
                    home_items.append(item)
        
        self.map_widget.clear()
        
        # Re-add home
        home_scatter = pg.ScatterPlotItem(x=[self.home_lon], y=[self.home_lat], symbol='+', pen='g', brush='g', size=15)
        self.map_widget.addItem(home_scatter)

        # Draw each aircraft individually with callsign
        for icao, ac in self.decoder.aircrafts.items():
            lat = ac.get('lat', 0)
            lon = ac.get('lon', 0)
            
            if lat != 0 and lon != 0:
                # Create individual scatter for this aircraft
                scatter = pg.ScatterPlotItem(
                    x=[lon], 
                    y=[lat], 
                    pen=pg.mkPen(None),
                    brush=pg.mkBrush(0, 255, 0, 200),
                    symbol='t',
                    size=12,
                    pxMode=True
                )
                
                # Store ICAO for click handling
                scatter.aircraft_icao = icao
                
                # Connect click signal with proper handler
                def make_click_handler(scatter_item):
                    def handler(plot, points):
                        # Get ICAO from the scatter object, not from the signal
                        if hasattr(scatter_item, 'aircraft_icao'):
                            self.show_aircraft_detail(scatter_item.aircraft_icao)
                    return handler
                
                scatter.sigClicked.connect(make_click_handler(scatter))
                
                # Store reference
                self.scatters[icao] = scatter
                self.map_widget.addItem(scatter)
                
                # Add callsign text label with connecting line
                callsign = ac.get("callsign", "")
                if callsign:
                    # Calculate label position (above aircraft)
                    label_offset = 0.015  # degrees
                    label_lat = lat + label_offset
                    
                    # Draw line from aircraft to label
                    line = pg.PlotCurveItem(
                        x=[lon, lon],
                        y=[lat, label_lat],
                        pen=pg.mkPen(color=(0, 255, 0, 100), width=1)
                    )
                    self.map_widget.addItem(line)
                    
                    # Add text label
                    text_item = pg.TextItem(
                        text=callsign, 
                        color=(0, 255, 0), 
                        anchor=(0.5, 1.0),
                        border=None,
                        fill=None
                    )
                    text_item.setPos(lon, label_lat)
                    self.map_widget.addItem(text_item)
                    self.texts[icao] = text_item
    

    
    def show_aircraft_detail(self, icao):
        """Show detail dialog for clicked aircraft"""
        from gui.aircraft_detail_dialog import AircraftDetailDialog
        dialog = AircraftDetailDialog(icao, self.decoder, self)
        dialog.exec()

    def zoom_in(self):
        self.map_widget.plotItem.getViewBox().scaleBy((0.7, 0.7))

    def zoom_out(self):
        self.map_widget.plotItem.getViewBox().scaleBy((1.3, 1.3))

    def stop(self):
        if self.btn_start.isChecked():
            self.btn_start.setChecked(False)
            self.toggle_tracking()

