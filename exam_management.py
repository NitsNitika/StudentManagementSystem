
import os
import sqlite3
from datetime import datetime, timedelta

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash
)


# ==========================================
# BLUEPRINT CONFIGURATION
# ==========================================

exam_management_bp = Blueprint(
    "exam_management",
    __name__,
    url_prefix="/exams"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_exam_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ==========================================
# CREATE EXAM TABLES
# ==========================================

def initialize_exam_database():

    conn = get_exam_db()

    try:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS exams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exam_name TEXT NOT NULL,
                exam_type TEXT NOT NULL,
                course_type TEXT NOT NULL,
                course TEXT NOT NULL,
                semester TEXT NOT NULL,
                subject_name TEXT NOT NULL,
                exam_date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                duration_minutes INTEGER NOT NULL,
                total_marks INTEGER NOT NULL,
                passing_marks INTEGER NOT NULL,
                instructions TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                is_manually_completed INTEGER NOT NULL DEFAULT 0
            )
        """)

        # Migration for existing databases
        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(exams)"
            ).fetchall()
        }

        if "is_manually_completed" not in columns:

            conn.execute("""
                ALTER TABLE exams
                ADD COLUMN is_manually_completed
                INTEGER NOT NULL DEFAULT 0
            """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS exam_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exam_id INTEGER NOT NULL,
                student_id INTEGER NOT NULL,
                marks_obtained REAL,
                remarks TEXT,
                UNIQUE(exam_id, student_id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS question_bank (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_name TEXT NOT NULL,
                course_type TEXT NOT NULL,
                question TEXT NOT NULL,
                option_a TEXT,
                option_b TEXT,
                option_c TEXT,
                option_d TEXT,
                correct_answer TEXT,
                marks INTEGER DEFAULT 1
            )
        """)

        conn.commit()

    finally:
        conn.close()


initialize_exam_database()


# ==========================================
# GET EXAM STATUS
# ==========================================

def get_exam_status(exam):

    # Manually completed exams always remain completed
    if int(exam["is_manually_completed"] or 0) == 1:
        return "Completed"

    start = datetime.strptime(
        exam["exam_date"] + " " + exam["start_time"],
        "%Y-%m-%d %H:%M"
    )

    end = start + timedelta(
        minutes=int(exam["duration_minutes"])
    )

    now = datetime.now()

    if now < start:
        return "Upcoming"

    elif start <= now <= end:
        return "Ongoing"

    return "Completed"


# ==========================================
# EXAM DASHBOARD
# ==========================================

@exam_management_bp.route("/")
def exams():

    conn = get_exam_db()

    try:

        exams_data = conn.execute("""
            SELECT *
            FROM exams
            ORDER BY exam_date DESC, start_time DESC
        """).fetchall()

    finally:
        conn.close()

    exam_list = []

    for exam in exams_data:

        item = dict(exam)

        item["status"] = get_exam_status(item)

        exam_list.append(item)

    total_exams = len(exam_list)

    upcoming_exams = sum(
        e["status"] == "Upcoming"
        for e in exam_list
    )

    ongoing_exams = sum(
        e["status"] == "Ongoing"
        for e in exam_list
    )

    completed_exams = sum(
        e["status"] == "Completed"
        for e in exam_list
    )

    return render_template(
        "exam/exams.html",
        exams=exam_list,
        total_exams=total_exams,
        upcoming_exams=upcoming_exams,
        ongoing_exams=ongoing_exams,
        completed_exams=completed_exams
    )


# ==========================================
# CREATE EXAM
# ==========================================

