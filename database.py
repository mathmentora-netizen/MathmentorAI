import sqlite3

DB_NAME = "users.db"


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            userId TEXT UNIQUE NOT NULL,
            username TEXT NOT NULL,
            password TEXT NOT NULL,
            gmail TEXT UNIQUE NOT NULL,
            gradeLevel TEXT NOT NULL,
            targetExam TEXT NOT NULL,
            createdAt TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()