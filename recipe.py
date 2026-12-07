from PyQt6 import QtWidgets, uic
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, fetch_one, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected, parse_whole_number)


def set_combo(combo, text):
    """Selects `text` in a drop-down (does nothing if it is not in the list)."""
    index = combo.findText(text.strip())
    if index >= 0:
        combo.setCurrentIndex(index)


class RecipeWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("RecipeManagement.ui", self)

        # The widgets in RecipeManagement.ui kept their old names ("_2" etc.),
        # so give them names that say what they hold
        self.recipeID = self.recipeName_2            # Recipe ID
        self.workstation = self.workstation_2        # Workstation ID (drop-down)
        self.outputProduct = self.outputProduct_2    # Output Product ID (drop-down)
        self.outputQty = self.outputQuantity         # Output Quantity
        self.unit = self.outputQuantity_2            # Unit

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.recipeSearch = add_search_bar(self.recipeTable, "Search recipes...")
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_lists():
            self.populate_recipes()
        self.recipeTable.itemSelectionChanged.connect(self.get_selected_recipe_data)
        self.addButton.clicked.connect(self.addrecipe)
        self.updateButton.clicked.connect(self.updaterecipe)
        self.deleteButton.clicked.connect(self.deleterecipe)
        self.clearButton.clicked.connect(self.clear_form)

    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def clear_form(self):
        self.recipeTable.clearSelection()
        self.recipeID.clear()
        self.workstation.setCurrentIndex(0)
        self.outputProduct.setCurrentIndex(0)
        self.outputQty.clear()
        self.unit.clear()

    def populate_lists(self):
        """Fills the Workstation and Output Product drop-downs. Returns False if the database could not be read."""
        try:
            workstations = fetch_all("SELECT WorkstationID FROM Workstations ORDER BY WorkstationID")
            # A recipe makes a manufactured product
            products = fetch_all("""SELECT ProductID FROM Products
                                    WHERE ProductCategory = 'Manufactured Product'
                                    ORDER BY ProductID""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipe lists")
            return False

        for combo, rows in ((self.workstation, workstations), (self.outputProduct, products)):
            combo.clear()
            for row in rows:
                combo.addItem(str(row[0]).strip())
        return True

    def populate_recipes(self):
        try:
            rows = fetch_all("""SELECT RecipeID, WorkstationID, OutputProductID, OutputProductQuantity, Unit
                                FROM Recipe""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipes")
            return

        fill_table(self.recipeTable, rows)

        header = self.recipeTable.horizontalHeader()
        for column in range(5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_recipe_data(self):
        selected_row = get_selected_row(self.recipeTable)
        if selected_row is None:
            return
        self.recipeID.setText(get_cell_text(self.recipeTable, selected_row, 0).strip())
        set_combo(self.workstation, get_cell_text(self.recipeTable, selected_row, 1))
        set_combo(self.outputProduct, get_cell_text(self.recipeTable, selected_row, 2))
        self.outputQty.setText(get_cell_text(self.recipeTable, selected_row, 3))
        self.unit.setText(get_cell_text(self.recipeTable, selected_row, 4))

    def _read_form(self):
        """Returns (recipe, workstation, product, quantity, unit), or None if the form is not valid."""
        recipeID = self.recipeID.text().strip()
        workstationID = self.workstation.currentText()
        productID = self.outputProduct.currentText()
        unit = self.unit.text().strip()

        if not check_required_fields(self, {"Recipe ID": recipeID, "Workstation ID": workstationID,
                                            "Output Product ID": productID,
                                            "Output Quantity": self.outputQty.text(), "Unit": unit}):
            return None
        quantity = parse_whole_number(self, "Output Quantity", self.outputQty.text())
        if quantity is None:
            return None
        return recipeID, workstationID, productID, quantity, unit

    def addrecipe(self):
        values = self._read_form()
        if values is None:
            return
        recipeID, workstationID, productID, quantity, unit = values

        sql_query = """INSERT INTO Recipe
                           (RecipeID, WorkstationID, OutputProductID, OutputProductQuantity, Unit)
                       VALUES (?, ?, ?, ?, ?)"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (recipeID, workstationID, productID, quantity, unit))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the recipe")
            return

        add_table_row(self.recipeTable, [recipeID, workstationID, productID, quantity, unit])
        QtWidgets.QMessageBox.information(
            self, "Recipe Added", f"Recipe ID: {recipeID} has been inserted successfully.")
        self.clear_form()

    def updaterecipe(self):
        selected_row = check_row_selected(self, self.recipeTable, "recipe")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.recipeTable, selected_row, 0).strip()

        values = self._read_form()
        if values is None:
            return
        recipeID, workstationID, productID, quantity, unit = values

        # Recipe ingredients point to the recipe ID, so it cannot be changed here
        if recipeID != selectedID:
            QtWidgets.QMessageBox.warning(
                self, "Recipe ID Cannot Be Changed",
                f"The selected recipe has ID {selectedID}. The Recipe ID cannot be changed.\n\n"
                "To use a different ID, add a new recipe instead.")
            return

        sql_query = """UPDATE Recipe
                       SET WorkstationID = ?, OutputProductID = ?, OutputProductQuantity = ?, Unit = ?
                       WHERE RecipeID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (workstationID, productID, quantity, unit, selectedID))
                rows_updated = cursor.rowcount
        except pyodbc.Error as error:
            show_database_error(self, error, f"update recipe {recipeID}")
            return

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Recipe Not Found",
                f"Recipe ID: {recipeID} was not found in the database. It may have been deleted.")
            return

        for column, value in enumerate([workstationID, productID, quantity, unit], start=1):
            self.recipeTable.setItem(selected_row, column, QTableWidgetItem(str(value)))
        QtWidgets.QMessageBox.information(
            self, "Recipe Updated", f"Recipe ID: {recipeID} has been updated successfully.")
        self.clear_form()

    def deleterecipe(self):
        selected_row = check_row_selected(self, self.recipeTable, "recipe")
        if selected_row is None:
            return
        recipeID = get_cell_text(self.recipeTable, selected_row, 0).strip()

        # A recipe's ingredient list belongs to it, so it is deleted with the recipe.
        # Ask first, because that removes data from another screen too.
        try:
            count = fetch_one("SELECT COUNT(*) FROM RecipeIngredient WHERE RecipeID = ?", (recipeID,))[0]
        except pyodbc.Error as error:
            show_database_error(self, error, f"check recipe {recipeID}")
            return
        if count > 0:
            answer = QtWidgets.QMessageBox.question(
                self, "Delete Recipe",
                f"Recipe {recipeID} has {count} ingredient(s) listed.\n\n"
                "Deleting the recipe will delete its ingredients too. Continue?")
            if answer != QtWidgets.QMessageBox.StandardButton.Yes:
                return

        try:
            # Both deletes are saved together, or neither is saved
            with transaction() as cursor:
                cursor.execute("DELETE FROM RecipeIngredient WHERE RecipeID = ?", (recipeID,))
                cursor.execute("DELETE FROM Recipe WHERE RecipeID = ?", (recipeID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete recipe {recipeID}")
            return

        self.recipeTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Recipe Deleted", f"Recipe ID: {recipeID} has been deleted successfully.")
        self.clear_form()