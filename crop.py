from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc
from PyQt6.QtWidgets import QScrollArea
# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, fetch_one, show_database_error
# Automatic IDs (see db.py)
from db import next_id, preview_id, PRODUCT_ID, PLOT_ID, CROP_CYCLE_ID
# Inventory changes made by production (see db.py)
from db import apply_stock_changes
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected, parse_whole_number)
from PyQt6.QtCore import QDate
# The logged-in user and role checks (see session.py)
from session import current_user, check_role

DATE_FORMAT = "yyyy-MM-dd"
# Harvests are recorded in grams: the unit of every crop in the inventory and in the recipes
CROP_UNIT = "g"


def set_combo(combo, text):
    """Selects `text` in a drop-down (does nothing if it is not in the list)."""
    index = combo.findText(text.strip())
    if index >= 0:
        combo.setCurrentIndex(index)


def growth_days(growth_duration):
    """
    The number of days in a growth duration such as '120 days' (or just '120').
    Returns None if it does not start with a whole number greater than 0.
    """
    parts = str(growth_duration).split()
    if parts and parts[0].isdigit() and int(parts[0]) > 0:
        return int(parts[0])
    return None


class CropWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("CropManagement.ui", self)


        content = self.centralwidget

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content.setMinimumSize(1600, 1200)

        scroll.setWidget(content)
        self.setCentralWidget(scroll)

        self.BACKBUTTON.clicked.connect(self.go_back)
        # Search bar above the crops table (filters while typing)
        self.cropSearch = add_search_bar(self.cropTable, "Search crops...")
        self.populate_crops()
        self.cropTable.itemSelectionChanged.connect(self.get_selected_crop_data)
        self.addButton.clicked.connect(self.addcrop)
        self.updateButton.clicked.connect(self.updatecrop)
        self.deleteButton.clicked.connect(self.deletecrop)
        self.clearButton.clicked.connect(self.clear_cform)

        self.plotSearch = add_search_bar(self.plotTable, "Search plots...")
        self.populate_plots()
        self.plotTable.itemSelectionChanged.connect(self.get_selected_plot_data)
        self.addButton1.clicked.connect(self.addplot)
        self.updateButton1.clicked.connect(self.updateplot)
        self.deleteButton1.clicked.connect(self.deleteplot)
        self.clearButton1.clicked.connect(self.clear_pform)

        self.cropCycleSearch = add_search_bar(self.cropCycleTable, "Search crop cycles...")
        # The harvested amount is added to the inventory
        self.quantity.setPlaceholderText("Harvested amount in g")
        self.plantingDate.setCalendarPopup(True)
        # The harvest date is worked out from the planting date and the crop's growth duration,
        # so it cannot be picked by hand
        self.expectedHarvestDate.setCalendarPopup(False)
        self.expectedHarvestDate.setReadOnly(True)
        self.expectedHarvestDate.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.growthDays = {}   # crop ID -> growth duration in days (filled by populate_lists)
        self.plotStatus = {}   # plot ID -> status, e.g. 'Available' (filled by populate_lists)
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_lists():
            self.populate_cropcycle()
        self.clear_dates()
        # A new planting date or crop -> work out the harvest date again
        self.plantingDate.dateChanged.connect(self.update_harvest_date)
        self.crop.currentIndexChanged.connect(self.update_harvest_date)
        # Picking a plot that is not Available shows an error straight away
        # (activated = picked by the user, not changed by the code)
        self.plot.activated.connect(self.check_plot_choice)
        self.cropCycleTable.itemSelectionChanged.connect(self.get_selected_cropcycle_data)
        self.addButton2.clicked.connect(self.addcropcycle)
        self.updateButton2.clicked.connect(self.updatecropcycle)
        self.deleteButton2.clicked.connect(self.deletecropcycle)
        self.clearButton2.clicked.connect(self.clear_ccform)

        # Role-based access: only Admins change crops and plots,
        # only Managers change crop production. Everyone can view and search.
        # The buttons stay clickable for everyone: each add/update/delete function
        # starts with check_role(), which shows "Access Denied" to the wrong role.
        # Crop production is always saved under the logged-in Manager, so it cannot be picked by hand
        self.manager.setEnabled(False)

        # IDs are made automatically when a record is added, so they cannot be typed.
        # Each ID box shows the ID the next new record will get.
        for idBox in (self.cropID, self.plotID, self.cycleID):
            idBox.setReadOnly(True)
        self.cropID.setText(preview_id(*PRODUCT_ID))
        self.plotID.setText(preview_id(*PLOT_ID))
        self.cycleID.setText(preview_id(*CROP_CYCLE_ID))

    def go_back(self):
            from menu import MenuWindow
            self.next_window = MenuWindow()
            self.next_window.show()
            self.close()

    def populate_crops(self):
        try:
            # The crop name is stored in the Products table (shown in the "Name" column)
            rows = fetch_all("""SELECT C.CropID, P.ProductName, C.CropType, C.GrowthDuration
                                FROM Crops C JOIN Products P ON P.ProductID = C.CropID""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crops")
            return

        # Fill the table (the search bar re-applies its filter automatically)
        fill_table(self.cropTable, rows)

        header = self.cropTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    def get_selected_crop_data(self):
        # Nothing selected (e.g. the row was hidden by the search) -> nothing to show
        selected_row = get_selected_row(self.cropTable)
        if selected_row is None:
            return

        # Columns: 0 Crop ID, 1 Name, 2 Crop Type, 3 Growth Duration
        cropID = get_cell_text(self.cropTable, selected_row, 0)
        cropType = get_cell_text(self.cropTable, selected_row, 2)
        GrowthDuration = get_cell_text(self.cropTable, selected_row, 3)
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
        if not check_role(self, "Admin", "add crops"):
            return
        cropID = self.cropID.text().strip()
        cropName = self.cropName.text().strip()
        category = self.category.currentText()
        GrowthDuration = self.growthDuration.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Crop ID": cropID, "Crop Name": cropName,
                                            "Category": category, "Growth Duration": GrowthDuration}):
            return
        # Harvest dates are worked out from the growth duration, so it must be a number of days
        GrowthDuration = self._check_growth_duration(GrowthDuration)
        if GrowthDuration is None:
            return

        try:
            # Both inserts are saved together, or neither is saved
            with transaction() as cursor:
                # A new ID is made here, inside the transaction (the ID box only shows a preview)
                cropID = next_id(cursor, *PRODUCT_ID)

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
        add_table_row(self.cropTable, [cropID, cropName, category, GrowthDuration])
        self.populate_crops()
        self.populate_lists()
        QtWidgets.QMessageBox.information(
            self, "crop Added", f"crop ID: {cropID} has been inserted successfully.")
        self.cropID.setText(preview_id(*PRODUCT_ID))
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)


    def updatecrop(self):
        if not check_role(self, "Admin", "update crops"):
            return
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
        # Harvest dates are worked out from the growth duration, so it must be a number of days
        GrowthDuration = self._check_growth_duration(GrowthDuration)
        if GrowthDuration is None:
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
        self.cropTable.setItem(selected_row, 1, QTableWidgetItem(cropName))
        self.cropTable.setItem(selected_row, 2, QTableWidgetItem(category))
        self.cropTable.setItem(selected_row, 3, QTableWidgetItem(GrowthDuration))

        QtWidgets.QMessageBox.information(
            self, "crop Updated", f"crop ID: {cropID} has been updated successfully.")
        self.populate_crops()
        self.populate_lists()
        self.populate_cropcycle()   # the crop production table shows the crop's name
        self.cropTable.clearSelection()
        self.cropID.setText(preview_id(*PRODUCT_ID))
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)

    def deletecrop(self):
        if not check_role(self, "Admin", "delete crops"):
            return
        # Delete the crop the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.cropTable, "crop")
        if selected_row is None:
            return
        cropID = get_cell_text(self.cropTable, selected_row, 0)
        cropName = get_cell_text(self.cropTable, selected_row, 1)

        # Ask first, because a deleted crop cannot be brought back
        answer = QtWidgets.QMessageBox.question(
            self, "Delete Crop", f"Delete crop {cropID.strip()} ({cropName.strip()})?\n\nThis cannot be undone.")
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return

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
        self.populate_lists()   # the crop can no longer be picked for crop production

        QtWidgets.QMessageBox.information(
            self, "crop Deleted",
            f"crop ID: {cropID} has been deleted successfully.")

        self.cropID.setText(preview_id(*PRODUCT_ID))
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)

    def _check_growth_duration(self, GrowthDuration):
        """
        Returns the growth duration written as e.g. '120 days',
        or shows a warning and returns None if it is not a whole number of days.
        """
        days = growth_days(GrowthDuration)
        if days is None:
            QtWidgets.QMessageBox.warning(
                self, "Invalid Growth Duration",
                "Growth Duration must be a whole number of days, e.g. 120 or 120 days.")
            return None
        return f"{days} days"

    def clear_cform(self):
        self.cropTable.clearSelection()
        self.cropID.setText(preview_id(*PRODUCT_ID))
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)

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

    def addplot(self):
        if not check_role(self, "Admin", "add plots"):
            return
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
                # A new ID is made here, inside the transaction (the ID box only shows a preview)
                PlotID = next_id(cursor, *PLOT_ID)
                cursor.execute(sql_query, (PlotID, PlotName, PlotStatus))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the plot")
            return  # keep the form filled in so the user can fix it

        # Only reached when the database insert succeeded
        add_table_row(self.plotTable, [PlotID, PlotName, PlotStatus])
        self.populate_lists()
        QtWidgets.QMessageBox.information(
            self, "Plot Added", f"Plot ID: {PlotID} has been inserted successfully.")
        self.plotID.setText(preview_id(*PLOT_ID))
        self.plotName.clear()
        self.status.setCurrentIndex(0)


    def updateplot(self):
        if not check_role(self, "Admin", "update plots"):
            return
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
        self.populate_lists()        # the plot's new status decides if it can be used for a crop
        self.populate_cropcycle()    # the crop production table shows the plot's name

        QtWidgets.QMessageBox.information(
            self, "Plot Updated", f"Plot ID: {PlotID} has been updated successfully.")
        self.plotTable.clearSelection()
        self.plotID.setText(preview_id(*PLOT_ID))
        self.plotName.clear()
        self.status.setCurrentIndex(0)

    def deleteplot(self):
        if not check_role(self, "Admin", "delete plots"):
            return
        # Delete the plot the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.plotTable, "plot")
        if selected_row is None:
            return
        PlotID = get_cell_text(self.plotTable, selected_row, 0)
        PlotName = get_cell_text(self.plotTable, selected_row, 1)

        # Ask first, because a deleted plot cannot be brought back
        answer = QtWidgets.QMessageBox.question(
            self, "Delete Plot", f"Delete plot {PlotID.strip()} ({PlotName.strip()})?\n\nThis cannot be undone.")
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return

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
        self.populate_lists()   # the plot can no longer be picked for crop production

        QtWidgets.QMessageBox.information(
            self, "Plot Deleted",
            f"Plot ID: {PlotID} has been deleted successfully.")

        self.plotID.setText(preview_id(*PLOT_ID))
        self.plotName.clear()
        self.status.setCurrentIndex(0)

    def clear_pform(self):
        self.plotTable.clearSelection()
        self.plotID.setText(preview_id(*PLOT_ID))
        self.plotName.clear()
        self.status.setCurrentIndex(0)

    def populate_lists(self):
        """Fills the Crop, Plot and Manager drop-downs. Returns False if the database could not be read."""
        try:
            # Each query returns (ID, name, ...): the drop-downs show the name and keep the ID hidden
            crops = fetch_all("""SELECT C.CropID, P.ProductName, C.GrowthDuration FROM Crops C
                                 JOIN Products P ON P.ProductID = C.CropID ORDER BY C.CropID""")
            plots = fetch_all("SELECT PlotID, PlotName, Status FROM Plots ORDER BY PlotID")
            managers = fetch_all("SELECT UserID, Username FROM Users WHERE Role = 'Manager' ORDER BY UserID")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crop cycle lists")
            return False

        # Remembered for the harvest date and the plot check
        self.growthDays = {str(row[0]).strip(): growth_days(row[2]) for row in crops}
        self.plotStatus = {str(row[0]).strip(): str(row[2]).strip() for row in plots}

        for combo, rows in ((self.crop, crops), (self.plot, plots), (self.manager, managers)):
            combo.clear()
            for row in rows:
                combo.addItem(str(row[1]).strip(), str(row[0]).strip())   # (shown name, hidden ID)

        # A new crop can only be planted on an Available plot, so one is selected to start with
        self.select_available_plot()
        # A Manager always sees their own name (new crop production is saved under them)
        set_combo(self.manager, current_user["Username"] or "")
        self.update_harvest_date()
        return True

    def update_harvest_date(self):
        """Harvest date = planting date + the chosen crop's growth duration (from the Crops table)."""
        days = self.growthDays.get(self.crop.currentData())
        if days is not None:
            self.expectedHarvestDate.setDate(self.plantingDate.date().addDays(days))

    def select_available_plot(self):
        """Selects the first Available plot in the Plot drop-down (if there is one)."""
        for index in range(self.plot.count()):
            if self.plotStatus.get(self.plot.itemData(index)) == "Available":
                self.plot.setCurrentIndex(index)
                return

    def _selected_cycle_plot(self):
        """The plot ID of the crop cycle selected in the table (None if no row is selected)."""
        selected_row = get_selected_row(self.cropCycleTable)
        if selected_row is None:
            return None
        index = self.plot.findText(get_cell_text(self.cropCycleTable, selected_row, 1).strip())
        return self.plot.itemData(index) if index >= 0 else None

    def check_plot_choice(self):
        """Called when the user picks a plot: only Available plots can be used for a crop."""
        plotID = self.plot.currentData()
        status = self.plotStatus.get(plotID, "")
        # The plot of the crop cycle being updated may stay as it is
        if status == "Available" or plotID == self._selected_cycle_plot():
            return
        QtWidgets.QMessageBox.warning(
            self, "Plot Not Available",
            f"Plot {self.plot.currentText()} is {status}. Only Available plots can be used for a crop.")
        self.select_available_plot()

    def _plot_problem(self, cursor, plotID):
        """
        Checks the plot inside the caller's transaction (another user may have changed it
        since the drop-down was loaded). Returns an error message, or None if it is Available.
        UPDLOCK keeps the plot's row locked until the transaction ends.
        """
        row = cursor.execute("SELECT PlotName, Status FROM Plots WITH (UPDLOCK) WHERE PlotID = ?",
                             (plotID,)).fetchone()
        if row is None:
            return "The selected plot no longer exists."
        if row[1].strip() != "Available":
            return f"Plot {row[0].strip()} is {row[1].strip()}. Only Available plots can be used for a crop."
        return None

    def populate_cropcycle(self):
        try:
            # Columns are named explicitly so the order always matches the table headers
            # Show the plot name, crop name and the Manager's name (from Users) instead of IDs
            rows = fetch_all("""SELECT CropcycleID,PlotName, ProductName, Username, PlantedDate, HarvestDate,
                                        CC.Quantity, CC.Unit
                                FROM CropCycle CC JOIN Products P ON P.ProductID=CC.CropID JOIN Plots Pl on Pl.PlotID=CC.PLotID
                                JOIN Users U ON U.UserID=CC.Manager""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the crop cycles")
            return

        fill_table(self.cropCycleTable, rows)

        header = self.cropCycleTable.horizontalHeader()
        for column in range(8):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_cropcycle_data(self):
        selected_row = get_selected_row(self.cropCycleTable)
        if selected_row is None:
            return
        # Columns: 0 Production ID, 1 Plot Name, 2 Crop, 3 Manager, 4 Planted date, 5 Harvest date,
        #          6 Quantity, 7 Unit
        self.cycleID.setText(get_cell_text(self.cropCycleTable, selected_row, 0).strip())
        self.quantity.setText(get_cell_text(self.cropCycleTable, selected_row, 6))
        set_combo(self.plot, get_cell_text(self.cropCycleTable, selected_row, 1))
        set_combo(self.crop, get_cell_text(self.cropCycleTable, selected_row, 2))
        set_combo(self.manager, get_cell_text(self.cropCycleTable, selected_row, 3))
        planted = QDate.fromString(get_cell_text(self.cropCycleTable, selected_row, 4)[:10], DATE_FORMAT)
        if planted.isValid():
            self.plantingDate.setDate(planted)
        # The harvest date follows from the planting date and the crop (update_harvest_date)
        self.update_harvest_date()

    def _read_form(self):
        """Returns (cycle, crop, plot, manager, planted, harvest, quantity), or None if the form is not valid."""
        cycleID = self.cycleID.text().strip()
        # The drop-downs show names; the matching ID is stored with each item
        cropID = self.crop.currentData() or ""
        plotID = self.plot.currentData() or ""
        # Always the logged-in Manager (the Manager drop-down cannot be changed by hand)
        manager = current_user["UserID"] or ""
        planted = self.plantingDate.date()
        quantityText = self.quantity.text().strip()

        if not check_required_fields(self, {"Cycle ID": cycleID, "Crop": cropID, "Plot": plotID,
                                            "Manager": manager, "Quantity": quantityText}):
            return None

        # The harvest date = planting date + the crop's growth duration (from the Crops table)
        days = self.growthDays.get(cropID)
        if days is None:
            QtWidgets.QMessageBox.warning(
                self, "Invalid Growth Duration",
                f"The growth duration of {self.crop.currentText()} is not a number of days, "
                "so the harvest date cannot be worked out.\n\n"
                "An Admin can fix it in the Crops table (e.g. 120 days).")
            return None
        harvest = planted.addDays(days)

        # The harvested quantity, in grams (the unit of crops in the inventory and the recipes)
        quantity = parse_whole_number(self, "Quantity", quantityText)
        if quantity is None:
            return None
        if quantity == 0:
            QtWidgets.QMessageBox.warning(self, "Invalid Input", "Quantity must be greater than 0.")
            return None
        return (cycleID, cropID, plotID, manager,
                planted.toString(DATE_FORMAT), harvest.toString(DATE_FORMAT), quantity)

    def addcropcycle(self):
        if not check_role(self, "Manager", "add crop production"):
            return
        values = self._read_form()
        if values is None:
            return
        cycleID, cropID, plotID, manager, planted, harvest, quantity = values

        sql_query = """INSERT INTO CropCycle
                           (CropcycleID, CropID, PlotID, PlantedDate, HarvestDate, Manager, Quantity, Unit)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'g')"""
        try:
            # The crop cycle and the inventory change are saved together, or neither is saved
            with transaction() as cursor:
                # Only an Available plot can be used for a new crop
                plotProblem = self._plot_problem(cursor, plotID)
                problems = []
                if plotProblem is None:
                    # The harvest is added to the inventory
                    problems = apply_stock_changes(cursor, [(cropID, quantity, CROP_UNIT)])
                    if not problems:
                        # A new ID is made here, inside the transaction (the ID box only shows a preview)
                        cycleID = next_id(cursor, *CROP_CYCLE_ID)
                        cursor.execute(sql_query, (cycleID, cropID, plotID, planted, harvest, manager, quantity))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the crop cycle")
            return

        if plotProblem is not None:
            QtWidgets.QMessageBox.warning(self, "Plot Not Available", plotProblem)
            self.populate_lists()   # the plot's status has changed since the list was loaded
            return
        if problems:
            # e.g. the inventory keeps this crop in kg instead of g
            QtWidgets.QMessageBox.warning(
                self, "Inventory Not Updated", "The crop cycle was not saved:\n\n" + "\n".join(problems))
            return

        # Reload the table so it shows the plot, crop and Manager names
        self.populate_cropcycle()
        QtWidgets.QMessageBox.information(
            self, "Crop Cycle Added", f"Cycle ID: {cycleID} has been inserted successfully.")
        self.clear_ccform()

    def updatecropcycle(self):
        if not check_role(self, "Manager", "update crop production"):
            return
        selected_row = check_row_selected(self, self.cropCycleTable, "crop cycle")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.cropCycleTable, selected_row, 0).strip()

        values = self._read_form()
        if values is None:
            return
        cycleID, cropID, plotID, manager, planted, harvest, quantity = values

        if cycleID != selectedID:
            QtWidgets.QMessageBox.warning(
                self, "Cycle ID Cannot Be Changed",
                f"The selected crop cycle has ID {selectedID}. The Cycle ID cannot be changed.\n\n"
                "To use a different ID, add a new crop cycle instead.")
            return

        # The Manager is not changed: the record stays with the Manager who added it
        sql_query = """UPDATE CropCycle
                       SET CropID = ?, PlotID = ?, PlantedDate = ?, HarvestDate = ?, Quantity = ?
                       WHERE CropcycleID = ?"""
        try:
            # The crop cycle and the inventory change are saved together, or neither is saved
            with transaction() as cursor:
                # The record as it is now (None means it no longer exists).
                # UPDLOCK keeps it locked until the transaction ends.
                old = cursor.execute("""SELECT CropID, Quantity, PlotID FROM CropCycle WITH (UPDLOCK)
                                        WHERE CropcycleID = ?""", (selectedID,)).fetchone()
                plotProblem = None
                problems = []
                if old is not None:
                    # The crop can only be moved to another plot if that plot is Available
                    if plotID != old[2].strip():
                        plotProblem = self._plot_problem(cursor, plotID)
                    if plotProblem is None:
                        # Take the old harvest back out of the inventory and add the new one
                        changes = []
                        if old[1] is not None:
                            changes.append((old[0].strip(), -old[1], CROP_UNIT))
                        changes.append((cropID, quantity, CROP_UNIT))
                        problems = apply_stock_changes(cursor, changes)
                        if not problems:
                            cursor.execute(sql_query, (cropID, plotID, planted, harvest, quantity, selectedID))
        except pyodbc.Error as error:
            show_database_error(self, error, f"update crop cycle {cycleID}")
            return

        if old is None:
            QtWidgets.QMessageBox.warning(
                self, "Crop Cycle Not Found",
                f"Cycle ID: {cycleID} was not found in the database. It may have been deleted.")
            return
        if plotProblem is not None:
            QtWidgets.QMessageBox.warning(self, "Plot Not Available", plotProblem)
            return
        if problems:
            # e.g. some of the old harvest has already been used, so it cannot be taken back out
            QtWidgets.QMessageBox.warning(
                self, "Inventory Not Updated", "The crop cycle was not updated:\n\n" + "\n".join(problems))
            return

        # Reload the table so it shows the new plot and crop names
        self.populate_cropcycle()
        QtWidgets.QMessageBox.information(
            self, "Crop Cycle Updated", f"Cycle ID: {cycleID} has been updated successfully.")
        self.clear_ccform()

    def deletecropcycle(self):
        if not check_role(self, "Manager", "delete crop production"):
            return
        selected_row = check_row_selected(self, self.cropCycleTable, "crop cycle")
        if selected_row is None:
            return
        cycleID = get_cell_text(self.cropCycleTable, selected_row, 0).strip()

        try:
            # The delete and the inventory change are saved together, or neither is saved
            with transaction() as cursor:
                # The record as it is now (None means it no longer exists).
                # UPDLOCK keeps it locked until the transaction ends.
                old = cursor.execute("SELECT CropID, Quantity FROM CropCycle WITH (UPDLOCK) WHERE CropcycleID = ?",
                                     (cycleID,)).fetchone()
                problems = []
                if old is not None:
                    # Take the harvest back out of the inventory (nothing to do if it was not harvested)
                    changes = [] if old[1] is None else [(old[0].strip(), -old[1], CROP_UNIT)]
                    problems = apply_stock_changes(cursor, changes)
                    if not problems:
                        cursor.execute("DELETE FROM CropCycle WHERE CropcycleID = ?", (cycleID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete crop cycle {cycleID}")
            return

        if old is None:
            QtWidgets.QMessageBox.warning(
                self, "Crop Cycle Not Found",
                f"Cycle ID: {cycleID} was not found in the database. It may have been deleted.")
            self.populate_cropcycle()   # reload so the old row disappears from the table
            return
        if problems:
            # e.g. the wheat has already been used to make flour, so it cannot be taken back out
            QtWidgets.QMessageBox.warning(
                self, "Cannot Delete Crop Cycle",
                "The crop cycle was not deleted, because the inventory cannot be undone:\n\n" + "\n".join(problems))
            return

        self.cropCycleTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Crop Cycle Deleted", f"Cycle ID: {cycleID} has been deleted successfully.")
        self.clear_ccform()

    def clear_ccform(self):
        self.cropCycleTable.clearSelection()
        self.cycleID.setText(preview_id(*CROP_CYCLE_ID))
        self.crop.setCurrentIndex(0)
        self.select_available_plot()   # a new crop needs an Available plot
        self.quantity.clear()
        # A Manager always sees their own name (new crop production is saved under them)
        set_combo(self.manager, current_user["Username"] or "")
        self.clear_dates()

    def clear_dates(self):
        self.plantingDate.setDate(QDate.currentDate())
        self.update_harvest_date()   # harvest date = planting date + growth duration
