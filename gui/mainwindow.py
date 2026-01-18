import sys
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QTabWidget, 
                             QLabel, QStatusBar)
from PyQt6.QtCore import Qt
from core.hackrf_driver import HackRFDevice
from gui.dashboard import DashboardTab
from gui.spectrum import SpectrumTab
from gui.radio import RadioTab
from gui.adsb import ADSBTab
from gui.replay import ReplayTab
from gui.gps_spoof import GPSSpoofTab

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.device = HackRFDevice()

        self.setWindowTitle("HackGUI v0.1-beta - HackRF One Controller")
        self.resize(1000, 700)

        # Central Widget
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        # Main Layout
        self.layout = QVBoxLayout(self.central_widget)

        # Tabs
        self.tabs = QTabWidget()
        self.layout.addWidget(self.tabs)

        # Initialize Tabs
        self.setup_tabs()

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def setup_tabs(self):
        # 1. Dashboard / Status
        self.dashboard_tab = DashboardTab(self.device)
        self.tabs.addTab(self.dashboard_tab, "Dashboard")

        # 2. Spectrum (Waterfall/FFT)
        self.spectrum_tab = SpectrumTab(self.device)
        self.tabs.addTab(self.spectrum_tab, "Spectrum")

        # 3. Radio (AM/FM)
        self.radio_tab = RadioTab(self.device)
        self.tabs.addTab(self.radio_tab, "Radio")

        # 4. ADS-B (Aircraft Tracking)
        self.adsb_tab = ADSBTab(self.device)
        self.tabs.addTab(self.adsb_tab, "ADS-B")

        # 5. Record / Replay
        # 5. Record / Replay
        self.replay_tab = ReplayTab(self.device)
        self.tabs.addTab(self.replay_tab, "Record & Replay")
        
        # 6. GPS Spoof
        self.gps_tab = GPSSpoofTab(self.device)
        self.tabs.addTab(self.gps_tab, "GPS Spoof")
        
        # Connect tab change to stop RX
        self.tabs.currentChanged.connect(self.on_tab_changed)

    def on_tab_changed(self, index):
        # Stop all RX features when switching tabs to save USB bandwidth/CPU
        # and prevent conflicts.
        self.spectrum_tab.stop()
        self.radio_tab.stop()
        self.adsb_tab.stop()
        self.gps_tab.stop()
        # self.replay_tab.stop() # If replay has stop

        # If navigating TO the dashboard, ensure stream is killed at driver level too for safety
        if index == 0: # Dashboard
             if self.device.is_open():
                 self.device.stop_stream()

    def closeEvent(self, event):
        self.spectrum_tab.stop()
        self.radio_tab.stop()
        self.adsb_tab.stop()
        self.gps_tab.stop()
        if self.device.is_open():
            self.device.close()
        event.accept()

