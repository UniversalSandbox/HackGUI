from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QListWidget, QLabel, QLineEdit, QMessageBox)
from PyQt6.QtCore import QThread, pyqtSignal
import os
import time
from core.recorder import IQRecorder

class RecordingWorker(QThread):
    def __init__(self, device, recorder):
        super().__init__()
        self.device = device
        self.recorder = recorder
        self.running = False

    def run(self):
        self.running = True
        while self.running:
            if not self.device.is_open():
                # Try to open if not open, or just wait
                if not self.device.open():
                    time.sleep(1)
                    continue

            # Read large chunk for recording efficiency
            samples = self.device.read_samples(1024 * 64)
            if len(samples) > 0:
                self.recorder.write_samples(samples)
            else:
                time.sleep(0.01)

    def stop(self):
        self.running = False
        self.wait()

class ReplayTab(QWidget):
    def __init__(self, device):
        super().__init__()
        self.device = device
        self.recorder = IQRecorder()
        self.worker = None
        self.init_ui()
        self.refresh_file_list()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Recording Controls
        rec_layout = QHBoxLayout()
        self.filename_edit = QLineEdit()
        self.filename_edit.setPlaceholderText("Enter filename (optional)...")
        rec_layout.addWidget(self.filename_edit)

        self.btn_record = QPushButton("Start Recording")
        self.btn_record.setCheckable(True)
        self.btn_record.clicked.connect(self.toggle_recording)
        rec_layout.addWidget(self.btn_record)
        layout.addLayout(rec_layout)

        layout.addWidget(QLabel("Saved Recordings:"))
        
        # File List
        self.file_list = QListWidget()
        layout.addWidget(self.file_list)

        # Playback Controls
        play_layout = QHBoxLayout()
        self.btn_play = QPushButton("Replay Selected")
        self.btn_play.clicked.connect(self.play_recording)
        play_layout.addWidget(self.btn_play)
        
        self.btn_refresh = QPushButton("Refresh List")
        self.btn_refresh.clicked.connect(self.refresh_file_list)
        play_layout.addWidget(self.btn_refresh)
        
        layout.addLayout(play_layout)

    def toggle_recording(self):
        if self.btn_record.isChecked():
            # Start
            fname = self.filename_edit.text().strip()
            if not fname:
                fname = None
            elif not fname.endswith(".iq"):
                fname += ".iq"
            
            if self.recorder.start_recording(fname):
                self.btn_record.setText("Stop Recording")
                self.filename_edit.setEnabled(False)
                
                # Start Worker
                self.worker = RecordingWorker(self.device, self.recorder)
                self.worker.start()
            else:
                self.btn_record.setChecked(False)
                QMessageBox.critical(self, "Error", "Failed to start recording file.")
        else:
            # Stop
            if self.worker:
                self.worker.stop()
                self.worker = None
            
            self.recorder.stop_recording()
            self.btn_record.setText("Start Recording")
            self.filename_edit.setEnabled(True)
            self.refresh_file_list()

    def refresh_file_list(self):
        self.file_list.clear()
        if os.path.exists(self.recorder.output_dir):
            for f in os.listdir(self.recorder.output_dir):
                if f.endswith(".iq"):
                    self.file_list.addItem(f)

    def play_recording(self):
        item = self.file_list.currentItem()
        if not item:
            return
        
        filename = item.text()
        filepath = os.path.join(self.recorder.output_dir, filename)
        
        # Simulating transmission
        QMessageBox.information(self, "Replay", f"Simulating transmission of {filename} (Real TX not implemented yet)")
