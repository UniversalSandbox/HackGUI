from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QDoubleSpinBox, QGroupBox)
from PyQt6.QtCore import QTimer, Qt
from gui.widgets.spectrum_widget import SpectrumWidget
import core.dsp as dsp
import numpy as np

class SpectrumTab(QWidget):
    def __init__(self, device):
        super().__init__()
        self.device = device
        self.is_running = False
        
        # Default Settings
        self.center_freq = 100e6 # 100 MHz
        self.sample_rate = 8e6   # 8 MSps (Safe for most USB2)
        self.fft_size = 1024

        self.init_ui()

        # Update Timer (approx 30 FPS)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_spectrum)

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Controls
        controls_layout = QHBoxLayout()
        
        # Frequency Control
        freq_layout = QVBoxLayout()
        freq_label = QLabel("Center Frequency (MHz):")
        self.freq_spin = QDoubleSpinBox()
        self.freq_spin.setRange(1, 6000)
        self.freq_spin.setValue(self.center_freq / 1e6)
        self.freq_spin.setDecimals(3)
        self.freq_spin.setSuffix(" MHz")
        self.freq_spin.valueChanged.connect(self.on_freq_changed)
        freq_layout.addWidget(freq_label)
        freq_layout.addWidget(self.freq_spin)
        controls_layout.addLayout(freq_layout)

        # Start/Stop Button
        self.btn_start = QPushButton("Start Spectrum")
        self.btn_start.setCheckable(True)
        self.btn_start.clicked.connect(self.toggle_spectrum)
        controls_layout.addWidget(self.btn_start)
        
        controls_layout.addStretch()
        layout.addLayout(controls_layout)

        # Spectrum Display
        self.spectrum_display = SpectrumWidget()
        layout.addWidget(self.spectrum_display)

    def on_freq_changed(self, val_mhz):
        self.center_freq = val_mhz * 1e6
        if self.device.is_open():
            self.device.set_frequency(self.center_freq)

    def toggle_spectrum(self):
        if self.btn_start.isChecked():
            if not self.device.is_open():
                self.device.open()
            
            # Ensure device settings
            self.device.set_frequency(self.center_freq)
            self.device.set_sample_rate(self.sample_rate)
            
            self.is_running = True
            self.btn_start.setText("Stop Spectrum")
            self.timer.start(33) # ~30ms update rate
        else:
            self.is_running = False
            self.btn_start.setText("Start Spectrum")
            self.timer.stop()

    def update_spectrum(self):
        if not self.is_running or not self.device.is_open():
            return

        # Read samples from device
        samples = self.device.read_samples(self.fft_size)
        
        if len(samples) < self.fft_size:
            return

        # Calculate FFT
        freqs, mag_db = dsp.calculate_fft(samples, self.sample_rate, self.fft_size)
        
        # Update Plot
        self.spectrum_display.update_plot(freqs, mag_db, self.center_freq)

    def stop(self):
        if self.btn_start.isChecked():
            self.btn_start.setChecked(False)
            self.toggle_spectrum()
