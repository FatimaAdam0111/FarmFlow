"""
Shared database connection and error handling for FarmFlow.

Before, every screen opened its own connection when the file was imported,
so the whole app crashed if SQL Server was not running. Now all screens use
the helpers below, which connect only when needed and turn database errors
into clear messages for the user.
"""
import sys
from contextlib import contextmanager

import pyodbc
from PyQt6 import QtWidgets

server = r'localhost\SQLEXPRESS'
database = 'FarmFlow'  # Name of the FarmFlow database
use_windows_authentication = True  # Set to True to use Windows Authentication
username = 'sa'  # Specify a username if not using Windows Authentication
password = 'Fall2022.dbms'  # Specify a password if not using Windows Authentication

# Create the connection string based on the authentication method chosen
if use_windows_authentication:
    connection_string = f'DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};Trusted_Connection=yes;'
else:
    connection_string = f'DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server};DATABASE={database};UID={username};PWD={password}'

# One connection shared by every screen (created the first time it is needed)
connection = None


def get_connection():
    """Returns the shared connection, connecting to SQL Server the first time."""
    global connection
    if connection is None:
        connection = pyodbc.connect(connection_string)
    return connection


def reset_connection():
    """Throws away a broken connection so the next database call reconnects."""
    global connection
    if connection is not None:
        try:
            connection.close()
        except pyodbc.Error:
            pass  # the connection is already broken, nothing more to do
    connection = None


def is_connection_error(error):
    """True if the error means SQL Server could not be reached."""
    sqlstate = str(error.args[0]) if error.args else ""
    # 08xxx = connection failed/lost, 28000 = login failed,
    # IMxxx = ODBC driver problem, HYTxx = timeout
    return isinstance(error, pyodbc.InterfaceError) or sqlstate.startswith(("08", "28", "IM", "HYT"))


@contextmanager
def transaction():
    """
    Use it like this:

        with transaction() as cursor:
            cursor.execute(sql_query_1, values_1)
            cursor.execute(sql_query_2, values_2)

    If every statement works, the changes are committed (saved).
    If any statement fails, ALL of them are rolled back (undone), so the
    database is never left half-updated, and the error is passed on to the
    screen so it can show a message.
    """
    db_connection = get_connection()
    cursor = db_connection.cursor()
    try:
        yield cursor               # run the statements inside the "with" block
        db_connection.commit()     # everything worked -> save the changes
    except Exception as error:
        try:
            db_connection.rollback()   # something failed -> undo everything
        except pyodbc.Error:
            pass  # rollback fails too if the connection itself was lost
        if isinstance(error, pyodbc.Error) and is_connection_error(error):
            reset_connection()     # reconnect next time
        raise                      # let the screen show an error message


def fetch_all(sql_query, values=()):
    """Runs a SELECT query and returns all rows."""
    with transaction() as cursor:
        cursor.execute(sql_query, values)
        return cursor.fetchall()


def fetch_one(sql_query, values=()):
    """Runs a SELECT query and returns the first row (or None if there is none)."""
    with transaction() as cursor:
        cursor.execute(sql_query, values)
        return cursor.fetchone()


def friendly_error_message(error):
    """
    Turns a pyodbc error into a message that is easy to understand.

    The original error text is NOT shown to the user because it can contain
    server, table and constraint names.
    """
    if is_connection_error(error):
        return ("Could not connect to the FarmFlow database.\n\n"
                "Please make sure SQL Server is running and the FarmFlow "
                "database is available, then try again.")

    sqlstate = str(error.args[0]) if error.args else ""
    details = str(error).upper()

    # 23000 = a database rule (constraint) was broken
    if sqlstate == "23000":
        if "PRIMARY KEY" in details or "UNIQUE" in details or "DUPLICATE KEY" in details:
            return "A record with this ID already exists. Please use a different ID."
        if "REFERENCE CONSTRAINT" in details:
            # e.g. deleting a product that inventory or a recipe still uses
            return ("This record is used by other records (for example inventory, "
                    "production or recipes), so it cannot be changed or deleted.")
        if "FOREIGN KEY" in details:
            # e.g. adding a record that points to an ID that does not exist
            return "One of the values refers to a record that does not exist. Please check the IDs you entered."
        if "CHECK CONSTRAINT" in details:
            return "One of the values is not allowed (for example, a quantity that must be greater than zero)."
        if "NULL" in details:
            return "A required value is missing. Please fill in all required fields."
        return "The change conflicts with existing data, so it was not saved."

    # A value is longer than its column allows. Newer SQL Server versions
    # report this as 42000 (error 2628) instead of 22001.
    if sqlstate == "22001" or "WOULD BE TRUNCATED" in details:
        return "One of the values is too long. Please shorten it and try again."

    # 22xxx = a value has the wrong format
    if sqlstate in ("22005", "22018"):
        return "One of the values has the wrong format (for example, text where a number is expected)."
    if sqlstate == "22003":
        return "A number is too large or too small."
    if sqlstate in ("22007", "22008"):
        return "One of the dates is not valid."

    # 42S02 = table not found, 42S22 = column not found, 21S01 = wrong number of columns
    if sqlstate in ("42S02", "42S22", "21S01"):
        return ("The database structure does not match what FarmFlow expects. "
                "Please make sure the FarmFlow database schema is up to date.")

    return "The database could not complete the request. Please try again."


def show_database_error(parent, error, action):
    """
    Shows a message box for a failed database operation.
    `action` finishes the sentence "Could not ...", e.g. "add the crop".
    """
    # Technical details go to the console only, to help with debugging
    print(f"Database error while trying to {action}: {error}", file=sys.stderr)

    message = f"Could not {action}.\n\n{friendly_error_message(error)}"
    if is_connection_error(error):
        QtWidgets.QMessageBox.critical(parent, "Database Connection Error", message)
    else:
        QtWidgets.QMessageBox.warning(parent, "Database Error", message)
