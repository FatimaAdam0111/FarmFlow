import sys
from PyQt6 import QtWidgets, uic
from menu import MenuWindow
import pyodbc

# Shared database connection and error messages (see db.py)
from db import fetch_one, show_database_error
# Shared input validation helper (see ui_helpers.py)
from ui_helpers import check_required_fields

Role = ['Admin', 'Manager', 'General User']


class LoginWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi("LoginScreen.ui", self)

        # Populate combo box
        self.comboBox.addItems(Role)

        #hiding password
        self.passwordlineEdit.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)

        # Connect signals
        self.loginButton.clicked.connect(self.handle_login)

    def handle_login(self):
        username= self.usernamelineEdit.text().strip()
        password= self.passwordlineEdit.text()
        role= self.comboBox.currentText()

        # Check the form before touching the database
        if not check_required_fields(self, {"Username": username, "Password": password}):
            return

        select_query = "SELECT 1 FROM Users WHERE Username = ? AND Password = ? AND Role = ?"
        try:
            user = fetch_one(select_query, (username, password, role))
        except pyodbc.Error as error:
            # e.g. SQL Server is not running -> show a clear message instead of crashing
            show_database_error(self, error, "log in")
            return

        if user:
            QtWidgets.QMessageBox.information(self, "Login successful", f"Welcome, {username}!")
            self.next_window = MenuWindow()
            self.next_window.show()
            self.close()
        else:
            QtWidgets.QMessageBox.warning(self, "Login failed", "Invalid username, password or role.")



if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = LoginWindow()
    window.show()
    sys.exit(app.exec())
