from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtWidgets import QScrollArea
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, fetch_one, show_database_error
# Automatic IDs (see db.py)
from db import next_id, preview_id, WORKSTATION_ID, RECIPE_ID, PRODUCTION_ID
# Inventory changes made by production (see db.py)
from db import apply_stock_changes
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected, parse_whole_number)
from PyQt6.QtCore import QDate
# The logged-in user and role checks (see session.py)
from session import current_user, check_role

DATE_FORMAT = "yyyy-MM-dd"
# Units used in the FarmFlow data
UNITS = ["g", "kg", "ml", "litre", "unit", "jar", "piece"]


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

        content.setMinimumSize(1600, 1200)

        scroll.setWidget(content)
        self.setCentralWidget(scroll)

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.workstationSearch = add_search_bar(self.workstationTable, "Search workstations...")
        # A workstation is assigned to a Manager, typed by username (the table shows usernames too)
        self.description.setPlaceholderText("Manager's username, e.g. manager1")
        self.populate_workstation()
        self.workstationTable.itemSelectionChanged.connect(self.get_selected_workstation_data)
        self.addWorkstationButton.clicked.connect(self.addworkstation)
        self.updateButton.clicked.connect(self.updateworkstation)
        self.deleteButton.clicked.connect(self.deleteworkstation)
        self.clearButton.clicked.connect(self.clear_form)


        self.recipeID = self.recipeName           # Recipe ID
        self.outputProduct = self.workstation      # Output product (drop-down, labelled "Product Name" in the .ui)
        self.outputQty = self.outputQuantity         # Output Quantity
        self.recipeUnit = self.unit1     # Unit of the recipe (self.unit is the ingredient Unit drop-down)

        self.recipeSearch = add_search_bar(self.recipeTable, "Search recipes...")
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_rlists():
            self.populate_recipes()
        self.recipeTable.itemSelectionChanged.connect(self.get_selected_recipe_data)
        self.addButton.clicked.connect(self.addrecipe)
        self.updateButton1.clicked.connect(self.updaterecipe)
        self.deleteButton1.clicked.connect(self.deleterecipe)
        self.clearButton1.clicked.connect(self.clear_rform)


        self.shownRecipeID = ""   # the recipe whose ingredients the table shows (none yet)
        self.ingredientsSearch = add_search_bar(self.ingredientsTable, "Search recipe ingredients...")
        # The table shows the ingredient's name. A hidden 4th column keeps its product ID
        # (used by update and delete).
        self.ingredientsTable.setColumnCount(4)
        self.ingredientsTable.setColumnHidden(3, True)
        self.unit.addItems(UNITS)
        # Only load the table if the drop-downs loaded, so a down database shows one message
        if self.populate_ilists():
            self.populate_ingredients()
        self.ingredientsTable.itemSelectionChanged.connect(self.get_selected_ingredient_data)
        self.addButton2.clicked.connect(self.addingredient)
        self.updateButton2.clicked.connect(self.updateingredient)
        self.deleteButton2.clicked.connect(self.deleteingredient)
        self.clearButton2.clicked.connect(self.clear_iform)

        # Workstation production: the Manager picks a product by its recipe
        self.productionSearch = add_search_bar(self.productionTable, "Search workstation production...")
        self.orderDate_2.setDate(QDate.currentDate())
        self.quantity_3.setPlaceholderText("Amount to make, in the recipe's unit")
        # The unit always comes from the recipe, so it cannot be picked by hand
        self.unit_2.setEnabled(False)
        # Extra columns after the five in the .ui file: which workstation and which Manager,
        # and a hidden column that keeps the recipe ID (used to fill in the form)
        self.productionTable.setColumnCount(8)
        self.productionTable.setHorizontalHeaderItem(5, QTableWidgetItem("Workstation"))
        self.productionTable.setHorizontalHeaderItem(6, QTableWidgetItem("Manager"))
        self.productionTable.setColumnHidden(7, True)
        if self.populate_production_recipes():
            self.populate_production()
        self.product_2.currentIndexChanged.connect(self.show_recipe_unit)
        self.productionTable.itemSelectionChanged.connect(self.get_selected_production_data)
        self.addOrderButton_2.clicked.connect(self.addproduction)
        self.updateButton_4.clicked.connect(self.updateproduction)
        self.deleteButton_4.clicked.connect(self.deleteproduction)
        self.clearButton_4.clicked.connect(self.clear_production_form)

        # Role-based access: only Admins change workstations, recipes and their ingredients,
        # only Managers record production. Everyone can view and search.
        # The buttons stay clickable for everyone: each add/update/delete function
        # starts with check_role(), which shows "Access Denied" to the wrong role.

        # IDs are made automatically when a record is added, so they cannot be typed.
        # Each ID box shows the ID the next new record will get.
        for idBox in (self.workstationID, self.recipeID, self.orderID_2):
            idBox.setReadOnly(True)
        self.workstationID.setText(preview_id(*WORKSTATION_ID))
        self.recipeID.setText(preview_id(*RECIPE_ID))
        self.orderID_2.setText(preview_id(*PRODUCTION_ID))

    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def clear_form(self):
        self.workstationTable.clearSelection()
        self.workstationID.setText(preview_id(*WORKSTATION_ID))
        self.workstationName.clear()
        self.description.clear()   # this box holds the "Assigned To" Manager's username
        self.populate_recipes()    # no workstation selected -> show all recipes again
        self.populate_ingredients()   # and no recipe selected -> no ingredients

    def populate_workstation(self):
        try:
            # Show the assigned Manager's username (from Users) instead of the user ID
            rows = fetch_all("""SELECT W.WorkstationID, W.WorkstationName, U.Username
                                FROM Workstations W JOIN Users U ON U.UserID = W.AssignedTo""")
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
        # Show the recipes of this workstation (no recipe is selected yet, so no ingredients)
        self.populate_recipes()
        self.populate_ingredients()

    def _read_form(self):
        """Returns (id, name, assigned_to user ID, assigned_to username), or None if the form is not valid."""
        workstationID = self.workstationID.text().strip()
        workstationName = self.workstationName.text().strip()
        assignedTo = self.description.text().strip()   # the Manager's username
        if not check_required_fields(self, {"Workstation ID": workstationID,
                                            "Workstation Name": workstationName,
                                            "Assigned To (Manager's username)": assignedTo}):
            return None

        # The Workstations table stores the user ID, so look it up from the username
        try:
            manager = fetch_one("SELECT UserID, Username FROM Users WHERE Username = ? AND Role = 'Manager'",
                                (assignedTo,))
        except pyodbc.Error as error:
            show_database_error(self, error, "check the Assigned To username")
            return None
        if manager is None:
            QtWidgets.QMessageBox.warning(
                self, "Manager Not Found",
                f"There is no Manager with the username \"{assignedTo}\".\n\n"
                "A workstation can only be assigned to a Manager, e.g. manager1.")
            return None
        return workstationID, workstationName, manager[0], manager[1]

    def addworkstation(self):
        if not check_role(self, "Admin", "add workstations"):
            return
        values = self._read_form()
        if values is None:
            return
        workstationID, workstationName, assignedTo, assignedName = values

        sql_query = """INSERT INTO workstations (WorkstationID, WorkstationName, AssignedTo)
                       VALUES (?, ?, ?)"""
        try:
            with transaction() as cursor:
                # A new ID is made here, inside the transaction (the ID box only shows a preview)
                workstationID = next_id(cursor, *WORKSTATION_ID)
                cursor.execute(sql_query, (workstationID, workstationName, assignedTo))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the workstation")
            return

        add_table_row(self.workstationTable, [workstationID, workstationName, assignedName])
        QtWidgets.QMessageBox.information(
            self, "Workstation Added", f"Workstation ID: {workstationID} has been inserted successfully.")
        self.clear_form()

    def updateworkstation(self):
        if not check_role(self, "Admin", "update workstations"):
            return
        selected_row = check_row_selected(self, self.workstationTable, "workstation")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.workstationTable, selected_row, 0)

        values = self._read_form()
        if values is None:
            return
        workstationID, workstationName, assignedTo, assignedName = values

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
        self.workstationTable.setItem(selected_row, 2, QTableWidgetItem(assignedName))
        # The production drop-down and table show the workstation's name
        self.populate_production_recipes()
        self.populate_production()
        QtWidgets.QMessageBox.information(
            self, "Workstation Updated", f"Workstation ID: {workstationID} has been updated successfully.")
        self.clear_form()

    def deleteworkstation(self):
        if not check_role(self, "Admin", "delete workstations"):
            return
        selected_row = check_row_selected(self, self.workstationTable, "workstation")
        if selected_row is None:
            return
        workstationID = get_cell_text(self.workstationTable, selected_row, 0)
        workstationName = get_cell_text(self.workstationTable, selected_row, 1)

        # Ask first, because a deleted workstation cannot be brought back
        answer = QtWidgets.QMessageBox.question(
            self, "Delete Workstation",
            f"Delete workstation {workstationID.strip()} ({workstationName.strip()})?\n\nThis cannot be undone.")
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return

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
        self.recipeID.setText(preview_id(*RECIPE_ID))
        self.outputProduct.setCurrentIndex(0)
        self.outputQty.clear()
        self.recipeUnit.clear()
        self.populate_ingredients()   # no recipe selected -> no ingredients shown

    def populate_rlists(self):
        """Fills the recipe's Product Name drop-down. Returns False if the database could not be read."""
        try:
            # A recipe makes a manufactured product
            products = fetch_all("""SELECT ProductID, ProductName FROM Products
                                    WHERE ProductCategory = 'Manufactured Product'
                                    ORDER BY ProductID""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipe lists")
            return False

        # The drop-down shows the product name and keeps the product ID hidden
        self.outputProduct.clear()
        for productID, productName in products:
            self.outputProduct.addItem(productName, productID.strip())
        return True

    def populate_recipes(self):
        try:
            # Only the recipes of the selected workstation (all recipes when none is selected)
            selected_row = get_selected_row(self.workstationTable)
            workstationID = "" if selected_row is None else get_cell_text(self.workstationTable, selected_row, 0).strip()
            rows = fetch_all("""SELECT R.RecipeID, P.ProductName, R.OutputProductQuantity, R.Unit
                                FROM Recipe R JOIN Products P ON P.ProductID = R.OutputProductID
                                WHERE R.WorkstationID = ? OR ? = ''""", (workstationID, workstationID))
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipes")
            return

        fill_table(self.recipeTable, rows)

        header = self.recipeTable.horizontalHeader()
        for column in range(4):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_recipe_data(self):
        selected_row = get_selected_row(self.recipeTable)
        if selected_row is None:
            return
        self.recipeID.setText(get_cell_text(self.recipeTable, selected_row, 0).strip())
        # Columns: 0 Recipe ID, 1 Product Name, 2 Quantity, 3 Unit
        set_combo(self.outputProduct, get_cell_text(self.recipeTable, selected_row, 1))
        self.outputQty.setText(get_cell_text(self.recipeTable, selected_row, 2))
        self.recipeUnit.setText(get_cell_text(self.recipeTable, selected_row, 3))
        # Show the ingredients of this recipe
        self.populate_ingredients()

    def _read_rform(self):
        """Returns (recipe, product, quantity, unit), or None if the form is not valid."""
        recipeID = self.recipeID.text().strip()
        productID = self.outputProduct.currentData() or ""   # the drop-down shows the name, keeps the ID
        unit = self.recipeUnit.text().strip()

        if not check_required_fields(self, {"Recipe ID": recipeID, "Product Name": productID,
                                            "Output Quantity": self.outputQty.text(), "Unit": unit}):
            return None
        quantity = parse_whole_number(self, "Output Quantity", self.outputQty.text())
        if quantity is None:
            return None
        # Production makes whole batches of this amount, so it cannot be 0
        if quantity == 0:
            QtWidgets.QMessageBox.warning(self, "Invalid Input", "Output Quantity must be greater than 0.")
            return None
        return recipeID, productID, quantity, unit

    def addrecipe(self):
        if not check_role(self, "Admin", "add recipes"):
            return
        values = self._read_rform()
        if values is None:
            return
        recipeID, productID, quantity, unit = values

        # The recipe belongs to the workstation selected in the Workstations table
        selected_row = get_selected_row(self.workstationTable)
        workstationID = "" if selected_row is None else get_cell_text(self.workstationTable, selected_row, 0).strip()
        if workstationID == "":
            QtWidgets.QMessageBox.warning(
                self, "No Workstation Selected",
                "Please select the workstation for this recipe in the Workstations table first.")
            return

        sql_query = """INSERT INTO Recipe
                           (RecipeID, WorkstationID, OutputProductID, OutputProductQuantity, Unit)
                       VALUES (?, ?, ?, ?, ?)"""
        try:
            with transaction() as cursor:
                # A new ID is made here, inside the transaction (the ID box only shows a preview)
                recipeID = next_id(cursor, *RECIPE_ID)
                cursor.execute(sql_query, (recipeID, workstationID, productID, quantity, unit))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the recipe")
            return

        self.populate_recipes()   # reload so the table shows the product name
        self.populate_production_recipes()   # the new recipe can be used for production straight away
        QtWidgets.QMessageBox.information(
            self, "Recipe Added", f"Recipe ID: {recipeID} has been inserted successfully.")
        self.clear_rform()

    def updaterecipe(self):
        if not check_role(self, "Admin", "update recipes"):
            return
        selected_row = check_row_selected(self, self.recipeTable, "recipe")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.recipeTable, selected_row, 0).strip()

        values = self._read_rform()
        if values is None:
            return
        recipeID, productID, quantity, unit = values

        # Recipe ingredients point to the recipe ID, so it cannot be changed here
        if recipeID != selectedID:
            QtWidgets.QMessageBox.warning(
                self, "Recipe ID Cannot Be Changed",
                f"The selected recipe has ID {selectedID}. The Recipe ID cannot be changed.\n\n"
                "To use a different ID, add a new recipe instead.")
            return

        # A recipe used for production must not change (see _recipe_in_use)
        if self._recipe_in_use(selectedID, "it cannot be changed"):
            return

        # The workstation is not changed: the recipe stays at the workstation it was added to
        sql_query = """UPDATE Recipe
                       SET OutputProductID = ?, OutputProductQuantity = ?, Unit = ?
                       WHERE RecipeID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (productID, quantity, unit, selectedID))
                rows_updated = cursor.rowcount
        except pyodbc.Error as error:
            show_database_error(self, error, f"update recipe {recipeID}")
            return

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Recipe Not Found",
                f"Recipe ID: {recipeID} was not found in the database. It may have been deleted.")
            return

        self.populate_recipes()   # reload so the table shows the product name
        self.populate_production_recipes()   # the production drop-down shows the recipe's product and unit
        QtWidgets.QMessageBox.information(
            self, "Recipe Updated", f"Recipe ID: {recipeID} has been updated successfully.")
        self.clear_rform()

    def deleterecipe(self):
        if not check_role(self, "Admin", "delete recipes"):
            return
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
        self.populate_production_recipes()   # the recipe can no longer be used for production
        QtWidgets.QMessageBox.information(
            self, "Recipe Deleted", f"Recipe ID: {recipeID} has been deleted successfully.")
        self.clear_rform()

    def _recipe_in_use(self, recipeID, action):
        """
        A recipe that has been used for production must stay as it is: updating or deleting
        that production undoes it with the recipe's ingredients, so they must not change.
        Shows a warning and returns True if the recipe has production records.
        """
        try:
            count = fetch_one("SELECT COUNT(*) FROM FarmProduction WHERE RecipeID = ?", (recipeID,))[0]
        except pyodbc.Error as error:
            show_database_error(self, error, f"check recipe {recipeID}")
            return True
        if count > 0:
            QtWidgets.QMessageBox.warning(
                self, "Recipe Already Used",
                f"Recipe {recipeID} has already been used for {count} production record(s), so {action}.\n\n"
                "To use different ingredients or amounts, add a new recipe instead.")
            return True
        return False

    def clear_iform(self):
        self.ingredientsTable.clearSelection()
        self.ingredient.setCurrentIndex(0)
        self.quantity.clear()
        self.unit.setCurrentIndex(0)

    def populate_ilists(self):
        """Fills the Ingredient drop-down. Returns False if the database could not be read."""
        try:
            products = fetch_all("SELECT ProductID, ProductName FROM Products ORDER BY ProductName")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipe ingredient lists")
            return False

        # The drop-down shows the product name and keeps the product ID hidden
        self.ingredient.clear()
        for productID, productName in products:
            self.ingredient.addItem(productName, productID.strip())
        return True

    def populate_ingredients(self):
        try:
            # Only the ingredients of the recipe selected in the Recipes table.
            # It is remembered, so add/update/delete always use the recipe the table is showing.
            selected_row = get_selected_row(self.recipeTable)
            self.shownRecipeID = "" if selected_row is None else get_cell_text(self.recipeTable, selected_row, 0).strip()
            # The ingredient's name (from Products), and its product ID for the hidden column
            rows = fetch_all("""SELECT P.ProductName, RI.Quantity, RI.Unit, RI.IngredientProductID
                                FROM RecipeIngredient RI JOIN Products P ON P.ProductID = RI.IngredientProductID
                                WHERE RI.RecipeID = ?""", (self.shownRecipeID,))
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipe ingredients")
            return

        fill_table(self.ingredientsTable, rows)

        header = self.ingredientsTable.horizontalHeader()
        for column in range(3):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_ingredient_data(self):
        selected_row = get_selected_row(self.ingredientsTable)
        if selected_row is None:
            return
        # Columns: 0 Ingredient Product (name), 1 Quantity, 2 Unit, 3 product ID (hidden)
        index = self.ingredient.findData(get_cell_text(self.ingredientsTable, selected_row, 3).strip())
        if index >= 0:
            self.ingredient.setCurrentIndex(index)
        self.quantity.setText(get_cell_text(self.ingredientsTable, selected_row, 1))
        set_combo(self.unit, get_cell_text(self.ingredientsTable, selected_row, 2))

    def _read_iform(self):
        """Returns (recipe, ingredient, quantity, unit), or None if the form is not valid."""
        recipeID = self.shownRecipeID   # the recipe whose ingredients the table is showing
        ingredientID = self.ingredient.currentData() or ""   # the drop-down shows the name, keeps the ID
        unit = self.unit.currentText()

        if recipeID == "":
            QtWidgets.QMessageBox.warning(
                self, "No Recipe Selected", "Please select a recipe in the Recipes table first.")
            return None
        if not check_required_fields(self, {"Ingredient Product": ingredientID,
                                            "Quantity": self.quantity.text(), "Unit": unit}):
            return None
        quantity = parse_whole_number(self, "Quantity", self.quantity.text())
        if quantity is None:
            return None
        # An ingredient that is not used at all does not belong in the recipe
        if quantity == 0:
            QtWidgets.QMessageBox.warning(self, "Invalid Input", "Quantity must be greater than 0.")
            return None
        return recipeID, ingredientID, quantity, unit

    def addingredient(self):
        if not check_role(self, "Admin", "add recipe ingredients"):
            return
        values = self._read_iform()
        if values is None:
            return
        recipeID, ingredientID, quantity, unit = values
        ingredientName = self.ingredient.currentText()
        # A recipe used for production must not change (see _recipe_in_use)
        if self._recipe_in_use(recipeID, "its ingredients cannot be changed"):
            return

        sql_query = """INSERT INTO RecipeIngredient (RecipeID, IngredientProductID, Quantity, Unit)
                       VALUES (?, ?, ?, ?)"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (recipeID, ingredientID, quantity, unit))
        except pyodbc.Error as error:
            # e.g. this ingredient is already in the recipe -> "ID already exists" message
            show_database_error(self, error, "add the recipe ingredient")
            return

        # Columns: name, quantity, unit and the hidden product ID
        add_table_row(self.ingredientsTable, [ingredientName, quantity, unit, ingredientID])
        QtWidgets.QMessageBox.information(
            self, "Ingredient Added", f"{ingredientName} has been added to recipe {recipeID}.")
        self.clear_iform()

    def updateingredient(self):
        if not check_role(self, "Admin", "update recipe ingredients"):
            return
        selected_row = check_row_selected(self, self.ingredientsTable, "recipe ingredient")
        if selected_row is None:
            return
        selectedRecipe = self.shownRecipeID   # the table only shows this recipe's ingredients
        selectedName = get_cell_text(self.ingredientsTable, selected_row, 0).strip()
        selectedIngredient = get_cell_text(self.ingredientsTable, selected_row, 3).strip()   # hidden product ID

        values = self._read_iform()
        if values is None:
            return
        recipeID, ingredientID, quantity, unit = values

        # Recipe + ingredient together identify the row, so neither can be changed here
        if recipeID != selectedRecipe or ingredientID != selectedIngredient:
            QtWidgets.QMessageBox.warning(
                self, "Recipe or Ingredient Cannot Be Changed",
                f"The selected row is {selectedName} in recipe {selectedRecipe}. "
                "The recipe and ingredient cannot be changed.\n\n"
                "To use a different ingredient, delete this row and add a new one instead.")
            return
        # A recipe used for production must not change (see _recipe_in_use)
        if self._recipe_in_use(recipeID, "its ingredients cannot be changed"):
            return

        sql_query = """UPDATE RecipeIngredient
                       SET Quantity = ?, Unit = ?
                       WHERE RecipeID = ? AND IngredientProductID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (quantity, unit, selectedRecipe, selectedIngredient))
                rows_updated = cursor.rowcount
        except pyodbc.Error as error:
            show_database_error(self, error, f"update {selectedName} in recipe {recipeID}")
            return

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Ingredient Not Found",
                f"{selectedName} was not found in recipe {recipeID}. It may have been deleted.")
            return

        self.ingredientsTable.setItem(selected_row, 1, QTableWidgetItem(str(quantity)))
        self.ingredientsTable.setItem(selected_row, 2, QTableWidgetItem(unit))
        QtWidgets.QMessageBox.information(
            self, "Ingredient Updated", f"{selectedName} in recipe {recipeID} has been updated successfully.")
        self.clear_iform()

    def deleteingredient(self):
        if not check_role(self, "Admin", "delete recipe ingredients"):
            return
        selected_row = check_row_selected(self, self.ingredientsTable, "recipe ingredient")
        if selected_row is None:
            return
        recipeID = self.shownRecipeID   # the table only shows this recipe's ingredients
        ingredientName = get_cell_text(self.ingredientsTable, selected_row, 0).strip()
        ingredientID = get_cell_text(self.ingredientsTable, selected_row, 3).strip()   # hidden product ID

        # A recipe used for production must not change (see _recipe_in_use)
        if self._recipe_in_use(recipeID, "its ingredients cannot be changed"):
            return
        # Ask first, because a deleted ingredient cannot be brought back
        answer = QtWidgets.QMessageBox.question(
            self, "Delete Ingredient", f"Remove {ingredientName} from recipe {recipeID}?")
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        sql_query = """DELETE FROM RecipeIngredient
                       WHERE RecipeID = ? AND IngredientProductID = ?"""
        try:
            with transaction() as cursor:
                cursor.execute(sql_query, (recipeID, ingredientID))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete {ingredientName} from recipe {recipeID}")
            return

        self.ingredientsTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Ingredient Deleted", f"{ingredientName} has been removed from recipe {recipeID}.")
        self.clear_iform()


    # ------------------------------------------------------------------
    # Workstation production (Managers only)
    #
    # A Manager makes a finished product by choosing an existing recipe.
    # The recipe says which ingredients are used, so the Manager cannot
    # make any product they like or skip the ingredients.
    # Every production changes the inventory:
    #   - the ingredients are taken out of the inventory
    #   - the finished product is added to the inventory
    # ------------------------------------------------------------------

    def populate_production_recipes(self):
        """Fills the Product drop-down with the existing recipes. Returns False if the database could not be read."""
        try:
            rows = fetch_all("""SELECT R.RecipeID, P.ProductName, W.WorkstationName, R.Unit
                                FROM Recipe R
                                JOIN Products P ON P.ProductID = R.OutputProductID
                                JOIN Workstations W ON W.WorkstationID = R.WorkstationID
                                ORDER BY R.RecipeID""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the recipes for production")
            return False

        self.product_2.clear()
        self.recipeUnits = {}   # recipe ID -> unit of the product it makes
        for recipeID, productName, workstationName, unit in rows:
            recipeID = recipeID.strip()
            # The unit is stored first: adding the item can already call show_recipe_unit
            self.recipeUnits[recipeID] = unit.strip()
            # Shown: "Bread (Bakery Station)"   Hidden: the recipe ID
            self.product_2.addItem(f"{productName} ({workstationName})", recipeID)
        self.show_recipe_unit()
        return True

    def show_recipe_unit(self):
        """The production is always in the unit of the recipe, so the Unit box follows the chosen recipe."""
        recipeID = self.product_2.currentData()
        unit = self.recipeUnits.get(recipeID)
        if unit is None:
            return
        if self.unit_2.findText(unit) < 0:
            self.unit_2.addItem(unit)   # e.g. "unit" or "jar" are not in the .ui drop-down
        self.unit_2.setCurrentText(unit)

    def populate_production(self):
        try:
            # Only production made from a recipe (livestock production has no recipe).
            # Names are shown instead of IDs; the recipe ID goes in the hidden last column.
            rows = fetch_all("""SELECT FP.FarmProductionID, P.ProductName, FP.Quantity, FP.Unit,
                                       FP.ProductionDate, W.WorkstationName, U.Username, FP.RecipeID
                                FROM FarmProduction FP
                                JOIN Products P ON P.ProductID = FP.ProductID
                                JOIN Recipe R ON R.RecipeID = FP.RecipeID
                                JOIN Workstations W ON W.WorkstationID = R.WorkstationID
                                LEFT JOIN Users U ON U.UserID = FP.Manager
                                WHERE FP.RecipeID IS NOT NULL""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the workstation production")
            return

        fill_table(self.productionTable, rows)

        header = self.productionTable.horizontalHeader()
        for column in range(7):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_production_data(self):
        selected_row = get_selected_row(self.productionTable)
        if selected_row is None:
            return
        # Columns: 0 Production ID, 1 Product Name, 2 Quantity, 3 Unit, 4 Date, 5 Workstation,
        #          6 Manager, 7 Recipe ID (hidden)
        self.orderID_2.setText(get_cell_text(self.productionTable, selected_row, 0).strip())
        recipeID = get_cell_text(self.productionTable, selected_row, 7).strip()
        index = self.product_2.findData(recipeID)
        if index >= 0:
            self.product_2.setCurrentIndex(index)
        self.quantity_3.setText(get_cell_text(self.productionTable, selected_row, 2))
        date = QDate.fromString(get_cell_text(self.productionTable, selected_row, 4)[:10], DATE_FORMAT)
        if date.isValid():
            self.orderDate_2.setDate(date)

    def _read_production_form(self):
        """Returns (id, date, recipe, quantity), or None if the form is not valid."""
        orderID = self.orderID_2.text().strip()
        orderDate = self.orderDate_2.date().toString(DATE_FORMAT)
        recipeID = self.product_2.currentData() or ""   # the recipe of the chosen product
        quantityText = self.quantity_3.text().strip()

        if not check_required_fields(self, {"Production ID": orderID, "Product": recipeID,
                                            "Quantity": quantityText}):
            return None
        # Quantity is stored as a whole number in the database
        quantity = parse_whole_number(self, "Quantity", quantityText)
        if quantity is None:
            return None
        if quantity == 0:
            QtWidgets.QMessageBox.warning(self, "Invalid Input", "Quantity must be greater than 0.")
            return None
        return orderID, orderDate, recipeID, quantity

    def recipe_stock_changes(self, cursor, recipeID, quantity):
        """
        Works out how making `quantity` of a recipe's product changes the inventory.
        Runs inside the caller's transaction (`cursor`), so the recipe is read in the same
        transaction that changes the inventory.

        Returns (changes, problem):
          changes = list of (productID, amount, unit). Ingredients have a negative
                    amount (used up), the finished product a positive one (made).
          problem = a message if the recipe cannot make this quantity, otherwise None.
        """
        recipe = cursor.execute("""SELECT R.OutputProductID, R.OutputProductQuantity, R.Unit, P.ProductName
                                   FROM Recipe R JOIN Products P ON P.ProductID = R.OutputProductID
                                   WHERE R.RecipeID = ?""", (recipeID,)).fetchone()
        if recipe is None:
            return None, f"Recipe {recipeID} does not exist."
        outputID, batchSize, unit, productName = recipe[0].strip(), recipe[1], recipe[2].strip(), recipe[3]

        # One batch of the recipe makes `batchSize` of the product, so only whole batches can be made
        if quantity % batchSize != 0:
            return None, (f"The {productName} recipe makes {batchSize} {unit} per batch, "
                          f"so the quantity must be a multiple of {batchSize}.")
        batches = quantity // batchSize

        ingredients = cursor.execute("""SELECT IngredientProductID, Quantity, Unit
                                        FROM RecipeIngredient WHERE RecipeID = ?""", (recipeID,)).fetchall()
        if not ingredients:
            return None, f"The {productName} recipe has no ingredients yet, so nothing can be produced with it."

        changes = []
        for ingredientID, amount, ingredientUnit in ingredients:
            changes.append((ingredientID.strip(), -amount * batches, ingredientUnit.strip()))   # used up
        changes.append((outputID, quantity, unit))                                           # made
        return changes, None

    def addproduction(self):
        if not check_role(self, "Manager", "add workstation production"):
            return
        values = self._read_production_form()
        if values is None:
            return
        orderID, orderDate, recipeID, quantity = values

        try:
            # Recipe, inventory and production record are handled in one transaction:
            # everything is saved together, or nothing is saved
            with transaction() as cursor:
                changes, problem = self.recipe_stock_changes(cursor, recipeID, quantity)
                problems = []
                if problem is None:
                    productID, unit = changes[-1][0], changes[-1][2]   # the finished product
                    problems = apply_stock_changes(cursor, changes)
                    if not problems:
                        # A new ID is made here, inside the transaction (the ID box only shows a preview)
                        orderID = next_id(cursor, *PRODUCTION_ID)
                        # Saved under the logged-in Manager
                        cursor.execute("""INSERT INTO FarmProduction
                                              (FarmProductionID, ProductID, ProductionDate, Quantity, Unit, RecipeID, Manager)
                                          VALUES (?, ?, ?, ?, ?, ?, ?)""",
                                       (orderID, productID, orderDate, quantity, unit, recipeID,
                                        current_user["UserID"]))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the workstation production")
            return  # keep the form filled in so the user can fix it

        if problem is not None:
            QtWidgets.QMessageBox.warning(self, "Cannot Produce", problem)
            return
        if problems:
            QtWidgets.QMessageBox.warning(
                self, "Not Enough Ingredients",
                "The production was not saved:\n\n" + "\n".join(problems))
            return

        # Only reached when everything was saved
        self.populate_production()
        QtWidgets.QMessageBox.information(
            self, "Production Added", f"Production ID: {orderID} has been inserted successfully.")
        self.clear_production_form()

    def updateproduction(self):
        if not check_role(self, "Manager", "update workstation production"):
            return
        # Update the production record the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.productionTable, "production record")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.productionTable, selected_row, 0).strip()

        values = self._read_production_form()
        if values is None:
            return
        orderID, orderDate, recipeID, quantity = values

        # The ID identifies the record, so it cannot be changed here
        if orderID != selectedID:
            QtWidgets.QMessageBox.warning(
                self, "Production ID Cannot Be Changed",
                f"The selected record has ID {selectedID}. The Production ID cannot be changed.\n\n"
                "To use a different ID, add a new production record instead.")
            return

        try:
            # Undo + redo of the inventory and the update are saved together, or nothing is saved
            with transaction() as cursor:
                # The record as it is now (None means it no longer exists).
                # UPDLOCK keeps it locked until the transaction ends.
                old = cursor.execute("""SELECT RecipeID, Quantity FROM FarmProduction WITH (UPDLOCK)
                                        WHERE FarmProductionID = ? AND RecipeID IS NOT NULL""",
                                     (selectedID,)).fetchone()
                problem = None
                problems = []
                if old is not None:
                    # Undo the old production (ingredients back, product out) and do the new one
                    oldChanges, problem = self.recipe_stock_changes(cursor, old[0].strip(), old[1])
                    if problem is None:
                        newChanges, problem = self.recipe_stock_changes(cursor, recipeID, quantity)
                    if problem is None:
                        undo = [(productID, -amount, unit) for productID, amount, unit in oldChanges]
                        productID, unit = newChanges[-1][0], newChanges[-1][2]   # the finished product
                        problems = apply_stock_changes(cursor, undo + newChanges)
                        if not problems:
                            # The Manager is not changed: the record stays with the Manager who added it
                            cursor.execute("""UPDATE FarmProduction
                                              SET ProductID = ?, ProductionDate = ?, Quantity = ?, Unit = ?, RecipeID = ?
                                              WHERE FarmProductionID = ?""",
                                           (productID, orderDate, quantity, unit, recipeID, selectedID))
        except pyodbc.Error as error:
            show_database_error(self, error, f"update production {orderID}")
            return

        if old is None:
            QtWidgets.QMessageBox.warning(
                self, "Production Not Found",
                f"Production ID: {orderID} was not found in the database. It may have been deleted.")
            return
        if problem is not None:
            QtWidgets.QMessageBox.warning(self, "Cannot Produce", problem)
            return
        if problems:
            QtWidgets.QMessageBox.warning(
                self, "Not Enough Stock",
                "The production was not updated:\n\n" + "\n".join(problems))
            return

        # Only reached when everything was saved
        self.populate_production()
        QtWidgets.QMessageBox.information(
            self, "Production Updated", f"Production ID: {orderID} has been updated successfully.")
        self.clear_production_form()

    def deleteproduction(self):
        if not check_role(self, "Manager", "delete workstation production"):
            return
        # Delete the production record the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.productionTable, "production record")
        if selected_row is None:
            return
        orderID = get_cell_text(self.productionTable, selected_row, 0).strip()

        try:
            # The undo of the inventory and the delete are saved together, or nothing is saved
            with transaction() as cursor:
                # The record as it is now (None means it no longer exists).
                # UPDLOCK keeps it locked until the transaction ends.
                old = cursor.execute("""SELECT RecipeID, Quantity FROM FarmProduction WITH (UPDLOCK)
                                        WHERE FarmProductionID = ? AND RecipeID IS NOT NULL""",
                                     (orderID,)).fetchone()
                problem = None
                problems = []
                if old is not None:
                    # Undo the production: the ingredients go back, the finished product is taken out
                    oldChanges, problem = self.recipe_stock_changes(cursor, old[0].strip(), old[1])
                    if problem is None:
                        undo = [(productID, -amount, unit) for productID, amount, unit in oldChanges]
                        problems = apply_stock_changes(cursor, undo)
                        if not problems:
                            cursor.execute("DELETE FROM FarmProduction WHERE FarmProductionID = ?", (orderID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete production {orderID}")
            return

        if old is None:
            QtWidgets.QMessageBox.warning(
                self, "Production Not Found",
                f"Production ID: {orderID} was not found in the database. It may have been deleted.")
            self.populate_production()   # reload so the old row disappears from the table
            return
        if problem is not None:
            QtWidgets.QMessageBox.warning(self, "Cannot Undo Production", problem)
            return
        if problems:
            # e.g. the finished product has already been used, so it cannot be taken back out
            QtWidgets.QMessageBox.warning(
                self, "Cannot Delete Production",
                "The production was not deleted, because the inventory cannot be undone:\n\n" + "\n".join(problems))
            return

        # Only reached when everything was saved
        self.productionTable.removeRow(selected_row)
        QtWidgets.QMessageBox.information(
            self, "Production Deleted", f"Production ID: {orderID} has been deleted successfully.")
        self.clear_production_form()

    def clear_production_form(self):
        self.productionTable.clearSelection()
        self.orderID_2.setText(preview_id(*PRODUCTION_ID))
        self.orderDate_2.setDate(QDate.currentDate())
        self.product_2.setCurrentIndex(0)
        self.quantity_3.clear()
