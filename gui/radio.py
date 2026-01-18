from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QDoubleSpinBox, QComboBox, QSlider)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
import numpy as np
import core.dsp as dsp
import sounddevice as sd
import time
import logging

class RadioWorker(QThread):
    error_occurred = pyqtSignal(str)
    samples_ready = pyqtSignal(object) # Emit numpy array of complex samples for vis

    def __init__(self, device):
        super().__init__()
        self.device = device
        self.running = False
        self.mode = "WBFM" # WBFM (Broadcast), NBFM (Comms), AM
        self.volume = 1.0
        self.output_rate = 44100 # Standard Audio Rate
        self.block_size = 1024 * 16 # Process large-ish blocks

    def run(self):
        self.running = True
        
        # Open Stream
        try:
            stream = sd.OutputStream(channels=1, samplerate=self.output_rate, dtype='float32')
            stream.start()
        except Exception as e:
            logging.error(f"Failed to open audio stream: {e}")
            self.running = False
            return

        while self.running:
            if not self.device.is_open():
                time.sleep(0.1)
                continue
            
            # Read samples
            # We need enough samples to decimate down to audio rate
            # Current naive simplified approach:
            # 1. Read samples
            # 2. Demodulate
            # 3. Resample (Naive linear interpolation or scipy.signal.resample)
            
            raw_samples = self.device.read_samples(self.block_size)
            
            if len(raw_samples) == 0:
                # Check for critical error
                if self.device.last_error:
                    self.error_occurred.emit(self.device.last_error)
                    self.running = False
                    break
                
                time.sleep(0.01)
                continue
            
            # Emit for visualization (decimate for vis performance if needed, or send raw)
            # Sending too much data to UI thread can lag. Send every Nth block or downsample.
            self.samples_ready.emit(raw_samples[::10]) # Decimate for visual speed

            # Demodulate based on mode
            if self.mode == "WBFM":
                audio = dsp.demodulate_fm(raw_samples)
            elif self.mode == "NBFM":
                # NBFM is similar to WBFM but lower deviation, here we use same FM demod
                # but might need filtering later.
                audio = dsp.demodulate_fm(raw_samples)
            elif self.mode == "AM":
                audio = dsp.demodulate_am(raw_samples)
            else:
                audio = np.zeros(len(raw_samples), dtype=np.float32)

            # Resample specific for Mock/Demo
            # In a real SDR app, we'd decimate carefully.
            # Here, we'll just take a slice or interpolation to match audio rate roughly
            # assuming source rate is much higher (e.g. 20Msps vs 44.1ksps)
            # For this MVP/Mock, we'll just resize to a fixed buffer size that fits the time slice
            # To prevent blocking, we just write what we have if it fits, or simple decimation.
            
            # Simple Decimation for performance in this toy example
            # Target: ~ output_rate samples per second.
            # We don't have time synchronization here, so we rely on blocking write.
            
            # Mock Behavior: Generate tone if in Mock mode to prove audio works
            # REMOVED MOCK MODE CHECK per user request.
            # Real implementation needs proper resampling
            # Using simple_resample from DSP (decimate/mean) 
            # Device rate: self.device._sample_rate (e.g. 2e6 or 8e6)
            # Output rate: self.output_rate (44100)
            
            # We assume device sample rate is available via private var or getter
            # hackrf_driver stores it in self._sample_rate
            dev_rate = getattr(self.device, '_sample_rate', 2e6)
            
            audio = dsp.simple_resample(audio, dev_rate, self.output_rate)

            # Apply Volume
            audio = audio * self.volume
            
            # Write to stream
            stream.write(audio)

        stream.stop()
        stream.close()

    def stop(self):
        self.running = False
        self.wait()

