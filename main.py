import sys
import os

# Make 'charlotte' package importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication
from charlotte.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("CHARLOTTE")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()