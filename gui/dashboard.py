from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QGroupBox, QFormLayout)
from PyQt6.QtCore import Qt, QTimer

class DashboardTab(QWidget):
    def __init__(self, device):
        """
        :param device: Instance of core.hackrf_driver.HackRFDevice
        """
        super().__init__()
        self.device = device
        self.init_ui()
        
        # Periodic update timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_status)
        self.timer.start(1000)  # Update every second

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Title
        title = QLabel("HackRF One Dashboard")
        title.setStyleSheet("font-size: 24px; font-weight: bold; margin-bottom: 20px;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Device Control Group
        control_group = QGroupBox("Device Control")
        control_layout = QHBoxLayout()
        
        self.btn_connect = QPushButton("Connect Device")
        self.btn_connect.clicked.connect(self.toggle_connection)
        
        self.lbl_connection_status = QLabel("Status: Disconnected")
        self.lbl_connection_status.setStyleSheet("color: red; font-weight: bold;")

        control_layout.addWidget(self.btn_connect)
        control_layout.addWidget(self.lbl_connection_status)
        control_layout.addStretch()
        control_group.setLayout(control_layout)
        layout.addWidget(control_group)

        # Device Info Group
        info_group = QGroupBox("Device Information")
        info_layout = QFormLayout()
        
        self.lbl_serial = QLabel("N/A")
        self.lbl_firmware = QLabel("N/A") # Placeholder, driver needs to implement firmware version
        self.lbl_board_id = QLabel("N/A")

        info_layout.addRow("Serial Number:", self.lbl_serial)
        info_layout.addRow("Firmware Version:", self.lbl_firmware)
        info_layout.addRow("Board ID:", self.lbl_board_id)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

        # Add stretch to push everything up
        layout.addStretch()

    def toggle_connection(self):
        if self.device.is_open():
            self.device.close()
            self.btn_connect.setText("Connect Device")
        else:
            success = self.device.open()
            if success:
                self.btn_connect.setText("Disconnect Device")
            else:
                self.lbl_connection_status.setText("Status: Connection Failed")

        self.update_status()

    def update_status(self):
        if self.device.is_open():
            self.lbl_connection_status.setText("Status: Connected")
            self.lbl_connection_status.setStyleSheet("color: green; font-weight: bold;")
            
            self.lbl_serial.setText(self.device.get_serial_number())
            self.lbl_board_id.setText(self.device.get_board_id())
            self.lbl_firmware.setText(self.device.get_firmware_version())
        else:
            self.lbl_connection_status.setText("Status: Disconnected")
            self.lbl_connection_status.setStyleSheet("color: red; font-weight: bold;")
            self.lbl_serial.setText("N/A")
            self.lbl_board_id.setText("N/A")
            self.lbl_firmware.setText("N/A")
