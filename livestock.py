from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtWidgets import QScrollArea
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc

# Shared database connection and error messages (see db.py)
from db import transaction, fetch_all, fetch_one, show_database_error
# Automatic IDs (see db.py)
from db import next_id, preview_id, LIVESTOCK_ID, PRODUCT_ID, PRODUCTION_ID
# Inventory changes made by production (see db.py)
from db import apply_stock_changes
# Shared search bar, table and validation helpers (see ui_helpers.py)
from ui_helpers import (add_search_bar, fill_table, add_table_row, get_selected_row, get_cell_text,
                        check_required_fields, check_row_selected, parse_whole_number)
from PyQt6.QtCore import QDate
# The logged-in user's role checks (see session.py)
from session import current_user, check_role

DATE_FORMAT = "yyyy-MM-dd"


class LivestockWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("LivestockManagement.ui", self)
        content = self.centralwidget

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content.setMinimumSize(1600, 1200)

        scroll.setWidget(content)
        self.setCentralWidget(scroll)

        self.BACKBUTTON.clicked.connect(self.go_back)
        # Search bars above both tables (filter while typing)
        self.livestockSearch = add_search_bar(self.livestockTable, "Search livestock...")
        self.productSearch = add_search_bar(self.productTable, "Search livestock products...")
        # The livestock products table shows the livestock and product names.
        # Two hidden columns keep their IDs (used by update and delete).
        self.productTable.setColumnCount(4)
        self.productTable.setHorizontalHeaderItem(0, QTableWidgetItem("Livestock"))
        self.productTable.setHorizontalHeaderItem(1, QTableWidgetItem("Product Name"))
        self.productTable.setColumnHidden(2, True)
        self.productTable.setColumnHidden(3, True)
        # The drop-downs show names now, not IDs
        self.animalIDLabel_2.setText("Livestock:")
        self.productTypeLabel_2.setText("Product:")
        # The production table keeps the product ID in a hidden 6th column
        self.productionTable.setColumnCount(6)
        self.productionTable.setColumnHidden(5, True)
        # Only load the second table if the first one loaded, so the user
        # does not get the same "cannot connect" message twice
        if self.populate_livestock():
            self.populate_livestock_product()
            self.populate_livestock_production()
        self.livestockTable.itemSelectionChanged.connect(self.get_selected_livestock_data)
        self.productTable.itemSelectionChanged.connect(self.get_selected_product_data)
        self.addAnimalButton.clicked.connect(self.addlivestock)
        self.updateButton.clicked.connect(self.updatelivestock)
        self.addAnimalButton_2.clicked.connect(self.addproduct)
        self.deleteButton.clicked.connect(self.deletelivestock)
        self.clearButton.clicked.connect(self.clear_livestock_form)
        self.updateButton_2.clicked.connect(self.updatelivestockproduct)
        self.deleteButton2.clicked.connect(self.deletelivestockproduct)
        self.clearButton_2.clicked.connect(self.clear_product_form)

        # Livestock product production (rows of FarmProduction for livestock products)
        self.productionSearch = add_search_bar(self.productionTable, "Search livestock production...")
        # Milk is recorded in ml and eggs in units, so add the units the drop-down in the .ui file does not have
        for unit in ["g", "kg", "ml", "litre", "piece", "unit"]:
            if self.unit_2.findText(unit) < 0:
                self.unit_2.addItem(unit)
        self.orderDate_2.setDate(QDate.currentDate())
        self.productionTable.itemSelectionChanged.connect(self.get_selected_production_data)
        self.addOrderButton_2.clicked.connect(self.addlivestockproduction)
        self.updateButton_4.clicked.connect(self.updatelivestockproduction)
        self.deleteButton_3.clicked.connect(self.deletelivestockproduction)
        self.clearButton_4.clicked.connect(self.clear_production_form)

        # Role-based access: only Admins change livestock and livestock products,
        # only Managers change livestock production. Everyone can view and search.
        # The buttons stay clickable for everyone: each add/update/delete function
        # starts with check_role(), which shows "Access Denied" to the wrong role.

        # IDs are made automatically when a record is added, so they cannot be typed.
        # Each ID box shows the ID the next new record will get.
        for idBox in (self.livestockID, self.productid, self.orderID_2):
            idBox.setReadOnly(True)
        self.livestockID.setText(preview_id(*LIVESTOCK_ID))
        self.productid.setText(preview_id(*PRODUCT_ID))
        self.orderID_2.setText(preview_id(*PRODUCTION_ID))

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
            livestock_rows = fetch_all("SELECT LivestockID, LivestockName FROM livestock")
            # Columns: livestock name, product name, then the two IDs for the hidden columns
            product_rows = fetch_all("""SELECT L.LivestockName, P.ProductName, LP.LivestockID, LP.LivestockProductID
                                        FROM LivestockProducts LP
                                        JOIN Livestock L ON L.LivestockID = LP.LivestockID
                                        JOIN Products P ON P.ProductID = LP.LivestockProductID""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the livestock products")
            return

        # Livestock for the drop-down: shows the name, keeps the ID hidden
        # (cleared first so a refresh does not duplicate them)
        self.livestock.clear()
        for row in livestock_rows:
            self.livestock.addItem(str(row[1]), str(row[0]).strip())

        # Livestock products for the production drop-down: shows the name, keeps the ID hidden
        # (only these can be produced here)
        self.product_2.clear()
        for row in product_rows:
            productID = str(row[3]).strip()
            if self.product_2.findData(productID) < 0:
                self.product_2.addItem(str(row[1]), productID)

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

        # Columns: 0 Livestock name, 1 Product name, 2 Livestock ID (hidden), 3 Product ID (hidden)
        LivestockID = get_cell_text(self.productTable, selected_row, 2).strip()
        ProductID = get_cell_text(self.productTable, selected_row, 3).strip()
        index = self.livestock.findData(LivestockID)
        if index >= 0:
            self.livestock.setCurrentIndex(index)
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
        if not check_role(self, "Admin", "add livestock"):
            return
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
                # A new ID is made here, inside the transaction (the ID box only shows a preview)
                LivestockID = next_id(cursor, *LIVESTOCK_ID)
                cursor.execute(sql_query, (LivestockID, LivestockName, Quantity))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the livestock")
            return  # keep the form filled in so the user can fix it

        # Only reached when the database insert succeeded
        add_table_row(self.livestockTable, [LivestockID, LivestockName, Quantity])
        self.populate_livestock_product()   # the new livestock can now be picked for a product

        QtWidgets.QMessageBox.information(
            self, "Livestock Added",
            f"Livestock ID: {LivestockID} has been inserted successfully.")

        self.livestockID.setText(preview_id(*LIVESTOCK_ID))
        self.name.clear()
        self.quantity.clear()

    def updatelivestock(self):
        if not check_role(self, "Admin", "update livestock"):
            return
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
        self.populate_livestock_product()   # the products table and drop-down show the livestock's name

        QtWidgets.QMessageBox.information(
            self, "Livestock Updated",
            f"Livestock ID: {LivestockID} has been updated successfully.")

        self.livestockTable.clearSelection()
        self.livestockID.setText(preview_id(*LIVESTOCK_ID))
        self.name.clear()
        self.quantity.clear()

    def addproduct(self):
        if not check_role(self, "Admin", "add livestock products"):
            return
        LivestockID = self.livestock.currentData() or ""   # the drop-down shows the name, keeps the ID
        ProductID = self.productid.text().strip()
        ProductName = self.productname.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Livestock": LivestockID, "Product ID": ProductID,
                                            "Product Name": ProductName}):
            return

        try:
            # Both inserts are saved together, or neither is saved
            with transaction() as cursor:
                # A new ID is made here, inside the transaction (the ID box only shows a preview)
                ProductID = next_id(cursor, *PRODUCT_ID)

                sql_query = """INSERT INTO Products
                            VALUES (?, ?, ?)
                            """
                # Same category as the livestock products in Projectdatabase.sql
                cursor.execute(sql_query, (ProductID, ProductName, "Animal Product"))

                sql_query = """Insert into LivestockProducts
                            Values (?, ?)
                            """
                cursor.execute(sql_query, (LivestockID, ProductID))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the product")
            return  # keep the form filled in so the user can fix it

        # Only reached when the database insert succeeded:
        # reload the table and drop-downs (the new product can now be produced too)
        self.populate_livestock_product()

        QtWidgets.QMessageBox.information(
            self, "Product Added",
            f"Product ID: {ProductID} has been inserted successfully.")

        self.productid.setText(preview_id(*PRODUCT_ID))
        self.productname.clear()
        self.livestock.setCurrentIndex(0)


    def deletelivestock(self):
        if not check_role(self, "Admin", "delete livestock"):
            return
        # Delete the livestock the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.livestockTable, "livestock record")
        if selected_row is None:
            return
        livestockID = get_cell_text(self.livestockTable, selected_row, 0)
        livestockName = get_cell_text(self.livestockTable, selected_row, 1)

        # Ask first, because deleting the livestock also deletes all of its products
        try:
            count = fetch_one("SELECT COUNT(*) FROM LivestockProducts WHERE LivestockID = ?", (livestockID,))[0]
        except pyodbc.Error as error:
            show_database_error(self, error, f"check livestock {livestockID}")
            return
        answer = QtWidgets.QMessageBox.question(
            self, "Delete Livestock",
            f"Delete livestock {livestockID.strip()} ({livestockName.strip()}) and its {count} product(s)?\n\n"
            "This cannot be undone.")
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        try:
            # All deletes are saved together, or none of them are.
            # Linked rows are deleted before the rows they point to,
            # so no foreign key is broken along the way.
            with transaction() as cursor:
                # 1. Remember which products belong to this livestock
                sql_query = """SELECT LivestockProductID FROM livestockProducts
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

        self.livestockID.setText(preview_id(*LIVESTOCK_ID))
        self.name.clear()
        self.quantity.clear()


    def updatelivestockproduct(self):
        if not check_role(self, "Admin", "update livestock products"):
            return
        # Update the product the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.productTable, "livestock product")
        if selected_row is None:
            return
        # The IDs are in the hidden columns (the table shows the names)
        selectedLivestockID = get_cell_text(self.productTable, selected_row, 2)
        selectedProductID = get_cell_text(self.productTable, selected_row, 3)

        # The new values come from the form
        LivestockID = self.livestock.currentData() or ""   # the drop-down shows the name, keeps the ID
        ProductID = self.productid.text().strip()
        ProductName = self.productname.text().strip()

        # Check the form before touching the database
        if not check_required_fields(self, {"Livestock": LivestockID, "Product ID": ProductID,
                                            "Product Name": ProductName}):
            return

        # The product ID identifies the product (production records point to it), so it cannot be changed here
        if ProductID != selectedProductID.strip():
            QtWidgets.QMessageBox.warning(
                self, "Product ID Cannot Be Changed",
                f"The selected product has ID {selectedProductID.strip()}. The Product ID cannot be changed.\n\n"
                "To use a different ID, add a new product instead.")
            return

        try:
            # Both updates are saved together, or neither is saved
            with transaction() as cursor:
                # Which livestock the product comes from
                sql_query = """UPDATE LivestockProducts
                               SET LivestockID = ?
                               WHERE LivestockID = ? AND LivestockProductID = ?
                            """
                cursor.execute(sql_query, (LivestockID, selectedLivestockID, selectedProductID))
                rows_updated = cursor.rowcount  # 0 means the product no longer exists

                # The product name is stored in the Products table
                if rows_updated > 0:
                    sql_query = """UPDATE Products
                                   SET ProductName = ?
                                   WHERE ProductID = ?
                                """
                    cursor.execute(sql_query, (ProductName, selectedProductID))
        except pyodbc.Error as error:
            show_database_error(self, error, f"update product {ProductID}")
            return  # keep the form filled in so the user can fix it

        if rows_updated == 0:
            QtWidgets.QMessageBox.warning(
                self, "Product Not Found",
                f"Product ID: {ProductID} was not found in the database. It may have been deleted.")
            return

        # Only reached when the database update succeeded: reload the table and drop-downs
        self.populate_livestock_product()

        QtWidgets.QMessageBox.information(
            self, "Product Updated",
            f"Product ID: {ProductID} has been updated successfully.")
        self.clear_product_form()

    def deletelivestockproduct(self):
        if not check_role(self, "Admin", "delete livestock products"):
            return
        # Delete the product the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.productTable, "livestock product")
        if selected_row is None:
            return
        # Columns: 0 Livestock name, 1 Product name, 2 Livestock ID (hidden), 3 Product ID (hidden)
        LivestockName = get_cell_text(self.productTable, selected_row, 0)
        ProductName = get_cell_text(self.productTable, selected_row, 1)
        LivestockID = get_cell_text(self.productTable, selected_row, 2)
        ProductID = get_cell_text(self.productTable, selected_row, 3)

        # Ask first, because a deleted product cannot be brought back
        answer = QtWidgets.QMessageBox.question(
            self, "Delete Livestock Product",
            f"Delete {ProductName.strip()} ({LivestockName.strip()})?\n\n"
            "This cannot be undone.")
        if answer != QtWidgets.QMessageBox.StandardButton.Yes:
            return

        try:
            # Both deletes are saved together, or neither is saved.
            # The link row is deleted before the product it points to.
            with transaction() as cursor:
                sql_query = """DELETE FROM LivestockProducts
                                WHERE LivestockID = ? AND LivestockProductID = ?
                            """
                cursor.execute(sql_query, (LivestockID, ProductID))
                rows_deleted = cursor.rowcount  # 0 means the product was already deleted

                # The product itself is only deleted if its link row was found
                if rows_deleted > 0:
                    sql_query = """DELETE FROM products
                                    WHERE ProductID = ?
                                """
                    cursor.execute(sql_query, (ProductID,))
        except pyodbc.Error as error:
            # e.g. the product still has production or inventory records -> "used by other records"
            show_database_error(self, error, f"delete product {ProductID}")
            return

        if rows_deleted == 0:
            QtWidgets.QMessageBox.warning(
                self, "Product Not Found",
                f"Product ID: {ProductID} was not found in the database. It may have been deleted.")
            self.populate_livestock_product()   # reload so the old row disappears from the table
            return

        # Only reached when the database delete succeeded: reload the table and drop-downs
        self.populate_livestock_product()

        QtWidgets.QMessageBox.information(
            self, "Product Deleted",
            f"Product ID: {ProductID} has been deleted successfully.")
        self.clear_product_form()

    def clear_livestock_form(self):
        self.livestockTable.clearSelection()
        self.livestockID.setText(preview_id(*LIVESTOCK_ID))
        self.name.clear()
        self.quantity.clear()

    def clear_product_form(self):
        self.productTable.clearSelection()
        self.productid.setText(preview_id(*PRODUCT_ID))
        self.productname.clear()
        self.livestock.setCurrentIndex(0)

    # ------------------------------------------------------------------
    # Livestock product production (Managers only)
    #
    # Every production changes the inventory in the same transaction:
    #   - adding a production adds the product (e.g. milk) to the inventory
    #   - updating it takes the old amount out and adds the new amount
    #   - deleting it takes the amount back out of the inventory
    # ------------------------------------------------------------------

    def populate_livestock_production(self):
        try:
            # Only production of livestock products (milk, wool, eggs ...) is shown here.
            # Same column order as the table headings; the product ID goes in the hidden last column.
            rows = fetch_all("""SELECT FP.FarmProductionID, P.ProductName, FP.Quantity, FP.Unit,
                                       FP.ProductionDate, FP.ProductID
                                FROM FarmProduction FP JOIN Products P ON P.ProductID = FP.ProductID
                                WHERE FP.ProductID IN (SELECT LivestockProductID FROM LivestockProducts)""")
        except pyodbc.Error as error:
            show_database_error(self, error, "load the livestock production")
            return

        fill_table(self.productionTable, rows)

        header = self.productionTable.horizontalHeader()
        for column in range(5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def get_selected_production_data(self):
        selected_row = get_selected_row(self.productionTable)
        if selected_row is None:
            return
        # Columns: 0 Production ID, 1 Product Name, 2 Quantity, 3 Unit, 4 Date produced, 5 Product ID (hidden)
        self.orderID_2.setText(get_cell_text(self.productionTable, selected_row, 0).strip())
        index = self.product_2.findData(get_cell_text(self.productionTable, selected_row, 5).strip())
        if index >= 0:
            self.product_2.setCurrentIndex(index)
        self.quantity_3.setText(get_cell_text(self.productionTable, selected_row, 2))
        self.unit_2.setCurrentText(get_cell_text(self.productionTable, selected_row, 3))
        date = QDate.fromString(get_cell_text(self.productionTable, selected_row, 4)[:10], DATE_FORMAT)
        if date.isValid():
            self.orderDate_2.setDate(date)

    def _read_production_form(self):
        """Returns (id, date, product, quantity, unit), or None if the form is not valid."""
        orderID = self.orderID_2.text().strip()
        orderDate = self.orderDate_2.date().toString(DATE_FORMAT)
        productID = self.product_2.currentData() or ""   # the drop-down shows the name, keeps the ID
        quantityText = self.quantity_3.text().strip()
        unit = self.unit_2.currentText()

        if not check_required_fields(self, {"Production ID": orderID, "Product": productID,
                                            "Quantity": quantityText, "Unit": unit}):
            return None
        # Quantity is stored as a whole number in the database
        quantity = parse_whole_number(self, "Quantity", quantityText)
        if quantity is None:
            return None
        if quantity == 0:
            QtWidgets.QMessageBox.warning(self, "Invalid Input", "Quantity must be greater than 0.")
            return None
        return orderID, orderDate, productID, quantity, unit

    def addlivestockproduction(self):
        if not check_role(self, "Manager", "add livestock production"):
            return
        values = self._read_production_form()
        if values is None:
            return
        orderID, orderDate, productID, quantity, unit = values

        # Saved under the logged-in Manager
        sql_query = """INSERT INTO FarmProduction
                           (FarmProductionID, ProductID, ProductionDate, Quantity, Unit, Manager)
                       VALUES (?, ?, ?, ?, ?, ?)"""
        try:
            # The production record and the inventory change are saved together, or neither is saved
            with transaction() as cursor:
                # The product is added to the inventory
                problems = apply_stock_changes(cursor, [(productID, quantity, unit)])
                if not problems:
                    # A new ID is made here, inside the transaction (the ID box only shows a preview)
                    orderID = next_id(cursor, *PRODUCTION_ID)
                    cursor.execute(sql_query, (orderID, productID, orderDate, quantity, unit, current_user["UserID"]))
        except pyodbc.Error as error:
            show_database_error(self, error, "add the livestock production")
            return  # keep the form filled in so the user can fix it

        if problems:
            # e.g. the inventory keeps milk in ml, but the production was entered in litres
            QtWidgets.QMessageBox.warning(
                self, "Inventory Not Updated", "The production was not saved:\n\n" + "\n".join(problems))
            return

        # Only reached when the production and the inventory were saved
        self.populate_livestock_production()
        QtWidgets.QMessageBox.information(
            self, "Production Added", f"Production ID: {orderID} has been inserted successfully.")
        self.clear_production_form()

    def updatelivestockproduction(self):
        if not check_role(self, "Manager", "update livestock production"):
            return
        # Update the production record the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.productionTable, "production record")
        if selected_row is None:
            return
        selectedID = get_cell_text(self.productionTable, selected_row, 0).strip()

        values = self._read_production_form()
        if values is None:
            return
        orderID, orderDate, productID, quantity, unit = values

        # The ID identifies the record, so it cannot be changed here
        if orderID != selectedID:
            QtWidgets.QMessageBox.warning(
                self, "Production ID Cannot Be Changed",
                f"The selected record has ID {selectedID}. The Production ID cannot be changed.\n\n"
                "To use a different ID, add a new production record instead.")
            return

        sql_query = """UPDATE FarmProduction
                       SET ProductionDate = ?, ProductID = ?, Quantity = ?, Unit = ?
                       WHERE FarmProductionID = ?"""
        try:
            # The production record and the inventory change are saved together, or neither is saved
            with transaction() as cursor:
                # The record as it is now (None means it no longer exists).
                # UPDLOCK keeps it locked until the transaction ends.
                old = cursor.execute("""SELECT ProductID, Quantity, Unit FROM FarmProduction WITH (UPDLOCK)
                                        WHERE FarmProductionID = ?""", (selectedID,)).fetchone()
                problems = []
                if old is not None:
                    # Take the old amount back out of the inventory and add the new amount
                    problems = apply_stock_changes(cursor, [(old[0].strip(), -old[1], old[2].strip()),
                                                            (productID, quantity, unit)])
                    if not problems:
                        cursor.execute(sql_query, (orderDate, productID, quantity, unit, selectedID))
        except pyodbc.Error as error:
            show_database_error(self, error, f"update production {orderID}")
            return

        if old is None:
            QtWidgets.QMessageBox.warning(
                self, "Production Not Found",
                f"Production ID: {orderID} was not found in the database. It may have been deleted.")
            return
        if problems:
            # e.g. some of the old amount has already been used, so it cannot be taken back out
            QtWidgets.QMessageBox.warning(
                self, "Inventory Not Updated", "The production was not updated:\n\n" + "\n".join(problems))
            return

        # Only reached when the production and the inventory were saved
        self.populate_livestock_production()
        QtWidgets.QMessageBox.information(
            self, "Production Updated", f"Production ID: {orderID} has been updated successfully.")
        self.clear_production_form()

    def deletelivestockproduction(self):
        if not check_role(self, "Manager", "delete livestock production"):
            return
        # Delete the production record the user selected in the table (must be visible)
        selected_row = check_row_selected(self, self.productionTable, "production record")
        if selected_row is None:
            return
        orderID = get_cell_text(self.productionTable, selected_row, 0).strip()

        try:
            # The delete and the inventory change are saved together, or neither is saved
            with transaction() as cursor:
                # The record as it is now (None means it no longer exists).
                # UPDLOCK keeps it locked until the transaction ends.
                old = cursor.execute("""SELECT ProductID, Quantity, Unit FROM FarmProduction WITH (UPDLOCK)
                                        WHERE FarmProductionID = ?""", (orderID,)).fetchone()
                problems = []
                if old is not None:
                    # Take the produced amount back out of the inventory
                    problems = apply_stock_changes(cursor, [(old[0].strip(), -old[1], old[2].strip())])
                    if not problems:
                        cursor.execute("DELETE FROM FarmProduction WHERE FarmProductionID = ?", (orderID,))
        except pyodbc.Error as error:
            show_database_error(self, error, f"delete production {orderID}")
            return

        if old is None:
            QtWidgets.QMessageBox.warning(
                self, "Production Not Found",
                f"Production ID: {orderID} was not found in the database. It may have been deleted.")
            self.populate_livestock_production()   # reload so the old row disappears from the table
            return
        if problems:
            # e.g. the milk has already been used to make cheese, so it cannot be taken back out
            QtWidgets.QMessageBox.warning(
                self, "Cannot Delete Production",
                "The production was not deleted, because the inventory cannot be undone:\n\n" + "\n".join(problems))
            return

        # Only reached when the delete and the inventory change were saved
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
        self.unit_2.setCurrentIndex(0)
