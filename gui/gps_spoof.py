from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QPushButton, QSlider, QGroupBox, 
                             QFormLayout, QMessageBox)
from PyQt6.QtCore import Qt, QProcess
import geocoder

class GPSSpoofTab(QWidget):
    def __init__(self, device):
        super().__init__()
        self.device = device
        self.process = None
        self.init_ui()
        self.check_initial_tool_status()

    def check_initial_tool_status(self):
        """Check if required tools are already installed on startup"""
        import shutil
        has_transfer = shutil.which("hackrf_transfer")
        has_sim = shutil.which("./gps-sdr-sim") or shutil.which("gps-sdr-sim")
        
        if not has_transfer:
            self.status_label.setText("Status: Missing 'hackrf_transfer'!")
        elif not has_sim:
            self.status_label.setText("Status: Ready (Tools need compilation)")
        else:
            self.status_label.setText("Status: Ready")

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Title / Description
        title = QLabel("GPS Spoofing / Simulator")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #ff5555;")
        layout.addWidget(title)
        
        self.status_label = QLabel("Status: Idle")
        self.status_label.setStyleSheet("color: #aaaaaa; font-style: italic;")
        layout.addWidget(self.status_label)

        # 1. Location Input
        loc_group = QGroupBox("Target Location")
        loc_layout = QFormLayout()
        
        self.address_input = QLineEdit()
        self.address_input.setPlaceholderText("Enter address (e.g. 1600 Pennsylvania Ave, DC)")
        self.btn_geocode = QPushButton("Search Address")
        self.btn_geocode.clicked.connect(self.geocode_address)
        
        self.lat_input = QLineEdit()
        self.lat_input.setPlaceholderText("Latitude (e.g. 38.8977)")
        self.lon_input = QLineEdit()
        self.lon_input.setPlaceholderText("Longitude (e.g. -77.0365)")
        
        loc_layout.addRow("Address:", self.address_input)
        loc_layout.addRow("", self.btn_geocode)
        loc_layout.addRow("Latitude:", self.lat_input)
        loc_layout.addRow("Longitude:", self.lon_input)
        loc_group.setLayout(loc_layout)
        layout.addWidget(loc_group)

        # 2. Radio Settings
        rf_group = QGroupBox("Radio Transmission")
        rf_layout = QFormLayout()
        
        self.tx_vga_slider = QSlider(Qt.Orientation.Horizontal)
        self.tx_vga_slider.setRange(0, 47)
        self.tx_vga_slider.setValue(35) # Slightly lower default to prevent distortion
        self.lbl_vga = QLabel("35 dB")
        self.tx_vga_slider.valueChanged.connect(lambda v: self.lbl_vga.setText(f"{v} dB"))
        
        self.amp_btn = QPushButton("Internal RF Amp (High Power)")
        self.amp_btn.setCheckable(True)
        self.amp_btn.setChecked(True)
        self.amp_btn.setStyleSheet("QPushButton:checked { background-color: #ff0000; color: white; }")
        
        self.bias_btn = QPushButton("Antenna Port Power (Bias-T)")
        self.bias_btn.setCheckable(True)
        self.bias_btn.setChecked(False)
        self.bias_btn.setStyleSheet("QPushButton:checked { background-color: #ffaa00; color: black; }")
        
        rf_layout.addRow("TX Gain (VGA):", self.tx_vga_slider)
        rf_layout.addRow("", self.lbl_vga)
        rf_layout.addRow("Amp:", self.amp_btn)
        rf_layout.addRow("Bias-T:", self.bias_btn)
        rf_group.setLayout(rf_layout)
        layout.addWidget(rf_group)

        # 2.5 Tips
        tips_group = QGroupBox("Expert Spoofing Tips")
        tips_layout = QVBoxLayout()
        tips = QLabel("• <b>AIRPLANE MODE:</b> You MUST enable this to block Wi-Fi/Cellular positioning.\n"
                      "• <b>EPHEMERIS:</b> GPS signals expire. If spoofing fails, you need a fresh 'brdc' file from NASA or a mirror.\n"
                      "• <b>GAIN:</b> If the phone is right next to the antenna, try LOWERING gain to 20-30dB to avoid 'blinding' it.\n"
                      "• <b>A-GPS:</b> Use an app like 'GPS Status & Toolbox' to 'Reset A-GPS' or 'Clear Cache' on your phone.")
        tips.setWordWrap(True)
        tips_layout.addWidget(tips)
        tips_group.setLayout(tips_layout)
        layout.addWidget(tips_group)

        # 3. Controls
        self.btn_start = QPushButton("START GPS SIMULATION")
        self.btn_start.setCheckable(True)
        self.btn_start.clicked.connect(self.toggle_spoofing)
        self.btn_start.setMinimumHeight(60)
        self.btn_start.setStyleSheet("font-weight: bold; font-size: 18px;")
        layout.addWidget(self.btn_start)
        
        layout.addStretch()

    def geocode_address(self):
        address = self.address_input.text()
        if not address: return
        self.status_label.setText("Geocoding...")
        try:
            # ArcGIS is generally more reliable for street addresses than OSM
            g = geocoder.arcgis(address)
            if g.ok:
                self.lat_input.setText(str(g.lat))
                self.lon_input.setText(str(g.lng))
                self.status_label.setText(f"Found: {g.address}")
            else:
                self.status_label.setText("Geocoding failed. Try Latitude/Longitude manually.")
                QMessageBox.warning(self, "Error", "Address not found.")
        except Exception as e:
            self.status_label.setText("Error geocoding.")
            QMessageBox.critical(self, "Error", str(e))

    def toggle_spoofing(self):
        if self.btn_start.isChecked():
            self.prepare_and_start()
        else:
            self.stop_spoofing()

    def prepare_and_start(self):
        # 1. Check for system dependencies
        import shutil, os, time
        
        # Check for hackrf_transfer (essential)
        if not shutil.which("hackrf_transfer"):
            QMessageBox.critical(self, "Missing Tool", 
                "The 'hackrf_transfer' command was not found.\n\n"
                "Please install the HackRF tools (e.g., 'brew install hackrf').")
            self.btn_start.setChecked(False)
            return

        has_sim = shutil.which("./gps-sdr-sim") or shutil.which("gps-sdr-sim")
        if not has_sim:
            if not shutil.which("gcc") or not shutil.which("git") or not shutil.which("curl"):
                QMessageBox.critical(self, "Missing Tool", 
                    "Required build tools ('gcc', 'git', or 'curl') were not found.")
                self.btn_start.setChecked(False)
                return
            self.setup_simulator_tool()
            return

        # 2. Check for ephemeris (brdc file) age
        # A fresh file is critical for phones to accept the spoof
        should_download = False
        if not os.path.exists("brdc_file"):
            should_download = True
        else:
            # Check if file is older than 24 hours
            file_age = time.time() - os.path.getmtime("brdc_file")
            if file_age > 86400: # 24 hours
                should_download = True
        
        if should_download:
            self.download_ephemeris()
            return

        # 3. Check for specific simulation file for this location
        lat = self.lat_input.text()
        lon = self.lon_input.text()
        if not lat or not lon:
            QMessageBox.warning(self, "Error", "Set location first.")
            self.btn_start.setChecked(False)
            return

        # Always re-generate if the location or ephemeris changed to ensure fresh time-sync
        self.generate_simulation(lat, lon)

    def setup_simulator_tool(self):
        self.status_label.setText("Setting up tools (compiling gps-sdr-sim)...")
        self.btn_start.setEnabled(False)
        
        # We'll clone and compile
        self.setup_proc = QProcess()
        self.setup_proc.finished.connect(self.on_setup_finished)
        
        script = "git clone --depth 1 https://github.com/osqzhu/gps-sdr-sim.git tool_src && " \
                 "cd tool_src && gcc gpssim.c -lm -O3 -o ../gps-sdr-sim && cd .. && rm -rf tool_src"
        
        self.setup_proc.start("sh", ["-c", script])

    def on_setup_finished(self):
        import shutil
        if shutil.which("./gps-sdr-sim"):
            self.status_label.setText("Tools ready. Downloading ephemeris...")
            self.download_ephemeris()
        else:
            self.btn_start.setEnabled(True)
            self.btn_start.setChecked(False)
            QMessageBox.critical(self, "Error", "Failed to compile gps-sdr-sim. Is 'gcc' installed?")

    def download_ephemeris(self):
        self.status_label.setText("Fetching fresh GPS ephemeris (this is required for phones)...")
        self.btn_start.setEnabled(False)
        
        import time
        # Get yesterday's date (most reliable for availability)
        t = time.gmtime(time.time() - 86400)
        year = t.tm_year
        short_year = year % 100
        doy = t.tm_yday
        
        # Sources for daily brdc files (mirrors of CDDIS)
        # BKG mirror is often publicly accessible
        filename = f"brdc{doy:03d}0.{short_year:02d}n.gz"
        url = f"https://igs.bkg.bund.de/root_ftp/IGS/BRDC/2026/016/brdc0160.26n.gz"
        
        # Since URLs change daily, we'll try a dynamic script using curl
        # We use a known stable mirror or a fallback
        mirror1 = f"https://igs.bkg.bund.de/root_ftp/IGS/BRDC/{year}/{doy:03d}/brdc{doy:03d}0.{short_year:02d}n.gz"
        
        self.dl_proc = QProcess()
        self.dl_proc.finished.connect(self.on_ephemeris_finished)
        
        # Try to download and extract automatically
        script = f"curl -L -o brdc.gz {mirror1} && gunzip -f brdc.gz && mv brdc brdc_file"
        self.dl_proc.start("sh", ["-c", script])

    def on_ephemeris_finished(self):
        import os
        self.btn_start.setEnabled(True)
        if os.path.exists("brdc_file"):
            self.status_label.setText("Fresh Ephemeris ready. Generating signal...")
            self.prepare_and_start()
        else:
            # Final fallback to a static file if mirror fails
            self.status_label.setText("Mirror failed. Using fallback ephemeris...")
            fallback_url = "https://raw.githubusercontent.com/osqzhu/gps-sdr-sim/master/brdc3540.14n"
            self.dl_proc = QProcess()
            self.dl_proc.finished.connect(lambda: self.prepare_and_start())
            self.dl_proc.start("curl", ["-o", "brdc_file", fallback_url])

    def generate_simulation(self, lat, lon):
        self.status_label.setText("Generating GPS Binary (Static Mode, 60s)...")
        self.btn_start.setEnabled(False)
        
        # Using 8-bit for hackrf_transfer, -d 60 for 1 minute of signal
        cmd = ["./gps-sdr-sim", "-e", "brdc_file", "-l", f"{lat},{lon},100", "-b", "8", "-d", "60"]
        
        self.gen_proc = QProcess()
        self.gen_proc.finished.connect(self.on_gen_finished)
        self.gen_proc.start(cmd[0], cmd[1:])

    def on_gen_finished(self):
        import os
        self.btn_start.setEnabled(True)
        if os.path.exists("gpssim.bin"):
            self.launch_transmission()
        else:
            self.status_label.setText("Generation failed.")
            self.btn_start.setChecked(False)
            QMessageBox.critical(self, "Error", "Could not create gpssim.bin")

    def launch_transmission(self):
        vga = self.tx_vga_slider.value()
        amp = 1 if self.amp_btn.isChecked() else 0
        freq = 1575420000
        
        self.status_label.setText("SPOOFING ACTIVE - Using AMP + Bias-T...")
        self.btn_start.setText("STOP SPOOFING")
        self.btn_start.setStyleSheet("background-color: #ff0000; color: white; font-weight: bold; font-size: 18px;")

        cmd = [
            '-t', 'gpssim.bin',
            '-f', str(freq),
            '-s', '2600000',
            '-x', str(vga),
        ]
        
        # Include BOTH Amp and Bias-T if checked
        if self.amp_btn.isChecked():
            cmd.append('-a')
            cmd.append('1')
        else:
            cmd.append('-a')
            cmd.append('0')
            
        if self.bias_btn.isChecked():
            cmd.append('-p')
            cmd.append('1')
        else:
            cmd.append('-p')
            cmd.append('0')
            
        cmd.append('-R') # Repeat mode
        
        self.process = QProcess()
        self.process.start('hackrf_transfer', cmd)

    def stop_spoofing(self):
        if self.process:
            self.process.terminate()
            if not self.process.waitForFinished(2000):
                self.process.kill()
            self.process = None
        self.status_label.setText("Status: Transmission Stopped")
        self.btn_start.setText("START GPS SIMULATION")
        self.btn_start.setStyleSheet("font-weight: bold; font-size: 18px;")

    def stop(self):
        self.stop_spoofing()
        self.btn_start.setChecked(False)
