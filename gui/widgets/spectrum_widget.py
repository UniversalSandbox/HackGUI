import pyqtgraph as pg
from PyQt6.QtWidgets import QWidget, QVBoxLayout
import numpy as np

class SpectrumWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)

        # Plot Widget
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground('k')
        self.plot_widget.showGrid(x=True, y=True)
        self.plot_widget.setLabel('left', 'Power', units='dB')
        self.plot_widget.setLabel('bottom', 'Frequency', units='Hz')
        self.plot_widget.setYRange(-100, 0)
        
        # Curve
        self.curve = self.plot_widget.plot(pen='c')
        
        self.layout.addWidget(self.plot_widget)

    def update_plot(self, freqs, magnitude_db, center_freq):
        """
        Update the spectrum plot with new data.
        :param freqs: Array of frequency offsets or absolute frequencies
        :param magnitude_db: Array of magnitude values in dB
        :param center_freq: Center frequency of the radio to adjust x-axis labels
        """
        # Adjust frequencies to be absolute
        abs_freqs = freqs + center_freq
        self.curve.setData(abs_freqs, magnitude_db)
