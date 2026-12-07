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


# ----------------------------------------------------------------------
# Automatic IDs
#
# Every FarmFlow ID is a fixed prefix followed by 3 digits (see Projectdatabase.sql),
# e.g. P001, PROD001, CC001. For each table FarmFlow makes the IDs for:
# (table, ID column, prefix)
# ----------------------------------------------------------------------
PLOT_ID = ("Plots", "PlotID", "P")                      # P001
PRODUCT_ID = ("Products", "ProductID", "PROD")          # PROD001 (crops and livestock products)
CROP_CYCLE_ID = ("CropCycle", "CropcycleID", "CC")      # CC001
LIVESTOCK_ID = ("Livestock", "LivestockID", "L")        # L001
WORKSTATION_ID = ("Workstations", "WorkstationID", "W") # W001
RECIPE_ID = ("Recipe", "RecipeID", "R")                 # R001
PRODUCTION_ID = ("FarmProduction", "FarmProductionID", "FP")  # FP001


def next_id(cursor, table, id_column, prefix):
    """
    Returns the next free ID for a table, e.g. 'P010' when the highest plot ID is P009.

    It uses the highest number already used (not the number of rows), so deleting
    a record never makes a duplicate ID. An empty table starts at 001.

    Call it inside the same transaction as the INSERT. UPDLOCK, HOLDLOCK keep the
    table locked until that transaction ends, so two users adding at the same
    moment wait for each other and never get the same ID.
    """
    # The table and column names come from the constants above, never from the user.
    # Only IDs in the normal format count (the prefix followed by 3 digits).
    sql_query = f"""SELECT ISNULL(MAX(CAST(SUBSTRING({id_column}, {len(prefix) + 1}, 3) AS int)), 0) + 1
                    FROM {table} WITH (UPDLOCK, HOLDLOCK)
                    WHERE {id_column} LIKE '{prefix}[0-9][0-9][0-9]'"""
    cursor.execute(sql_query)
    number = cursor.fetchone()[0]
    return f"{prefix}{number:03d}"   # e.g. 10 -> 'P010'


def preview_id(table, id_column, prefix):
    """
    The ID the next new record will get, to show in the form before it is added.
    The real ID is made again by next_id() when the record is saved.
    Returns "" if the database cannot be reached.
    """
    try:
        with transaction() as cursor:
            return next_id(cursor, table, id_column, prefix)
    except pyodbc.Error:
        return ""


# ----------------------------------------------------------------------
# Inventory
#
# Recording production changes the inventory in the same transaction:
#   - a crop harvest or livestock production adds the product
#   - workstation production takes the ingredients out and adds the finished product
# Updating or deleting a production record undoes its old inventory change.
# ----------------------------------------------------------------------

def apply_stock_changes(cursor, changes):
    """
    Changes the inventory, inside the caller's transaction.

    `changes` is a list of (productID, amount, unit). A positive amount is
    added to the inventory, a negative amount is taken out of it.

    Every product is checked first, and the inventory is only changed if
    all checks pass, so the stock can never go below 0.
    Returns a list of problems (an empty list means the inventory was changed).
    """
    # Add up the changes for each product and unit
    # (an update undoes the old production and adds the new one, so a product can appear twice)
    totals = {}
    for productID, amount, unit in changes:
        totals[(productID, unit)] = totals.get((productID, unit), 0) + amount

    # 1. Check: the same unit as the inventory, and enough stock for what is taken out
    problems = []
    in_stock = {}   # productID -> quantity in the inventory (None = not in the inventory yet)
    for (productID, unit), amount in totals.items():
        if amount == 0:
            continue   # nothing changes for this product
        # The product's name (for the messages) and its stock.
        # UPDLOCK, HOLDLOCK keep the inventory row locked until the transaction ends,
        # so two users can never use the same stock at the same moment.
        row = cursor.execute("""SELECT P.ProductName, I.Quantity, I.Unit
                                FROM Products P
                                LEFT JOIN Inventory I WITH (UPDLOCK, HOLDLOCK) ON I.ProductID = P.ProductID
                                WHERE P.ProductID = ?""", (productID,)).fetchone()
        name = productID if row is None else row[0].strip()
        stock = None if row is None else row[1]
        in_stock[productID] = stock
        if stock is not None and row[2].strip() != unit:
            problems.append(f"{name}: the inventory is in {row[2].strip()}, but this production uses {unit}.")
        elif amount < 0 and (stock or 0) + amount < 0:
            problems.append(f"{name}: {-amount} {unit} must be taken out, "
                            f"but only {stock or 0} {unit} is in the inventory.")
    if problems:
        return problems   # nothing has been changed

    # 2. Change the inventory (only reached when every check passed).
    # LastUpdated is today's date: the day the stock changed.
    for (productID, unit), amount in totals.items():
        if amount == 0:
            continue
        if in_stock[productID] is None:
            # First time this product is in the inventory
            cursor.execute("""INSERT INTO Inventory (ProductID, Quantity, Unit, LastUpdated)
                              VALUES (?, ?, ?, CAST(GETDATE() AS date))""", (productID, amount, unit))
        else:
            cursor.execute("""UPDATE Inventory SET Quantity = Quantity + ?, LastUpdated = CAST(GETDATE() AS date)
                              WHERE ProductID = ?""", (amount, productID))
    return []
