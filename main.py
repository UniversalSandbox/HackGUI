import sys
import os

# Version Information
VERSION = "0.1-beta"

# Ensure the current directory is in the path so we can import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from gui.mainwindow import MainWindow

def main():
    app = QApplication(sys.argv)
    
    # Set a dark theme by default (placeholder for now)
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
