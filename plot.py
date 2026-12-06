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

class PlotWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("PlotManagement.ui", self)

        self.BACKBUTTON.clicked.connect(self.go_back)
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
        cursor.execute("select * from Plots")
         
        # Fetch all rows and populate the table
        for row_index, row_data in enumerate(cursor.fetchall()):
            self.plotTable.insertRow(row_index)
            for col_index, cell_data in enumerate(row_data):
                item = QTableWidgetItem(str(cell_data))
                self.plotTable.setItem(row_index, col_index, item)

        header = self.plotTable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

    def get_selected_plot_data(self):
           
            selected_row = self.plotTable.currentRow()
            PlotID = self.plotTable.item(selected_row, 0).text()
            PlotName = self.plotTable.item(selected_row, 1).text()
            PlotStatus = self.plotTable.item(selected_row, 2).text()
            self.plotID.setText(PlotID)
            self.plotName.setText(PlotName)
            self.status.setCurrentText(PlotStatus)
            print("Plot Status from database:", repr(PlotStatus))
            print("ComboBox options:",
                [self.status.itemText(i) for i in range(self.status.count())])

    def addplot(self):
        PlotID = self.plotID.text()
        PlotName = self.plotName.text()
        PlotStatus= self.status.currentText()

        sql_query = """INSERT INTO Plots
                    VALUES (?, ?, ?)
                """

        cursor.execute(sql_query, (PlotID, PlotName, PlotStatus))
        connection.commit()
        row_position = self.plotTable.rowCount()
        self.plotTable.insertRow(row_position)

        self.plotTable.setItem(row_position, 0, QTableWidgetItem(PlotID))
        self.plotTable.setItem(row_position, 1, QTableWidgetItem(PlotName))
        self.plotTable.setItem(row_position, 2, QTableWidgetItem(PlotStatus))

        QtWidgets.QMessageBox.information(
            self, "Plot Added", f"Plot ID: {PlotID} has been inserted successfully.")
        self.plotID.clear()
        self.plotName.clear()
        self.status.setCurrentIndex(0)
        

    def updateplot(self):
        return

    def deleteplot(self):
        PlotID = self.plotID.text()
        sql_query = """DELETE FROM Plots
                       WHERE PlotID = ?
                    """

        cursor.execute(sql_query, (PlotID,))
        connection.commit()

        selected_row = self.plotTable.currentRow()
        self.plotTable.removeRow(selected_row)

        QtWidgets.QMessageBox.information(
            self, "Plot Deleted",
            f"Plot ID: {PlotID} has been deleted successfully.")

        self.plotID.clear()
        self.plotName.clear()
        self.status.setCurrentIndex(0)        
         