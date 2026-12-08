from PyQt6 import QtWidgets, uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import fetch_all, show_database_error
# Shared search bar and table helpers (see ui_helpers.py)
from ui_helpers import add_search_bar, fill_table

class InventoryWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("InventoryManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        # Search bar above the table (filters while typing)
        self.inventorySearch = add_search_bar(self.inventoryTable, "Search inventory...")
        # The first column shows the product name instead of the product ID
        self.inventoryTable.setHorizontalHeaderItem(0, QTableWidgetItem("Product Name"))
        self.populate_inventory()

        self.productSearch = add_search_bar(self.productTable, "Search products...")
        self.populate_products()

        # The Catalog only shows data: no role may change the inventory here,
        # so the Update and Delete buttons only explain why
        self.updateButton.clicked.connect(self.show_read_only_message)
        self.deleteButton.clicked.connect(self.show_read_only_message)

    def show_read_only_message(self):
        QtWidgets.QMessageBox.warning(
            self, "Access Denied",
            "The inventory cannot be changed here.\n\n"
            "It is updated automatically when a Manager records production\n"
            "(crop production, livestock production or workstation production).")

    def go_back(self):
            from menu import MenuWindow
            self.next_window = MenuWindow()
            self.next_window.show()
            self.close()

    def populate_inventory(self):
        try:
            # The product name comes from the Products table
            rows = fetch_all("""SELECT P.ProductName, I.Quantity, I.Unit, I.LastUpdated
                                FROM Inventory I JOIN Products P ON P.ProductID = I.ProductID""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the inventory")
            return

        # Fill the table (the search bar re-applies its filter automatically)
        fill_table(self.inventoryTable, rows)

        header = self.inventoryTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

    def populate_products(self):
            try:
                rows = fetch_all("select * from products")
            except pyodbc.Error as error:
                show_database_error(self, error, "load the products")
                return
    
            # Fill the table (the search bar re-applies its filter automatically)
            fill_table(self.productTable, rows)
    
            header = self.productTable.horizontalHeader()
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)