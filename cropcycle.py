from PyQt6 import QtWidgets, uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import fetch_all, show_database_error
# Shared search bar and table helpers (see ui_helpers.py)
from ui_helpers import add_search_bar, fill_table

class CropCycleWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("CropCycleManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        # Search bar above the table (filters while typing)
        self.cropCycleSearch = add_search_bar(self.cropCycleTable, "Search crop cycles...")
        self.populate_cropcycle()

    def go_back(self):
            from menu import MenuWindow
            self.next_window = MenuWindow()
            self.next_window.show()
            self.close()

    def populate_cropcycle(self):
        try:
            rows = fetch_all("select * from CropCycle")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crop cycles")
            return

        # Fill the table (the search bar re-applies its filter automatically)
        fill_table(self.cropCycleTable, rows)

        header = self.cropCycleTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)