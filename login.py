import sys
from PyQt6 import QtWidgets, uic
from menu import MenuWindow
import pyodbc
from session import current_user   # the logged-in user, shared with every screen
# The shared database connection and error messages (see db.py).
# The server name is set in ONE place: db.py
from db import fetch_one, show_database_error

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
        select_query = "SELECT UserID, Username, Role FROM Users WHERE Username = ? AND Password = ? AND Role = ?"
        try:
            user = fetch_one(select_query, (username, password, role))
        except pyodbc.Error as error:
            # e.g. SQL Server is not running: show a message instead of crashing
            show_database_error(self, error, "log in")
            return

        if user:
            # Remember who logged in, so every screen knows their ID, name and role
            current_user["UserID"] = user[0].strip()
            current_user["Username"] = user[1]
            current_user["Role"] = user[2]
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