class RadioTab(QWidget):
    def __init__(self, device):
        super().__init__()
        self.device = device
        self.worker = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Top Controls
        controls_layout = QHBoxLayout()

        # Freq
        freq_layout = QVBoxLayout()
        freq_layout.addWidget(QLabel("Frequency (MHz):"))
        self.freq_spin = QDoubleSpinBox()
        self.freq_spin.setRange(1, 6000)
        self.freq_spin.setValue(100.0) # FM Radio start
        self.freq_spin.valueChanged.connect(self.on_freq_changed)
        freq_layout.addWidget(self.freq_spin)
        controls_layout.addLayout(freq_layout)

        # Mode
        mode_layout = QVBoxLayout()
        mode_layout.addWidget(QLabel("Demodulation:"))
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["WBFM", "NBFM", "AM"])
        self.combo_mode.currentTextChanged.connect(self.on_mode_changed)
        mode_layout.addWidget(self.combo_mode)
        controls_layout.addLayout(mode_layout)

        # Volume
        vol_layout = QVBoxLayout()
        vol_layout.addWidget(QLabel("Volume:"))
        self.slider_vol = QSlider(Qt.Orientation.Horizontal)
        self.slider_vol.setRange(0, 100)
        self.slider_vol.setValue(80)
        self.slider_vol.valueChanged.connect(self.on_vol_changed)
        vol_layout.addWidget(self.slider_vol)
        controls_layout.addLayout(vol_layout)

        # Start/Stop
        self.btn_toggle = QPushButton("Start Radio")
        self.btn_toggle.setCheckable(True)
        self.btn_toggle.clicked.connect(self.toggle_radio)
        controls_layout.addWidget(self.btn_toggle)
        controls_layout.addStretch()
        layout.addLayout(controls_layout)

        # Visual Tuner
        from gui.widgets.spectrum_widget import SpectrumWidget
        self.spectrum_display = SpectrumWidget()
        layout.addWidget(QLabel("Visual Tuner (Click to set frequency):"))
        layout.addWidget(self.spectrum_display)
        
        layout.addStretch()


    def on_freq_changed(self, val):
        if self.device.is_open():
            self.device.set_frequency(val * 1e6)

    def on_mode_changed(self, mode):
        if self.worker:
            self.worker.mode = mode

    def on_vol_changed(self, val):
        if self.worker:
            self.worker.volume = val / 100.0

    from PyQt6.QtWidgets import QMessageBox

    def toggle_radio(self):
        if self.btn_toggle.isChecked():
            if not self.device.is_open():
                self.device.open()
            
            self.worker = RadioWorker(self.device)
            self.worker.mode = self.combo_mode.currentText()
            self.worker.volume = self.slider_vol.value() / 100.0
            self.worker.volume = self.slider_vol.value() / 100.0
            self.worker.error_occurred.connect(self.on_worker_error)
            self.worker.samples_ready.connect(self.on_data_received)
            self.worker.start()
            self.btn_toggle.setText("Stop Radio")
        else:
            if self.worker:
                self.worker.stop()
                self.worker = None
            self.btn_toggle.setText("Start Radio")

    def on_worker_error(self, message):
        self.btn_toggle.setChecked(False)
        self.toggle_radio() # Stop
        QMessageBox.critical(self, "HackRF Error", f"Device Error: {message}\n\nHint: Try running with 'sudo'.")

    def on_data_received(self, samples):
        # Calculate FFT for tuner view
        # We assume sample rate is what the device is set to
        dev_rate = getattr(self.device, '_sample_rate', 2e6)
        center_freq = getattr(self.device, '_frequency', 100e6)
        
        # We reuse DSP calculate_fft
        freqs, mag = dsp.calculate_fft(samples, dev_rate, 1024)
        self.spectrum_display.update_plot(freqs, mag, center_freq)
        
        # Simple mouse interaction could be added here or in widget
        # For now, let's just show it works.

    def stop(self):
        if self.btn_toggle.isChecked():
            self.btn_toggle.setChecked(False)
            self.toggle_radio()
