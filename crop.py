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

class CropWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("CropManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
        self.populate_crops()
        self.cropTable.itemSelectionChanged.connect(self.get_selected_crop_data)
        self.addButton.clicked.connect(self.addcrop)
        self.updateButton.clicked.connect(self.updatecrop)
        self.deleteButton.clicked.connect(self.deletecrop)
        
    def go_back(self):
            from menu import MenuWindow
            self.next_window = MenuWindow()
            self.next_window.show()
            self.close()

    def populate_crops(self):
            cursor.execute("select * from crops")
             
            # Fetch all rows and populate the table
            for row_index, row_data in enumerate(cursor.fetchall()):
                self.cropTable.insertRow(row_index)
                for col_index, cell_data in enumerate(row_data):
                    item = QTableWidgetItem(str(cell_data))
                    self.cropTable.setItem(row_index, col_index, item)
    
            header = self.cropTable.horizontalHeader()
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

    def get_selected_crop_data(self):
           
            selected_row = self.cropTable.currentRow()
            cropID = self.cropTable.item(selected_row, 0).text()
            cropType = self.cropTable.item(selected_row, 1).text()
            GrowthDuration = self.cropTable.item(selected_row, 2).text()
            self.cropID.setText(cropID)
            self.category.setCurrentText(cropType)
            self.growthDuration.setText(GrowthDuration)
            
            query="select ProductName from products where productID=?"
            cursor.execute(query, cropID)
            cropName=cursor.fetchone()
            self.cropName.setText(cropName[0])

    def addcrop(self):
        cropID = self.cropID.text()
        cropName = self.cropName.text()
        category= self.category.currentText()
        GrowthDuration= self.growthDuration.text()
        sql_query = """INSERT INTO Products
                    VALUES (?, ?, ?)
                """

        cursor.execute(sql_query, (cropID, cropName, "Crop"))
        
        connection.commit()

        sql_query = """INSERT INTO crops
                    VALUES (?, ?, ?)
                """

        cursor.execute(sql_query, (cropID, category, GrowthDuration))
        
        connection.commit()
        
        row_position = self.cropTable.rowCount()
        self.cropTable.insertRow(row_position)

        self.cropTable.setItem(row_position, 0, QTableWidgetItem(cropID))
        self.cropTable.setItem(row_position, 1, QTableWidgetItem(category))
        self.cropTable.setItem(row_position, 2, QTableWidgetItem(GrowthDuration))

        QtWidgets.QMessageBox.information(
            self, "crop Added", f"crop ID: {cropID} has been inserted successfully.")
        self.cropID.clear()
        self.cropName.clear()
        self.growthDuration.clear()
        self.category.setCurrentIndex(0)
        

    def updatecrop(self):
        return

    def deletecrop(self):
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
    