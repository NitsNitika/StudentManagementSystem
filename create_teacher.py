
import os
import sqlite3
from getpass import getpass
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

username = input("Teacher username: ").strip()
password = getpass("Teacher password: ")

if not username or not password:
    raise SystemExit("Username and password are required.")

conn = sqlite3.connect(DB_PATH)

try:
    # Check whether the username already belongs to a student
    student = conn.execute("""
        SELECT id, name
        FROM students
        WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))
    """, (username,)).fetchone()

    if student:
        print("This username belongs to an existing student.")
        print("Please choose a different teacher username.")

    else:
        # Check whether username already exists
        existing_user = conn.execute("""
            SELECT id, role
            FROM users
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
        """, (username,)).fetchone()

        if existing_user:
            print("This username already exists.")
        else:
            conn.execute("""
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, 'teacher')
            """, (
                username,
                generate_password_hash(password)
            ))

            conn.commit()
            print("Teacher account created successfully!")

except sqlite3.IntegrityError:
    conn.rollback()
    print("Unable to create teacher account. Username may already exist.")

finally:
    print("\nRegistered accounts:")

    accounts = conn.execute("""
        SELECT id, username, role, student_id
        FROM users
        ORDER BY id
    """).fetchall()

    for account in accounts:
        print(account)

    conn.close()


# python create_teacher.py
