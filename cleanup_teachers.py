
import os
import sqlite3
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")
BACKUP_PATH = os.path.join(BASE_DIR, "database_backup.db")

# Create a backup before deleting accounts.
shutil.copy2(DB_PATH, BACKUP_PATH)

conn = sqlite3.connect(DB_PATH)

try:
    # Keep only these five teacher accounts.
    allowed_teachers = (
        "Nitika",
        "Lalita",
        "Neetu",
        "Ayush",
        "Riya"
    )

    placeholders = ",".join("?" for _ in allowed_teachers)

    cursor = conn.execute(
        f"""
        DELETE FROM users
        WHERE LOWER(TRIM(role)) = 'teacher'
          AND username NOT IN ({placeholders})
        """,
        allowed_teachers
    )

    deleted_count = cursor.rowcount

    conn.commit()

    print("Extra teacher accounts deleted:", deleted_count)

    print("\nRemaining teacher accounts:")

    teachers = conn.execute("""
        SELECT id, username, role
        FROM users
        WHERE LOWER(TRIM(role)) = 'teacher'
        ORDER BY id
    """).fetchall()

    for teacher in teachers:
        print(teacher)

    print("\nTeacher cleanup completed!")

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()