@exam_management_bp.route(
    "/create",
    methods=["GET", "POST"]
)
def create_exam():

    if request.method == "POST":

        conn = get_exam_db()

        try:

            exam_name = request.form.get(
                "exam_name", ""
            ).strip()

            exam_type = request.form.get(
                "exam_type", ""
            ).strip()

            course_type = request.form.get(
                "course_type", ""
            ).strip().upper()

            course = request.form.get(
                "course", ""
            ).strip()

            semester = request.form.get(
                "semester", ""
            ).strip()

            subject_name = request.form.get(
                "subject_name", ""
            ).strip()

            exam_date = request.form.get(
                "exam_date", ""
            )

            start_time = request.form.get(
                "start_time", ""
            )

            instructions = request.form.get(
                "instructions", ""
            ).strip()

            duration = int(
                request.form.get("duration_minutes", 0)
            )

            total_marks = int(
                request.form.get("total_marks", 0)
            )

            passing_marks = int(
                request.form.get("passing_marks", 0)
            )

            if not all([
                exam_name,
                exam_type,
                course_type,
                course,
                semester,
                subject_name,
                exam_date,
                start_time
            ]):

                raise ValueError(
                    "Please fill all required fields."
                )

            if course_type not in ("UG", "PG"):

                raise ValueError(
                    "Invalid course type."
                )

            if exam_type not in (
                "Internal",
                "Mid-Term",
                "Final",
                "Practical"
            ):

                raise ValueError(
                    "Invalid exam type."
                )

            if duration <= 0:

                raise ValueError(
                    "Duration must be greater than zero."
                )

            if total_marks <= 0:

                raise ValueError(
                    "Total marks must be greater than zero."
                )

            if not 0 <= passing_marks <= total_marks:

                raise ValueError(
                    "Passing marks cannot exceed total marks."
                )

            datetime.strptime(
                exam_date, "%Y-%m-%d"
            )

            datetime.strptime(
                start_time, "%H:%M"
            )

            # Check whether subject exists

            subject = conn.execute("""
                SELECT 1
                FROM subjects
                WHERE LOWER(TRIM(subject_name)) =
                      LOWER(TRIM(?))
                  AND UPPER(TRIM(course_type)) = ?
                LIMIT 1
            """, (
                subject_name,
                course_type
            )).fetchone()

            if not subject:

                raise ValueError(
                    "Selected subject does not exist for this course type."
                )

            # Insert exam

            conn.execute("""
                INSERT INTO exams (
                    exam_name,
                    exam_type,
                    course_type,
                    course,
                    semester,
                    subject_name,
                    exam_date,
                    start_time,
                    duration_minutes,
                    total_marks,
                    passing_marks,
                    instructions,
                    is_manually_completed
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """, (
                exam_name,
                exam_type,
                course_type,
                course,
                semester,
                subject_name,
                exam_date,
                start_time,
                duration,
                total_marks,
                passing_marks,
                instructions
            ))

            conn.commit()

            flash(
                "Exam created successfully!",
                "success"
            )

            return redirect(
                url_for("exam_management.exams")
            )

        except (ValueError, TypeError) as error:

            conn.rollback()

            flash(str(error), "error")

        except sqlite3.Error:

            conn.rollback()

            flash(
                "Database error. Unable to create exam.",
                "error"
            )

        finally:
            conn.close()

    # Fetch dropdown data

    conn = get_exam_db()

    try:

        subjects = conn.execute("""
            SELECT DISTINCT subject_name, course_type
            FROM subjects
            ORDER BY subject_name
        """).fetchall()

        courses = conn.execute("""
            SELECT DISTINCT course, course_type
            FROM students
            WHERE course IS NOT NULL
              AND TRIM(course) != ''
            ORDER BY course
        """).fetchall()

    finally:
        conn.close()

    return render_template(
        "exam/create_exam.html",
        subjects=subjects,
        courses=courses
    )


# ==========================================
# MARK EXAM AS COMPLETED
# ==========================================

@exam_management_bp.route(
    "/complete/<int:exam_id>",
    methods=["POST"]
)
def complete_exam(exam_id):

    conn = get_exam_db()

    try:

        exam = conn.execute("""
            SELECT id
            FROM exams
            WHERE id = ?
        """, (exam_id,)).fetchone()

        if not exam:

            flash(
                "Exam not found.",
                "error"
            )

        else:

            conn.execute("""
                UPDATE exams
                SET is_manually_completed = 1
                WHERE id = ?
            """, (exam_id,))

            conn.commit()

            flash(
                "Exam marked as completed successfully!",
                "success"
            )

    except sqlite3.Error:

        conn.rollback()

        flash(
            "Unable to update exam status.",
            "error"
        )

    finally:
        conn.close()

    return redirect(
        url_for("exam_management.exams")
    )


# ==========================================
# REOPEN EXAM
# ==========================================

@exam_management_bp.route(
    "/reopen/<int:exam_id>",
    methods=["POST"]
)
def reopen_exam(exam_id):

    conn = get_exam_db()

    try:

        exam = conn.execute("""
            SELECT id
            FROM exams
            WHERE id = ?
        """, (exam_id,)).fetchone()

        if not exam:

            flash(
                "Exam not found.",
                "error"
            )

        else:

            conn.execute("""
                UPDATE exams
                SET is_manually_completed = 0
                WHERE id = ?
            """, (exam_id,))

            conn.commit()

            flash(
                "Exam reopened successfully!",
                "success"
            )

    except sqlite3.Error:

        conn.rollback()

        flash(
            "Unable to reopen exam.",
            "error"
        )

    finally:
        conn.close()

    return redirect(
        url_for("exam_management.exams")
    )


# ==========================================
# DELETE EXAM
# ==========================================

@exam_management_bp.route(
    "/delete/<int:exam_id>",
    methods=["POST"]
)
def delete_exam(exam_id):

    conn = get_exam_db()

    try:

        conn.execute("""
            DELETE FROM exam_results
            WHERE exam_id = ?
        """, (exam_id,))

        cursor = conn.execute("""
            DELETE FROM exams
            WHERE id = ?
        """, (exam_id,))

        if cursor.rowcount == 0:

            flash(
                "Exam not found.",
                "error"
            )

        else:

            conn.commit()

            flash(
                "Exam deleted successfully!",
                "delete-success"
            )

    except sqlite3.Error:

        conn.rollback()

        flash(
            "Unable to delete exam.",
            "error"
        )

    finally:

        conn.close()

    return redirect(
        url_for("exam_management.exams")
    )
