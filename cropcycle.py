from PyQt6 import QtWidgets, uic
from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected)

DATE_FORMAT = "yyyy-MM-dd"


def set_combo(combo, text):
    """Selects `text` in a drop-down (does nothing if it is not in the list)."""
    index = combo.findText(text.strip())
    if index >= 0:
        combo.setCurrentIndex(index)


class CropCycleWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("CropCycleManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.cropCycleSearch = add_search_bar(self.cropCycleTable, "Search crop cycles...")
        self.plantingDate.setCalendarPopup(True)
        self.expectedHarvestDate.setCalendarPopup(True)
        self.clear_dates()
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_lists():
            self.populate_cropcycle()
        self.cropCycleTable.itemSelectionChanged.connect(self.get_selected_cropcycle_data)
        self.addButton.clicked.connect(self.addcropcycle)
        self.updateButton.clicked.connect(self.updatecropcycle)
        self.deleteButton.clicked.connect(self.deletecropcycle)
        self.clearButton.clicked.connect(self.clear_form)

    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def clear_dates(self):
        today = QDate.currentDate()
        self.plantingDate.setDate(today)
        self.expectedHarvestDate.setDate(today.addDays(1))

    def clear_form(self):
        self.cropCycleTable.clearSelection()
        self.cycleID.clear()
        self.crop.setCurrentIndex(0)
        self.plot.setCurrentIndex(0)
        self.manager.setCurrentIndex(0)
        self.clear_dates()

    def populate_lists(self):
        """Fills the Crop, Plot and Manager drop-downs. Returns False if the database could not be read."""
        try:
            crops = fetch_all("SELECT CropID FROM Crops ORDER BY CropID")
            plots = fetch_all("SELECT PlotID FROM Plots ORDER BY PlotID")
            managers = fetch_all("SELECT UserID FROM Users WHERE Role = 'Manager' ORDER BY UserID")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crop cycle lists")
            return False

        for combo, rows in ((self.crop, crops), (self.plot, plots), (self.manager, managers)):
            combo.clear()
            for row in rows:
                combo.addItem(str(row[0]).strip())
        return True

    def populate_cropcycle(self):
        try:
            # Columns are named explicitly so the order always matches the table headers
            rows = fetch_all("""SELECT CropcycleID, CropID, PlotID, Manager, PlantedDate, HarvestDate
                                FROM CropCycle""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crop cycles")
            return

        fill_table(self.cropCycleTable, rows)

        header = self.cropCycleTable.horizontalHeader()
        for column in range(6):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_cropcycle_data(self):
        selected_row = get_selected_row(self.cropCycleTable)
        if selected_row is None:
            return
        self.cycleID.setText(get_cell_text(self.cropCycleTable, selected_row, 0).strip())
        set_combo(self.crop, get_cell_text(self.cropCycleTable, selected_row, 1))
        set_combo(self.plot, get_cell_text(self.cropCycleTable, selected_row, 2))
        set_combo(self.manager, get_cell_text(self.cropCycleTable, selected_row, 3))
        planted = QDate.fromString(get_cell_text(self.cropCycleTable, selected_row, 4)[:10], DATE_FORMAT)
        harvest = QDate.fromString(get_cell_text(self.cropCycleTable, selected_row, 5)[:10], DATE_FORMAT)
        if planted.isValid():
            self.plantingDate.setDate(planted)
        if harvest.isValid():
            self.expectedHarvestDate.setDate(harvest)

    def _read_form(self):
        """Returns (cycle, crop, plot, manager, planted, harvest), or None if the form is not valid."""
        cycleID = self.cycleID.text().strip()
        cropID = self.crop.currentText()
        plotID = self.plot.currentText()
        manager = self.manager.currentText()
        planted = self.plantingDate.date()
        harvest = self.expectedHarvestDate.date()

        if not check_required_fields(self, {"Cycle ID": cycleID, "Crop": cropID,
                                            "Plot": plotID, "Manager": manager}):
            return None
        if harvest <= planted:
            QtWidgets.QMessageBox.warning(
                self, "Invalid Dates", "The expected harvest date must be after the planting date.")
            return None
        return (cycleID, cropID, plotID, manager,
                planted.toString(DATE_FORMAT), harvest.toString(DATE_FORMAT))

    def addcropcycle(self):
        values = self._read_form()
        if values is None:
            return
        cycleID, cropID, plotID, manager, planted, harvest = values

        sql_query = """INSERT INTO CropCycle
                           (CropcycleID, CropID, PlotID, PlantedDate, HarvestDate, Manager)
                       VALUES (?, ?, ?, ?, ?, ?)"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (cycleID, cropID, plotID, planted, harvest, manager))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the crop cycle")
            return

        add_table_row(self.cropCycleTable, [cycleID, cropID, plotID, manager, planted, harvest])
        QtWidgets.QMessageBox.information(
            self, "Crop Cycle Added", f"Cycle ID: {cycleID} has been inserted successfully.")
        self.clear_form()

    def updatecropcycle(self):
        selected_row = check_row_selected(self, self.cropCycleTable, "crop cycle")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.cropCycleTable, selected_row, 0).strip()

        values = self._read_form()
        if values is None:
            return
        cycleID, cropID, plotID, manager, planted, harvest = values

        if cycleID != selectedID:
            QtWidgets.QMessageBox.warning(
                self, "Cycle ID Cannot Be Changed",
                f"The selected crop cycle has ID {selectedID}. The Cycle ID cannot be changed.\n\n"
                "To use a different ID, add a new crop cycle instead.")
            return

        sql_query = """UPDATE CropCycle
                       SET CropID = ?, PlotID = ?, PlantedDate = ?, HarvestDate = ?, Manager = ?
                       WHERE CropcycleID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (cropID, plotID, planted, harvest, manager, selectedID))
                rows_updated = cursor.rowcount
        except pyodbc.Error as error:
            show_database_error(self, error, f"update crop cycle {cycleID}")
            return

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Crop Cycle Not Found",
                f"Cycle ID: {cycleID} was not found in the database. It may have been deleted.")
            return

        for column, value in enumerate([cropID, plotID, manager, planted, harvest], start=1):
            self.cropCycleTable.setItem(selected_row, column, QTableWidgetItem(value))
        QtWidgets.QMessageBox.information(
            self, "Crop Cycle Updated", f"Cycle ID: {cycleID} has been updated successfully.")
        self.clear_form()

    def deletecropcycle(self):
        selected_row = check_row_selected(self, self.cropCycleTable, "crop cycle")
        if selected_row is None:
            return
        cycleID = get_cell_text(self.cropCycleTable, selected_row, 0).strip()

        try:
            with transaction() as cursor:
                cursor.execute("DELETE FROM CropCycle WHERE CropcycleID = ?", (cycleID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete crop cycle {cycleID}")
            return

        self.cropCycleTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Crop Cycle Deleted", f"Cycle ID: {cycleID} has been deleted successfully.")
        self.clear_form()