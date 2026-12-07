from PyQt6 import QtWidgets, uic
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected, parse_whole_number)

# Units used in the FarmFlow data
UNITS = ["g", "kg", "ml", "litre", "unit", "jar", "piece"]


def set_combo(combo, text):
    """Selects `text` in a drop-down (does nothing if it is not in the list)."""
    index = combo.findText(text.strip())
    if index >= 0:
        combo.setCurrentIndex(index)


class IngredientsWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("RecipeIngredient.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.ingredientsSearch = add_search_bar(self.ingredientsTable, "Search recipe ingredients...")
        self.unit.addItems(UNITS)
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_lists():
            self.populate_ingredients()
        self.ingredientsTable.itemSelectionChanged.connect(self.get_selected_ingredient_data)
        self.addButton.clicked.connect(self.addingredient)
        self.updateButton.clicked.connect(self.updateingredient)
        self.deleteButton.clicked.connect(self.deleteingredient)
        self.clearButton.clicked.connect(self.clear_form)

    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def clear_form(self):
        self.ingredientsTable.clearSelection()
        self.recipe.setCurrentIndex(0)
        self.ingredient.setCurrentIndex(0)
        self.quantity.clear()
        self.unit.setCurrentIndex(0)

    def populate_lists(self):
        """Fills the Recipe and Ingredient drop-downs. Returns False if the database could not be read."""
        try:
            recipes = fetch_all("SELECT RecipeID FROM Recipe ORDER BY RecipeID")
            products = fetch_all("SELECT ProductID FROM Products ORDER BY ProductID")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipe ingredient lists")
            return False

        for combo, rows in ((self.recipe, recipes), (self.ingredient, products)):
            combo.clear()
            for row in rows:
                combo.addItem(str(row[0]).strip())
        return True

    def populate_ingredients(self):
        try:
            rows = fetch_all("""SELECT RecipeID, IngredientProductID, Quantity, Unit
                                FROM RecipeIngredient""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipe ingredients")
            return

        fill_table(self.ingredientsTable, rows)

        header = self.ingredientsTable.horizontalHeader()
        for column in range(4):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_ingredient_data(self):
        selected_row = get_selected_row(self.ingredientsTable)
        if selected_row is None:
            return
        set_combo(self.recipe, get_cell_text(self.ingredientsTable, selected_row, 0))
        set_combo(self.ingredient, get_cell_text(self.ingredientsTable, selected_row, 1))
        self.quantity.setText(get_cell_text(self.ingredientsTable, selected_row, 2))
        set_combo(self.unit, get_cell_text(self.ingredientsTable, selected_row, 3))

    def _read_form(self):
        """Returns (recipe, ingredient, quantity, unit), or None if the form is not valid."""
        recipeID = self.recipe.currentText()
        ingredientID = self.ingredient.currentText()
        unit = self.unit.currentText()

        if not check_required_fields(self, {"Recipe ID": recipeID, "Ingredient Product ID": ingredientID,
                                            "Quantity": self.quantity.text(), "Unit": unit}):
            return None
        quantity = parse_whole_number(self, "Quantity", self.quantity.text())
        if quantity is None:
            return None
        return recipeID, ingredientID, quantity, unit

    def addingredient(self):
        values = self._read_form()
        if values is None:
            return
        recipeID, ingredientID, quantity, unit = values

        sql_query = """INSERT INTO RecipeIngredient (RecipeID, IngredientProductID, Quantity, Unit)
                       VALUES (?, ?, ?, ?)"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (recipeID, ingredientID, quantity, unit))
        except pyodbc.Error as error:
            # e.g. this ingredient is already in the recipe -> "ID already exists" message
            show_database_error(self, error, "add the recipe ingredient")
            return

        add_table_row(self.ingredientsTable, [recipeID, ingredientID, quantity, unit])
        QtWidgets.QMessageBox.information(
            self, "Ingredient Added", f"{ingredientID} has been added to recipe {recipeID}.")
        self.clear_form()

    def updateingredient(self):
        selected_row = check_row_selected(self, self.ingredientsTable, "recipe ingredient")
        if selected_row is None:
            return
        selectedRecipe = get_cell_text(self.ingredientsTable, selected_row, 0).strip()
        selectedIngredient = get_cell_text(self.ingredientsTable, selected_row, 1).strip()

        values = self._read_form()
        if values is None:
            return
        recipeID, ingredientID, quantity, unit = values

        # Recipe + ingredient together identify the row, so neither can be changed here
        if recipeID != selectedRecipe or ingredientID != selectedIngredient:
            QtWidgets.QMessageBox.warning(
                self, "Recipe or Ingredient Cannot Be Changed",
                f"The selected row is {selectedIngredient} in recipe {selectedRecipe}. "
                "The recipe and ingredient cannot be changed.\n\n"
                "To use a different ingredient, delete this row and add a new one instead.")
            return

        sql_query = """UPDATE RecipeIngredient
                       SET Quantity = ?, Unit = ?
                       WHERE RecipeID = ? AND IngredientProductID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (quantity, unit, selectedRecipe, selectedIngredient))
                rows_updated = cursor.rowcount
        except pyodbc.Error as error:
            show_database_error(self, error, f"update {ingredientID} in recipe {recipeID}")
            return

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Ingredient Not Found",
                f"{ingredientID} was not found in recipe {recipeID}. It may have been deleted.")
            return

        self.ingredientsTable.setItem(selected_row, 2, QTableWidgetItem(str(quantity)))
        self.ingredientsTable.setItem(selected_row, 3, QTableWidgetItem(unit))
        QtWidgets.QMessageBox.information(
            self, "Ingredient Updated", f"{ingredientID} in recipe {recipeID} has been updated successfully.")
        self.clear_form()

    def deleteingredient(self):
        selected_row = check_row_selected(self, self.ingredientsTable, "recipe ingredient")
        if selected_row is None:
            return
        recipeID = get_cell_text(self.ingredientsTable, selected_row, 0).strip()
        ingredientID = get_cell_text(self.ingredientsTable, selected_row, 1).strip()

        sql_query = """DELETE FROM RecipeIngredient
                       WHERE RecipeID = ? AND IngredientProductID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (recipeID, ingredientID))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete {ingredientID} from recipe {recipeID}")
            return

        self.ingredientsTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Ingredient Deleted", f"{ingredientID} has been removed from recipe {recipeID}.")
        self.clear_form()