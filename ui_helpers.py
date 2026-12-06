"""
Shared helpers used by all FarmFlow screens:
  - a search bar that filters the rows of a table
  - filling a table with rows from the database
  - working out which table row is selected
  - simple input validation messages
"""
from PyQt6 import QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QTableWidgetItem

# Same colours as the existing input boxes on the management screens
SEARCH_BOX_STYLE = "background-color: #b3ce9a; border: 1px solid #5D5A4A; color: #5D5A4A; padding: 2px 6px;"
SEARCH_LABEL_STYLE = "color: #5D5A4A;"
SEARCH_BAR_HEIGHT = 30   # height of the search bar in pixels
SEARCH_BAR_GAP = 6       # space between the search bar and the table


# ---------------------------------------------------------------------------
# Search bar
# ---------------------------------------------------------------------------

def add_search_bar(table, placeholder="Search..."):
    """
    Adds a search box above `table` and returns it.

    Typing in the box hides the rows that do not contain the text (in any
    column, upper/lower case does not matter). Clearing the box shows all
    rows again.

    Rows are only HIDDEN, never removed, so a row number always belongs to
    the same record. That means currentRow()/item(row, col) keep giving the
    correct record even while a search is active.
    """
    parent = table.parentWidget()

    # A small strip that holds the search box and a status label
    # e.g.  [ Search...              ]   Showing 2 of 9 records
    search_bar = QtWidgets.QWidget(parent)
    bar_layout = QtWidgets.QHBoxLayout(search_bar)
    bar_layout.setContentsMargins(0, 0, 0, 0)
    bar_layout.setSpacing(12)

    search_box = QtWidgets.QLineEdit(search_bar)
    search_box.setPlaceholderText(placeholder)
    search_box.setClearButtonEnabled(True)  # small "x" button to clear the search
    search_box.setStyleSheet(SEARCH_BOX_STYLE)
    search_box.setFont(QFont("Poor Richard", 10))

    status_label = QtWidgets.QLabel(search_bar)
    status_label.setStyleSheet(SEARCH_LABEL_STYLE)
    status_label.setFont(QFont("Poor Richard", 10))
    status_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    bar_layout.addWidget(search_box, 3)    # search box takes 3/5 of the width
    bar_layout.addWidget(status_label, 2)  # status label takes 2/5 of the width

    # Put the search bar directly above the table
    parent_layout = parent.layout()
    if isinstance(parent_layout, QtWidgets.QBoxLayout) and parent_layout.indexOf(table) >= 0:
        # The table is inside a layout (e.g. Farm Production screen):
        # insert the search bar into the layout just before the table.
        search_bar.setFixedHeight(SEARCH_BAR_HEIGHT)
        parent_layout.insertWidget(parent_layout.indexOf(table), search_bar)
    else:
        # The table has a fixed position (most screens): use the top strip
        # of the table's area for the search bar and move the table down.
        geometry = table.geometry()
        shift = SEARCH_BAR_HEIGHT + SEARCH_BAR_GAP
        search_bar.setGeometry(geometry.x(), geometry.y(), geometry.width(), SEARCH_BAR_HEIGHT)
        table.setGeometry(geometry.x(), geometry.y() + shift, geometry.width(), geometry.height() - shift)

    def refresh_search():
        filter_table(table, search_box.text(), status_label)

    # Filter as the user types
    search_box.textChanged.connect(refresh_search)

    # Filter again whenever the table changes (rows loaded, added, edited or
    # deleted), so the search keeps working without extra code in each screen.
    table.model().rowsInserted.connect(refresh_search)
    table.model().rowsRemoved.connect(refresh_search)
    table.model().dataChanged.connect(refresh_search)

    refresh_search()
    return search_box


def filter_table(table, search_text, status_label=None):
    """Shows only the rows that contain `search_text` and updates the status label."""
    search_text = search_text.strip().lower()
    visible_rows = 0

    for row in range(table.rowCount()):
        if search_text == "":
            row_matches = True  # an empty search shows every row
        else:
            row_matches = row_contains_text(table, row, search_text)

        table.setRowHidden(row, not row_matches)
        if row_matches:
            visible_rows += 1

    # If the selected row was just hidden, unselect it so Update/Delete
    # can never act on a record the user cannot see.
    current_row = table.currentRow()
    if current_row >= 0 and table.isRowHidden(current_row):
        table.clearSelection()
        table.setCurrentCell(-1, -1)

    # Tell the user what they are looking at
    if status_label is not None:
        total_rows = table.rowCount()
        if total_rows == 0:
            status_label.setText("No records to display.")
        elif search_text == "":
            status_label.setText(f"{total_rows} record(s)")
        elif visible_rows == 0:
            status_label.setText("No matching records found.")
        else:
            status_label.setText(f"Showing {visible_rows} of {total_rows} records")


def row_contains_text(table, row, search_text):
    """Returns True if any visible cell of the row contains `search_text` (lower case)."""
    for column in range(table.columnCount()):
        if table.isColumnHidden(column):
            continue  # only search the columns the user can see
        item = table.item(row, column)
        if item is not None and search_text in item.text().lower():
            return True
    return False


# ---------------------------------------------------------------------------
# Table helpers
# ---------------------------------------------------------------------------

def fill_table(table, rows):
    """Clears the table and fills it with the rows returned by the database."""
    table.setRowCount(0)  # remove old rows first so a refresh does not duplicate them

    for row_index, row_data in enumerate(rows):
        table.insertRow(row_index)
        for col_index, cell_data in enumerate(row_data):
            item = QTableWidgetItem(str(cell_data))
            table.setItem(row_index, col_index, item)


def add_table_row(table, values):
    """Adds one new record to the bottom of the table."""
    row_position = table.rowCount()
    table.insertRow(row_position)
    for col_index, value in enumerate(values):
        table.setItem(row_position, col_index, QTableWidgetItem(str(value)))


def get_selected_row(table):
    """Returns the selected (and visible) row number, or None if no row is selected."""
    row = table.currentRow()
    if row < 0 or table.isRowHidden(row):
        return None

    # The current row must also be highlighted (selected) by the user
    selected_rows = [item.row() for item in table.selectedItems()]
    if row not in selected_rows:
        return None
    return row


def get_cell_text(table, row, column):
    """Returns the text of a cell, or an empty string if the cell is empty."""
    item = table.item(row, column)
    if item is None:
        return ""
    return item.text()


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------

def check_required_fields(parent, fields):
    """
    `fields` is a dictionary of {field name: text the user typed}.
    Shows a warning listing every empty field and returns False if any are empty.
    """
    missing = []
    for field_name, value in fields.items():
        if value.strip() == "":
            missing.append(field_name)

    if missing:
        QtWidgets.QMessageBox.warning(
            parent, "Missing Information",
            "Please fill in the following required field(s):\n\n- " + "\n- ".join(missing))
        return False
    return True


def parse_whole_number(parent, field_name, text):
    """
    Converts `text` to a whole number (0 or more).
    Shows a warning and returns None if the text is not a valid number.
    """
    try:
        value = int(text.strip())
    except ValueError:
        value = -1  # not a number -> treat it like an invalid value

    if value < 0:
        QtWidgets.QMessageBox.warning(
            parent, "Invalid Input", f"{field_name} must be a whole number (0 or more).")
        return None
    return value


def check_row_selected(parent, table, record_name):
    """
    Returns the selected row number. If no row is selected, shows a
    warning such as "Please select a crop from the table first." and returns None.
    """
    row = get_selected_row(table)
    if row is None:
        QtWidgets.QMessageBox.warning(
            parent, "No Selection", f"Please select a {record_name} from the table first.")
    return row
