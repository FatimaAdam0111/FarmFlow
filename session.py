"""
Remembers who is logged in, so every screen can check what the user may change.

login.py fills in current_user after a successful login,
and menu.py clears it again when the user logs out.
"""
from PyQt6 import QtWidgets

# The logged-in user (all None until someone logs in)
current_user = {"UserID": None, "Username": None, "Role": None}


def has_role(role):
    """True if the logged-in user has this role ('Admin', 'Manager' or 'General User')."""
    return current_user["Role"] == role


def check_role(parent, role, action):
    """
    Called at the start of every add/update/delete function.
    Shows e.g. "Only Admins can add crops. You are logged in as Manager."
    and returns False if the user does not have the role.
    """
    if has_role(role):
        return True
    QtWidgets.QMessageBox.warning(
        parent, "Access Denied",
        f"Only {role}s can {action}.\n\nYou are logged in as {current_user['Role']}.")
    return False
