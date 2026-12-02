
import os
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

conn = sqlite3.connect(DB_PATH)

try:
    conn.execute("BEGIN")

    students = conn.execute("""
        SELECT id, name, student_code
        FROM students
    """).fetchall()

    for student_id, name, student_code in students:

        # Check whether this student already has an account
        existing = conn.execute("""
            SELECT id
            FROM users
            WHERE student_id = ?
              AND role = 'student'
        """, (student_id,)).fetchone()

        if existing:
            continue

        # Check whether the student's name is already a username
        conflict = conn.execute("""
            SELECT id, role
            FROM users
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
        """, (name,)).fetchone()

        if conflict and conflict[1] == "teacher":

            new_username = "teacher_" + name.replace(" ", "_")

            conn.execute("""
                UPDATE users
                SET username = ?
                WHERE id = ?
            """, (new_username, conflict[0]))

            print("Renamed teacher account:", name)

        elif conflict:
            print("Username conflict for:", name)
            continue

        # Create student account
        conn.execute("""
            INSERT INTO users
                (username, password_hash, role, student_id)
            VALUES (?, ?, 'student', ?)
        """, (
            name,
            generate_password_hash(student_code),
            student_id
        ))

        print("Student account created:", name)

    conn.commit()
    print("\nStudent account setup completed!")

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()
