from PyQt6 import QtWidgets, uic
from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, show_database_error
# Automatic IDs (see db.py)
from db import next_id, preview_id, PRODUCTION_ID
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected, parse_whole_number)
# The logged-in user's role checks (see session.py)
from session import check_role

DATE_FORMAT = "yyyy-MM-dd"
# Units used in the FarmFlow data (the drop-down in the .ui file does not have all of them)
UNITS = ["g", "kg", "ml", "litre", "unit", "jar", "piece"]


class ProductionWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("ProductionOrder.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.productionSearch = add_search_bar(self.productionTable, "Search production orders...")
        for unit in UNITS:
            if self.unit.findText(unit) < 0:
                self.unit.addItem(unit)
        self.orderDate.setCalendarPopup(True)
        self.orderDate.setDate(QDate.currentDate())
        # Only load the table if the product list loaded, so a down database shows one message
        if self.populate_products():
            self.populate_production()
        self.productionTable.itemSelectionChanged.connect(self.get_selected_production_data)
        self.addOrderButton.clicked.connect(self.addproduction)
        self.updateButton.clicked.connect(self.updateproduction)
        self.deleteButton.clicked.connect(self.deleteproduction)
        self.clearButton.clicked.connect(self.clear_form)

        # Role-based access: only Managers record production. Everyone can view and search.
        # The buttons stay clickable for everyone: each add/update/delete function
        # starts with check_role(), which shows "Access Denied" to the wrong role.

        # IDs are made automatically when a record is added, so they cannot be typed.
        # The ID box shows the ID the next new record will get.
        self.orderID.setReadOnly(True)
        self.orderID.setText(preview_id(*PRODUCTION_ID))

    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def clear_form(self):
        self.productionTable.clearSelection()
        self.orderID.setText(preview_id(*PRODUCTION_ID))
        self.orderDate.setDate(QDate.currentDate())
        self.product.setCurrentIndex(0)
        self.quantity.clear()
        self.unit.setCurrentIndex(0)

    def populate_products(self):
        """Fills the Product ID drop-down. Returns False if the database could not be read."""
        try:
            # Manufactured products can only be made from a recipe on the Workstation screen
            rows = fetch_all("""SELECT ProductID FROM Products
                                WHERE ProductCategory <> 'Manufactured Product'
                                ORDER BY ProductID""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the products")
            return False
        self.product.clear()
        for row in rows:
            self.product.addItem(str(row[0]))
        return True

    def populate_production(self):
        try:
            # Columns are named explicitly so the order always matches the table headers
            # Production made from a recipe is managed on the Workstation screen (it changes the inventory)
            rows = fetch_all("""SELECT FarmProductionID, ProductionDate, ProductID, Quantity, Unit
                                FROM FarmProduction WHERE RecipeID IS NULL""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the production orders")
            return

        fill_table(self.productionTable, rows)

        header = self.productionTable.horizontalHeader()
        for column in range(5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_production_data(self):
        selected_row = get_selected_row(self.productionTable)
        if selected_row is None:
            return
        self.orderID.setText(get_cell_text(self.productionTable, selected_row, 0))
        date = QDate.fromString(get_cell_text(self.productionTable, selected_row, 1)[:10], DATE_FORMAT)
        if date.isValid():
            self.orderDate.setDate(date)
        self.product.setCurrentText(get_cell_text(self.productionTable, selected_row, 2))
        self.quantity.setText(get_cell_text(self.productionTable, selected_row, 3))
        self.unit.setCurrentText(get_cell_text(self.productionTable, selected_row, 4))

    def _read_form(self):
        """Returns (id, date, product, quantity, unit), or None if the form is not valid."""
        orderID = self.orderID.text().strip()
        orderDate = self.orderDate.date().toString(DATE_FORMAT)
        productID = self.product.currentText()
        quantityText = self.quantity.text().strip()
        unit = self.unit.currentText()

        if not check_required_fields(self, {"Production ID": orderID, "Product ID": productID,
                                            "Quantity": quantityText, "Unit": unit}):
            return None
        # Quantity is stored as a whole number in the database
        quantity = parse_whole_number(self, "Quantity", quantityText)
        if quantity is None:
            return None
        if quantity == 0:
            QtWidgets.QMessageBox.warning(self, "Invalid Input", "Quantity must be greater than 0.")
            return None
        return orderID, orderDate, productID, quantity, unit

    def addproduction(self):
        if not check_role(self, "Manager", "add production records"):
            return
        values = self._read_form()
        if values is None:
            return
        orderID, orderDate, productID, quantity, unit = values

        sql_query = """INSERT INTO FarmProduction
                           (FarmProductionID, ProductionDate, ProductID, Quantity, Unit)
                       VALUES (?, ?, ?, ?, ?)"""
        try:
            with transaction() as cursor:
                # A new ID is made here, inside the transaction (the ID box only shows a preview)
                orderID = next_id(cursor, *PRODUCTION_ID)
                cursor.execute(sql_query, (orderID, orderDate, productID, quantity, unit))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the production order")
            return

        add_table_row(self.productionTable, [orderID, orderDate, productID, quantity, unit])
        QtWidgets.QMessageBox.information(
            self, "Production Order Added", f"Production ID: {orderID} has been inserted successfully.")
        self.clear_form()

    def updateproduction(self):
        if not check_role(self, "Manager", "update production records"):
            return
        selected_row = check_row_selected(self, self.productionTable, "production order")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.productionTable, selected_row, 0)

        values = self._read_form()
        if values is None:
            return
        orderID, orderDate, productID, quantity, unit = values

        if orderID != selectedID.strip():
            QtWidgets.QMessageBox.warning(
                self, "Production ID Cannot Be Changed",
                f"The selected order has ID {selectedID.strip()}. The Production ID cannot be changed.\n\n"
                "To use a different ID, add a new production order instead.")
            return

        sql_query = """UPDATE FarmProduction
                       SET ProductionDate = ?, ProductID = ?, Quantity = ?, Unit = ?
                       WHERE FarmProductionID = ? AND RecipeID IS NULL"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (orderDate, productID, quantity, unit, selectedID))
                rows_updated = cursor.rowcount
        except pyodbc.Error as error:
            show_database_error(self, error, f"update production order {orderID}")
            return

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Production Order Not Found",
                f"Production ID: {orderID} was not found in the database. It may have been deleted.")
            return

        self.productionTable.setItem(selected_row, 1, QTableWidgetItem(orderDate))
        self.productionTable.setItem(selected_row, 2, QTableWidgetItem(productID))
        self.productionTable.setItem(selected_row, 3, QTableWidgetItem(str(quantity)))
        self.productionTable.setItem(selected_row, 4, QTableWidgetItem(unit))
        QtWidgets.QMessageBox.information(
            self, "Production Order Updated", f"Production ID: {orderID} has been updated successfully.")
        self.clear_form()

    def deleteproduction(self):
        if not check_role(self, "Manager", "delete production records"):
            return
        selected_row = check_row_selected(self, self.productionTable, "production order")
        if selected_row is None:
            return
        orderID = get_cell_text(self.productionTable, selected_row, 0)

        try:
            with transaction() as cursor:
                # Never a recipe production (deleting it here would skip the inventory)
                cursor.execute("DELETE FROM FarmProduction WHERE FarmProductionID = ? AND RecipeID IS NULL",
                               (orderID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete production order {orderID}")
            return

        self.productionTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Production Order Deleted", f"Production ID: {orderID} has been deleted successfully.")
        self.clear_form()