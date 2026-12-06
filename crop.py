from PyQt6 import QtWidgets, uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, fetch_one, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected)


class CropWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("CropManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        # Search bar above the crops table (filters while typing)
        self.cropSearch = add_search_bar(self.cropTable, "Search crops...")
        self.populate_crops()
        self.cropTable.itemSelectionChanged.connect(self.get_selected_crop_data)
        self.addButton.clicked.connect(self.addcrop)
        self.updateButton.clicked.connect(self.updatecrop)
        self.deleteButton.clicked.connect(self.deletecrop)

    def go_back(self):
            from menu import MenuWindow
            self.next_window = MenuWindow()
            self.next_window.show()
            self.close()

    def populate_crops(self):
        try:
            rows = fetch_all("select * from crops")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crops")
            return

        # Fill the table (the search bar re-applies its filter automatically)
        fill_table(self.cropTable, rows)

        header = self.cropTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

    def get_selected_crop_data(self):
        # Nothing selected (e.g. the row was hidden by the search) -> nothing to show
        selected_row = get_selected_row(self.cropTable)
        if selected_row is None:
            return

        cropID = get_cell_text(self.cropTable, selected_row, 0)
        cropType = get_cell_text(self.cropTable, selected_row, 1)
        GrowthDuration = get_cell_text(self.cropTable, selected_row, 2)
        self.cropID.setText(cropID)
        self.category.setCurrentText(cropType)
        self.growthDuration.setText(GrowthDuration)

        # The crop name is stored in the Products table
        query = "select ProductName from products where productID=?"
        try:
            cropName = fetch_one(query, (cropID,))
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crop name")
            return

        if cropName is None:
            self.cropName.clear()  # no matching product found
        else:
            self.cropName.setText(cropName[0])

    def addcrop(self):
        cropID = self.cropID.text().strip()
        cropName = self.cropName.text().strip()
        category = self.category.currentText()
        GrowthDuration = self.growthDuration.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Crop ID": cropID, "Crop Name": cropName,
                                            "Category": category, "Growth Duration": GrowthDuration}):
            return

        try:
            # Both inserts are saved together, or neither is saved
            with transaction() as cursor:
                sql_query = """INSERT INTO Products
                            VALUES (?, ?, ?)
                        """
                cursor.execute(sql_query, (cropID, cropName, "Crop"))

                sql_query = """INSERT INTO crops
                            VALUES (?, ?, ?)
                        """
                cursor.execute(sql_query, (cropID, category, GrowthDuration))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the crop")
            return  # keep the form filled in so the user can fix it

        # Only reached when the database insert succeeded
        add_table_row(self.cropTable, [cropID, category, GrowthDuration])

        QtWidgets.QMessageBox.information(
            self, "crop Added", f"crop ID: {cropID} has been inserted successfully.")
        self.cropID.clear()
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)


    def updatecrop(self):
        # Update the crop the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.cropTable, "crop")
        if selected_row is None:
            return
        selectedCropID = get_cell_text(self.cropTable, selected_row, 0)

        # The new values come from the form
        cropID = self.cropID.text().strip()
        cropName = self.cropName.text().strip()
        category = self.category.currentText()
        GrowthDuration = self.growthDuration.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Crop ID": cropID, "Crop Name": cropName,
                                            "Category": category, "Growth Duration": GrowthDuration}):
            return

        # The ID identifies the crop (other tables point to it), so it cannot be changed here
        if cropID != selectedCropID.strip():
            QtWidgets.QMessageBox.warning(
                self, "Crop ID Cannot Be Changed",
                f"The selected crop has ID {selectedCropID.strip()}. The Crop ID cannot be changed.\n\n"
                "To use a different ID, add a new crop instead.")
            return

        try:
            # Both updates are saved together, or neither is saved
            with transaction() as cursor:
                sql_query = """UPDATE crops
                               SET CropType = ?, GrowthDuration = ?
                               WHERE CropID = ?
                            """
                cursor.execute(sql_query, (category, GrowthDuration, selectedCropID))
                rows_updated = cursor.rowcount  # 0 means the crop no longer exists

                # The crop name is stored in the Products table
                if rows_updated > 0:
                    sql_query = """UPDATE Products
                                   SET ProductName = ?
                                   WHERE ProductID = ?
                                """
                    cursor.execute(sql_query, (cropName, selectedCropID))
        except pyodbc.Error as error:
            show_database_error(self, error, f"update crop {cropID}")
            return  # keep the form filled in so the user can fix it

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Crop Not Found",
                f"crop ID: {cropID} was not found in the database. It may have been deleted.")
            return

        # Only reached when the database update succeeded: show the new values in the table
        self.cropTable.setItem(selected_row, 1, QTableWidgetItem(category))
        self.cropTable.setItem(selected_row, 2, QTableWidgetItem(GrowthDuration))

        QtWidgets.QMessageBox.information(
            self, "crop Updated", f"crop ID: {cropID} has been updated successfully.")
        self.cropTable.clearSelection()
        self.cropID.clear()
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)

    def deletecrop(self):
        # Delete the crop the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.cropTable, "crop")
        if selected_row is None:
            return
        cropID = get_cell_text(self.cropTable, selected_row, 0)

        try:
            # Delete the crop and its product together, or not at all
            with transaction() as cursor:
                sql_query = """DELETE FROM crops
                               WHERE cropID = ?
                            """
                cursor.execute(sql_query, (cropID,))

                sql_query = """DELETE FROM products
                                WHERE ProductID = ?
                            """
                cursor.execute(sql_query, (cropID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete crop {cropID}")
            return

        # Only reached when the database delete succeeded
        self.cropTable.removeRow(selected_row)

        QtWidgets.QMessageBox.information(
            self, "crop Deleted",
            f"crop ID: {cropID} has been deleted successfully.")

        self.cropID.clear()
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)

