from PyQt6 import QtWidgets, uic
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView
import pyodbc

server =  r'localhost\SQLEXPRESS'
database = 'FarmFlow'  # Name of your Northwind database
use_windows_authentication = True  # Set to True to use Windows Authentication
username = 'sa'  # Specify a username if not using Windows Authentication
password = 'Fall2022.dbms'  # Specify a password if not using Windows Authentication


# Create the connection string based on the authentication method chosen
if use_windows_authentication:
    connection_string = f'DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes;'
else:
    connection_string = f'DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};UID={username};PWD={password}'
connection = pyodbc.connect(connection_string)

cursor = connection.cursor()

class LivestockWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("LivestockManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.populate_livestock()
        self.populate_livestock_product()
        self.livestockTable.itemSelectionChanged.connect(self.get_selected_livestock_data)
        self.productTable.itemSelectionChanged.connect(self.get_selected_product_data)
        self.addAnimalButton.clicked.connect(self.addlivestock)
        self.addAnimalButton_2.clicked.connect(self.addproduct)
        self.deleteButton.clicked.connect(self.deletelivestock)
        
    def go_back(self):
        from menu import MenuWindow
        self.next_window = MenuWindow()
        self.next_window.show()
        self.close()

    def populate_livestock(self):
        cursor.execute("select * from livestock")
        
        # Fetch all rows and populate the table
        for row_index, row_data in enumerate(cursor.fetchall()):
            self.livestockTable.insertRow(row_index)
            for col_index, cell_data in enumerate(row_data):
                item = QTableWidgetItem(str(cell_data))
                self.livestockTable.setItem(row_index, col_index, item)

        header = self.livestockTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

    def populate_livestock_product(self):
        cursor.execute("SELECT LivestockID FROM livestock")

        for row in cursor.fetchall():
            self.livestock.addItem(str(row[0]))
        
        cursor.execute("select * from LivestockProducts")
        
        # Fetch all rows and populate the table
        for row_index, row_data in enumerate(cursor.fetchall()):
            self.productTable.insertRow(row_index)
            for col_index, cell_data in enumerate(row_data):
                item = QTableWidgetItem(str(cell_data))
                self.productTable.setItem(row_index, col_index, item)

        header = self.productTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)

    def get_selected_livestock_data(self):
               
        selected_row = self.livestockTable.currentRow()
        LivestockID = self.livestockTable.item(selected_row, 0).text()
        LivestockName = self.livestockTable.item(selected_row, 1).text()
        Quantity = self.livestockTable.item(selected_row, 2).text()
        self.livestockID.setText(LivestockID)
        self.name.setText(LivestockName)
        self.quantity.setText(Quantity)
                

    def get_selected_product_data(self):    

        selected_row = self.productTable.currentRow()
        LivestockID = self.productTable.item(selected_row, 0).text()
        ProductID = self.productTable.item(selected_row, 1).text()
        self.livestock.setCurrentText(LivestockID)
        self.productid.setText(ProductID)
        
        query="select ProductName from products where productID=?"
        cursor.execute(query, ProductID)
        ProductName=cursor.fetchone()
        self.productname.setText(ProductName[0])


    def addlivestock(self):
        LivestockID = self.livestockID.text()
        LivestockName = self.name.text()
        Quantity = self.quantity.text()

        sql_query = """INSERT INTO livestock
                    VALUES (?, ?, ?)
                    """

        cursor.execute(sql_query, (LivestockID, LivestockName, Quantity))
        connection.commit()

        row_position = self.livestockTable.rowCount()
        self.livestockTable.insertRow(row_position)

        self.livestockTable.setItem(row_position, 0, QTableWidgetItem(LivestockID))
        self.livestockTable.setItem(row_position, 1, QTableWidgetItem(LivestockName))
        self.livestockTable.setItem(row_position, 2, QTableWidgetItem(Quantity))

        QtWidgets.QMessageBox.information(
            self, "Livestock Added",
            f"Livestock ID: {LivestockID} has been inserted successfully.")

        self.livestockID.clear()
        self.name.clear()
        self.quantity.clear()

    def addproduct(self):
        LivestockID = self.livestock.currentText()
        ProductID = self.productid.text()
        ProductName = self.productname.text()

        sql_query = """INSERT INTO Products
                    VALUES (?, ?, ?)
                    """

        cursor.execute(sql_query, (ProductID, ProductName, "Livestock"))

        sql_query = """Insert into LivestockProducts
                    Values (?, ?)
                    """

        cursor.execute(sql_query, (LivestockID, ProductID))

        connection.commit()

        row_position = self.productTable.rowCount()
        self.productTable.insertRow(row_position)

        self.productTable.setItem(row_position, 0, QTableWidgetItem(LivestockID))
        self.productTable.setItem(row_position, 1, QTableWidgetItem(ProductID))

        QtWidgets.QMessageBox.information(
            self, "Product Added",
            f"Product ID: {ProductID} has been inserted successfully.")

        self.productid.clear()
        self.productname.clear()
        self.livestock.setCurrentIndex(0)


    def deletelivestock(self):
        livestockID = self.livestockID.text()
        sql_query = """DELETE FROM Livestock
                        WHERE livestockID = ?
                    """

        cursor.execute(sql_query, (livestockID,))
        connection.commit()

        sql_query = """DELETE FROM products
                        WHERE ProductID in (select ProductID from livestockProducts where LivestockID=?)
                    """

        cursor.execute(sql_query, (livestockID,))
        connection.commit()

        sql_query = """DELETE FROM livestockproducts
                        WHERE livestockID = ?
                    """

        cursor.execute(sql_query, (livestockID,))
        connection.commit()

        selected_row = self.livestockTable.currentRow()
        self.livestockTable.removeRow(selected_row)

        QtWidgets.QMessageBox.information(
            self, "Livestock Deleted",
            f"Livestock ID: {livestockID} has been deleted successfully.")

        self.livestockID.clear()
        self.name.clear()
        self.quantity.clear()


    def deletelivestockproduct(self):
        cropID = self.cropID.text()
        sql_query = """DELETE FROM crops
                        WHERE cropID = ?
                    """

        cursor.execute(sql_query, (cropID,))
        connection.commit()

        sql_query = """DELETE FROM products
                        WHERE ProductID = ?
                    """

        cursor.execute(sql_query, (cropID,))
        connection.commit()

        selected_row = self.cropTable.currentRow()
        self.cropTable.removeRow(selected_row)

        QtWidgets.QMessageBox.information(
            self, "crop Deleted",
            f"crop ID: {cropID} has been deleted successfully.")

        self.cropID.clear()
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)   