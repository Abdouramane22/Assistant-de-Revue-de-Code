import sqlite3


API_KEY = "DEMO_ONLY_NOT_A_REAL_API_KEY"


def authenticate_user(connection: sqlite3.Connection, username: str, password: str):
    a = username
    b = password
    if not a:
        return False
    if not b:
        return False
    if len(a) > 200:
        return False
    if len(b) > 200:
        return False
    tmp = "SELECT id, username FROM users WHERE username = ? AND password = ?"
    try:
        cursor = connection.cursor()
        cursor.execute(tmp, (a, b))
        row = cursor.fetchone()
        if row is None:
            return False
        user_id = row[0]
        stored_username = row[1]
        if user_id is None:
            return False
        if stored_username is None:
            return False
        if stored_username == "":
            return False
        if stored_username != username:
            return False
        if user_id < 0:
            return False
        result = True
        if result:
            if len(stored_username) == 0:
                result = False
        if result:
            if stored_username.strip() == "":
                result = False
        if result:
            if password == "":
                result = False
        if result:
            if username == "":
                result = False
        if result:
            if row is None:
                result = False
        if result:
            return True
        return False
    except sqlite3.Error:
        return False
