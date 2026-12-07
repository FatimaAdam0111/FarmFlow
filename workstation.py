from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtWidgets import QScrollArea
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected)


class WorkstationWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("WorkstationManagement.ui", self)
        content = self.centralwidget
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content.setMinimumSize(1570, 1000)

        scroll.setWidget(content)
        self.setCentralWidget(scroll)

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.workstationSearch = add_search_bar(self.workstationTable, "Search workstations...")
        self.populate_workstation()
        self.workstationTable.itemSelectionChanged.connect(self.get_selected_workstation_data)
        self.addWorkstationButton.clicked.connect(self.addworkstation)
        self.updateButton.clicked.connect(self.updateworkstation)
        self.deleteButton.clicked.connect(self.deleteworkstation)
        self.clearButton.clicked.connect(self.clear_form)

    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def clear_form(self):
        self.workstationTable.clearSelection()
        self.workstationID.clear()
        self.workstationName.clear()
        self.description.clear()   # this box holds the "Assigned To" user ID

    def populate_workstation(self):
        try:
            rows = fetch_all("select WorkstationID, WorkstationName, AssignedTo from workstations")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the workstations")
            return

        fill_table(self.workstationTable, rows)

        header = self.workstationTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

    def get_selected_workstation_data(self):
        selected_row = get_selected_row(self.workstationTable)
        if selected_row is None:
            return
        self.workstationID.setText(get_cell_text(self.workstationTable, selected_row, 0))
        self.workstationName.setText(get_cell_text(self.workstationTable, selected_row, 1))
        self.description.setText(get_cell_text(self.workstationTable, selected_row, 2))

    def _read_form(self):
        """Returns (id, name, assigned_to), or None if a required field is empty."""
        workstationID = self.workstationID.text().strip()
        workstationName = self.workstationName.text().strip()
        assignedTo = self.description.text().strip()
        if not check_required_fields(self, {"Workstation ID": workstationID,
                                            "Workstation Name": workstationName,
                                            "Assigned To (User ID)": assignedTo}):
            return None
        return workstationID, workstationName, assignedTo

    def addworkstation(self):
        values = self._read_form()
        if values is None:
            return
        workstationID, workstationName, assignedTo = values

        sql_query = """INSERT INTO workstations (WorkstationID, WorkstationName, AssignedTo)
                       VALUES (?, ?, ?)"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (workstationID, workstationName, assignedTo))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the workstation")
            return

        add_table_row(self.workstationTable, [workstationID, workstationName, assignedTo])
        QtWidgets.QMessageBox.information(
            self, "Workstation Added", f"Workstation ID: {workstationID} has been inserted successfully.")
        self.clear_form()

    def updateworkstation(self):
        selected_row = check_row_selected(self, self.workstationTable, "workstation")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.workstationTable, selected_row, 0)

        values = self._read_form()
        if values is None:
            return
        workstationID, workstationName, assignedTo = values

        # Recipes point to the workstation ID, so it cannot be changed here
        if workstationID != selectedID.strip():
            QtWidgets.QMessageBox.warning(
                self, "Workstation ID Cannot Be Changed",
                f"The selected workstation has ID {selectedID.strip()}. The Workstation ID cannot be changed.\n\n"
                "To use a different ID, add a new workstation instead.")
            return

        sql_query = """UPDATE workstations
                       SET WorkstationName = ?, AssignedTo = ?
                       WHERE WorkstationID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (workstationName, assignedTo, selectedID))
                rows_updated = cursor.rowcount
        except pyodbc.Error as error:
            show_database_error(self, error, f"update workstation {workstationID}")
            return

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Workstation Not Found",
                f"Workstation ID: {workstationID} was not found in the database. It may have been deleted.")
            return

        self.workstationTable.setItem(selected_row, 1, QTableWidgetItem(workstationName))
        self.workstationTable.setItem(selected_row, 2, QTableWidgetItem(assignedTo))
        QtWidgets.QMessageBox.information(
            self, "Workstation Updated", f"Workstation ID: {workstationID} has been updated successfully.")
        self.clear_form()

    def deleteworkstation(self):
        selected_row = check_row_selected(self, self.workstationTable, "workstation")
        if selected_row is None:
            return
        workstationID = get_cell_text(self.workstationTable, selected_row, 0)

        try:
            with transaction() as cursor:
                cursor.execute("DELETE FROM workstations WHERE WorkstationID = ?", (workstationID,))
        except pyodbc.Error as error:
            # e.g. a recipe still runs on this workstation -> friendly "used by other records" message
            show_database_error(self, error, f"delete workstation {workstationID}")
            return

        self.workstationTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Workstation Deleted", f"Workstation ID: {workstationID} has been deleted successfully.")
        self.clear_form()