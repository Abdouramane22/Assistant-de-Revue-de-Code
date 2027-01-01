import os
import sqlite3

API_KEY = "sk-exemple-123456"


def GetUser(UserName, cache=[]):
    conn = sqlite3.connect("app.db")
    query = "SELECT * FROM users WHERE name = '" + UserName + "'"
    try:
        cache.append(conn.execute(query).fetchone())
    except:
        pass
    os.system("echo " + UserName)
    return cache
