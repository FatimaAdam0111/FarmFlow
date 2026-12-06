from PyQt6 import QtWidgets, uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected)


class PlotWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("PlotManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        # Search bar above the plots table (filters while typing)
        self.plotSearch = add_search_bar(self.plotTable, "Search plots...")
        self.populate_plots()
        self.plotTable.itemSelectionChanged.connect(self.get_selected_plot_data)
        self.addButton.clicked.connect(self.addplot)
        self.updateButton.clicked.connect(self.updateplot)
        self.deleteButton.clicked.connect(self.deleteplot)



    def go_back(self):
            from menu import MenuWindow
            self.next_window = MenuWindow()
            self.next_window.show()
            self.close()

    def populate_plots(self):
        try:
            rows = fetch_all("select * from Plots")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the plots")
            return

        # Fill the table (the search bar re-applies its filter automatically)
        fill_table(self.plotTable, rows)

        header = self.plotTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

    def get_selected_plot_data(self):
            # Nothing selected (e.g. the row was hidden by the search) -> nothing to show
            selected_row = get_selected_row(self.plotTable)
            if selected_row is None:
                return

            PlotID = get_cell_text(self.plotTable, selected_row, 0)
            PlotName = get_cell_text(self.plotTable, selected_row, 1)
            PlotStatus = get_cell_text(self.plotTable, selected_row, 2)
            self.plotID.setText(PlotID)
            self.plotName.setText(PlotName)
            self.status.setCurrentText(PlotStatus)
            print("Plot Status from database:", repr(PlotStatus))
            print("ComboBox options:",
                [self.status.itemText(i) for i in range(self.status.count())])

    def addplot(self):
        PlotID = self.plotID.text().strip()
        PlotName = self.plotName.text().strip()
        PlotStatus = self.status.currentText()

        # Check the form before touching the database
        if not check_required_fields(self, {"Plot ID": PlotID, "Plot Name": PlotName, "Status": PlotStatus}):
            return

        sql_query = """INSERT INTO Plots
                    VALUES (?, ?, ?)
                """

        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (PlotID, PlotName, PlotStatus))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the plot")
            return  # keep the form filled in so the user can fix it

        # Only reached when the database insert succeeded
        add_table_row(self.plotTable, [PlotID, PlotName, PlotStatus])

        QtWidgets.QMessageBox.information(
            self, "Plot Added", f"Plot ID: {PlotID} has been inserted successfully.")
        self.plotID.clear()
        self.plotName.clear()
        self.status.setCurrentIndex(0)


    def updateplot(self):
        # Update the plot the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.plotTable, "plot")
        if selected_row is None:
            return
        selectedPlotID = get_cell_text(self.plotTable, selected_row, 0)

        # The new values come from the form
        PlotID = self.plotID.text().strip()
        PlotName = self.plotName.text().strip()
        PlotStatus = self.status.currentText()

        # Check the form before touching the database
        if not check_required_fields(self, {"Plot ID": PlotID, "Plot Name": PlotName, "Status": PlotStatus}):
            return

        # The ID identifies the plot (crop cycles point to it), so it cannot be changed here
        if PlotID != selectedPlotID.strip():
            QtWidgets.QMessageBox.warning(
                self, "Plot ID Cannot Be Changed",
                f"The selected plot has ID {selectedPlotID.strip()}. The Plot ID cannot be changed.\n\n"
                "To use a different ID, add a new plot instead.")
            return

        sql_query = """UPDATE Plots
                       SET PlotName = ?, Status = ?
                       WHERE PlotID = ?
                    """

        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (PlotName, PlotStatus, selectedPlotID))
                rows_updated = cursor.rowcount  # 0 means the plot no longer exists
        except pyodbc.Error as error:
            show_database_error(self, error, f"update plot {PlotID}")
            return  # keep the form filled in so the user can fix it

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Plot Not Found",
                f"Plot ID: {PlotID} was not found in the database. It may have been deleted.")
            return

        # Only reached when the database update succeeded: show the new values in the table
        self.plotTable.setItem(selected_row, 1, QTableWidgetItem(PlotName))
        self.plotTable.setItem(selected_row, 2, QTableWidgetItem(PlotStatus))

        QtWidgets.QMessageBox.information(
            self, "Plot Updated", f"Plot ID: {PlotID} has been updated successfully.")
        self.plotTable.clearSelection()
        self.plotID.clear()
        self.plotName.clear()
        self.status.setCurrentIndex(0)

    def deleteplot(self):
        # Delete the plot the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.plotTable, "plot")
        if selected_row is None:
            return
        PlotID = get_cell_text(self.plotTable, selected_row, 0)

        sql_query = """DELETE FROM Plots
                       WHERE PlotID = ?
                    """

        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (PlotID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete plot {PlotID}")
            return

        # Only reached when the database delete succeeded
        self.plotTable.removeRow(selected_row)

        QtWidgets.QMessageBox.information(
            self, "Plot Deleted",
            f"Plot ID: {PlotID} has been deleted successfully.")

        self.plotID.clear()
        self.plotName.clear()
        self.status.setCurrentIndex(0)

