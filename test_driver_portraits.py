import sys
import os
from PyQt6.QtWidgets import QApplication

# Adjust path so we can import charlotte
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from charlotte.ui.widgets import DriverImageLabel

def main():
    app = QApplication(sys.argv)
    
    print("Testing NOR...")
    label_nor = DriverImageLabel("NOR")
    
    print("\nTesting LAW...")
    label_law = DriverImageLabel("LAW")
    
    print("\nTesting VER...")
    label_ver = DriverImageLabel("VER")

if __name__ == "__main__":
    main()
