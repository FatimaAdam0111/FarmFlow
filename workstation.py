from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtWidgets import QScrollArea
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, show_database_error
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected)


def set_combo(combo, text):
    """Selects `text` in a drop-down (does nothing if it is not in the list)."""
    index = combo.findText(text.strip())
    if index >= 0:
        combo.setCurrentIndex(index)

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


        self.recipeID = self.recipeName           # Recipe ID
        self.workstation = self.workstation        # Workstation ID (drop-down)   
        self.outputQty = self.outputQuantity         # Output Quantity
        self.unit = self.unit1           # Unit

        self.recipeSearch = add_search_bar(self.recipeTable, "Search recipes...")
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_lists():
            self.populate_recipes()
        self.recipeTable.itemSelectionChanged.connect(self.get_selected_recipe_data)
        self.addButton.clicked.connect(self.addrecipe)
        self.updateButton1.clicked.connect(self.updaterecipe)
        self.deleteButton1.clicked.connect(self.deleterecipe)
        self.clearButton1.clicked.connect(self.clear_rform)


        self.ingredientsSearch = add_search_bar(self.ingredientsTable, "Search recipe ingredients...")
        self.unit.addItems(UNITS)
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_lists():
            self.populate_ingredients()
        self.ingredientsTable.itemSelectionChanged.connect(self.get_selected_ingredient_data)
        self.addButton2.clicked.connect(self.addingredient)
        self.updateButton2.clicked.connect(self.updateingredient)
        self.deleteButton2.clicked.connect(self.deleteingredient)
        self.clearButton2.clicked.connect(self.clear_iform)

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


    def clear_rform(self):
        self.recipeTable.clearSelection()
        self.recipeID.clear()
        self.workstation.setCurrentIndex(0)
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

        # for combo, rows in ((self.workstation, workstations)):
        #     combo.clear()
        #     for row in rows:
        #         combo.addItem(str(row[0]).strip())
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
        #set_combo(self.outputProduct, get_cell_text(self.recipeTable, selected_row, 2))
        self.outputQty.setText(get_cell_text(self.recipeTable, selected_row, 3))
        self.unit.setText(get_cell_text(self.recipeTable, selected_row, 4))

    def _read_form(self):
        """Returns (recipe, workstation, product, quantity, unit), or None if the form is not valid."""
        recipeID = self.recipeID.text().strip()
        workstationID = self.workstation.currentText()
        #productID = self.outputProduct.currentText()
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
        self.clear_rform()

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
        self.clear_rform()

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
        self.clear_rform()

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
        self.clear_iform()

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
        self.clear_iform()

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
        self.clear_iform()