from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtWidgets import QScrollArea
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, fetch_one, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected, parse_whole_number)


class LivestockWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("LivestockManagement.ui", self)
        content = self.centralwidget

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content.setMinimumSize(1570, 1000)

        scroll.setWidget(content)
        self.setCentralWidget(scroll)

        self.BACKBUTTON.clicked.connect(self.go_back)
        # Search bars above both tables (filter while typing)
        self.livestockSearch = add_search_bar(self.livestockTable, "Search livestock...")
        self.productSearch = add_search_bar(self.productTable, "Search livestock products...")
        # Only load the second table if the first one loaded, so the user
        # does not get the same "cannot connect" message twice
        if self.populate_livestock():
            self.populate_livestock_product()
        self.livestockTable.itemSelectionChanged.connect(self.get_selected_livestock_data)
        self.productTable.itemSelectionChanged.connect(self.get_selected_product_data)
        self.addAnimalButton.clicked.connect(self.addlivestock)
        self.updateButton.clicked.connect(self.updatelivestock)
        self.addAnimalButton_2.clicked.connect(self.addproduct)
        self.deleteButton.clicked.connect(self.deletelivestock)

    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def populate_livestock(self):
        """Loads the livestock table. Returns False if the database could not be read."""
        try:
            rows = fetch_all("select * from livestock")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the livestock")
            return False

        # Fill the table (the search bar re-applies its filter automatically)
        fill_table(self.livestockTable, rows)

        header = self.livestockTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        return True

    def populate_livestock_product(self):
        try:
            livestock_rows = fetch_all("SELECT LivestockID FROM livestock")
            product_rows = fetch_all("select * from LivestockProducts")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the livestock products")
            return

        # Livestock IDs for the drop-down (cleared first so a refresh does not duplicate them)
        self.livestock.clear()
        for row in livestock_rows:
            self.livestock.addItem(str(row[0]))

        # Fill the table (the search bar re-applies its filter automatically)
        fill_table(self.productTable, product_rows)

        header = self.productTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

    def get_selected_livestock_data(self):
        # Nothing selected (e.g. the row was hidden by the search) -> nothing to show
        selected_row = get_selected_row(self.livestockTable)
        if selected_row is None:
            return

        LivestockID = get_cell_text(self.livestockTable, selected_row, 0)
        LivestockName = get_cell_text(self.livestockTable, selected_row, 1)
        Quantity = get_cell_text(self.livestockTable, selected_row, 2)
        self.livestockID.setText(LivestockID)
        self.name.setText(LivestockName)
        self.quantity.setText(Quantity)


    def get_selected_product_data(self):
        # Nothing selected (e.g. the row was hidden by the search) -> nothing to show
        selected_row = get_selected_row(self.productTable)
        if selected_row is None:
            return

        LivestockID = get_cell_text(self.productTable, selected_row, 0)
        ProductID = get_cell_text(self.productTable, selected_row, 1)
        self.livestock.setCurrentText(LivestockID)
        self.productid.setText(ProductID)

        # The product name is stored in the Products table
        query = "select ProductName from products where productID=?"
        try:
            ProductName = fetch_one(query, (ProductID,))
        except pyodbc.Error as error:
            show_database_error(self, error, "load the product name")
            return

        if ProductName is None:
            self.productname.clear()  # no matching product found
        else:
            self.productname.setText(ProductName[0])


    def addlivestock(self):
        LivestockID = self.livestockID.text().strip()
        LivestockName = self.name.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Livestock ID": LivestockID, "Livestock Name": LivestockName,
                                            "Quantity": self.quantity.text()}):
            return
        Quantity = parse_whole_number(self, "Quantity", self.quantity.text())
        if Quantity is None:
            return

        sql_query = """INSERT INTO livestock
                    VALUES (?, ?, ?)
                    """

        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (LivestockID, LivestockName, Quantity))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the livestock")
            return  # keep the form filled in so the user can fix it

        # Only reached when the database insert succeeded
        add_table_row(self.livestockTable, [LivestockID, LivestockName, Quantity])

        QtWidgets.QMessageBox.information(
            self, "Livestock Added",
            f"Livestock ID: {LivestockID} has been inserted successfully.")

        self.livestockID.clear()
        self.name.clear()
        self.quantity.clear()

    def updatelivestock(self):
        # Update the livestock the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.livestockTable, "livestock record")
        if selected_row is None:
            return
        selectedLivestockID = get_cell_text(self.livestockTable, selected_row, 0)

        # The new values come from the form
        LivestockID = self.livestockID.text().strip()
        LivestockName = self.name.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Livestock ID": LivestockID, "Livestock Name": LivestockName,
                                            "Quantity": self.quantity.text()}):
            return
        Quantity = parse_whole_number(self, "Quantity", self.quantity.text())
        if Quantity is None:
            return

        # The ID identifies the livestock (its products point to it), so it cannot be changed here
        if LivestockID != selectedLivestockID.strip():
            QtWidgets.QMessageBox.warning(
                self, "Livestock ID Cannot Be Changed",
                f"The selected livestock has ID {selectedLivestockID.strip()}. The Livestock ID cannot be changed.\n\n"
                "To use a different ID, add a new livestock record instead.")
            return

        sql_query = """UPDATE livestock
                       SET LivestockName = ?, LivestockQuantity = ?
                       WHERE LivestockID = ?
                    """

        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (LivestockName, Quantity, selectedLivestockID))
                rows_updated = cursor.rowcount  # 0 means the livestock no longer exists
        except pyodbc.Error as error:
            show_database_error(self, error, f"update livestock {LivestockID}")
            return  # keep the form filled in so the user can fix it

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Livestock Not Found",
                f"Livestock ID: {LivestockID} was not found in the database. It may have been deleted.")
            return

        # Only reached when the database update succeeded: show the new values in the table
        self.livestockTable.setItem(selected_row, 1, QTableWidgetItem(LivestockName))
        self.livestockTable.setItem(selected_row, 2, QTableWidgetItem(str(Quantity)))

        QtWidgets.QMessageBox.information(
            self, "Livestock Updated",
            f"Livestock ID: {LivestockID} has been updated successfully.")

        self.livestockTable.clearSelection()
        self.livestockID.clear()
        self.name.clear()
        self.quantity.clear()

    def addproduct(self):
        LivestockID = self.livestock.currentText()
        ProductID = self.productid.text().strip()
        ProductName = self.productname.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Livestock": LivestockID, "Product ID": ProductID,
                                            "Product Name": ProductName}):
            return

        try:
            # Both inserts are saved together, or neither is saved
            with transaction() as cursor:
                sql_query = """INSERT INTO Products
                            VALUES (?, ?, ?)
                            """
                cursor.execute(sql_query, (ProductID, ProductName, "Livestock"))

                sql_query = """Insert into LivestockProducts
                            Values (?, ?)
                            """
                cursor.execute(sql_query, (LivestockID, ProductID))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the product")
            return  # keep the form filled in so the user can fix it

        # Only reached when the database insert succeeded
        add_table_row(self.productTable, [LivestockID, ProductID])

        QtWidgets.QMessageBox.information(
            self, "Product Added",
            f"Product ID: {ProductID} has been inserted successfully.")

        self.productid.clear()
        self.productname.clear()
        self.livestock.setCurrentIndex(0)


    def deletelivestock(self):
        # Delete the livestock the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.livestockTable, "livestock record")
        if selected_row is None:
            return
        livestockID = get_cell_text(self.livestockTable, selected_row, 0)

        try:
            # All deletes are saved together, or none of them are.
            # Linked rows are deleted before the rows they point to,
            # so no foreign key is broken along the way.
            with transaction() as cursor:
                # 1. Remember which products belong to this livestock
                sql_query = """SELECT ProductID FROM livestockProducts
                                WHERE LivestockID = ?
                            """
                cursor.execute(sql_query, (livestockID,))
                productIDs = [row[0] for row in cursor.fetchall()]

                # 2. Remove the livestock-product links
                sql_query = """DELETE FROM livestockproducts
                                WHERE livestockID = ?
                            """
                cursor.execute(sql_query, (livestockID,))

                # 3. Remove those products
                sql_query = """DELETE FROM products
                                WHERE ProductID = ?
                            """
                for productID in productIDs:
                    cursor.execute(sql_query, (productID,))

                # 4. Remove the livestock itself
                sql_query = """DELETE FROM Livestock
                                WHERE livestockID = ?
                            """
                cursor.execute(sql_query, (livestockID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete livestock {livestockID}")
            return

        # Only reached when the database delete succeeded
        self.livestockTable.removeRow(selected_row)
        # Its products were deleted too, so reload the products table and drop-down
        self.populate_livestock_product()

        QtWidgets.QMessageBox.information(
            self, "Livestock Deleted",
            f"Livestock ID: {livestockID} has been deleted successfully.")

        self.livestockID.clear()
        self.name.clear()
        self.quantity.clear()


    def deletelivestockproduct(self):
        cropID = self.cropID.text()
        sql_query = """DELETE FROM crops
                        WHERE cropID = ?
                    """

        cursor.execute(sql_query, (cropID,))
        connection.commit()

        sql_query = """DELETE FROM products
                        WHERE ProductID = ?
                    """

        cursor.execute(sql_query, (cropID,))
        connection.commit()

        selected_row = self.cropTable.currentRow()
        self.cropTable.removeRow(selected_row)

        QtWidgets.QMessageBox.information(
            self, "crop Deleted",
            f"crop ID: {cropID} has been deleted successfully.")

        self.cropID.clear()
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)   