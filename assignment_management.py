import os
import sqlite3
from datetime import date
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, jsonify
)

assignment_management_bp = Blueprint(
    "assignment_management",
    __name__,
    url_prefix="/assignments"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_assignment_table():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            course_type TEXT NOT NULL,
            subject_name TEXT NOT NULL,
            subject_code TEXT,
            assigned_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            total_marks INTEGER NOT NULL DEFAULT 100,
            is_completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Add completion column to an existing database if needed
    columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(assignments)"
        ).fetchall()
    }

    if "is_completed" not in columns:
        conn.execute("""
            ALTER TABLE assignments
            ADD COLUMN is_completed INTEGER NOT NULL DEFAULT 0
        """)

    conn.commit()
    conn.close()


init_assignment_table()


def get_subjects(course_type):
    conn = get_db()

    subjects = conn.execute("""
        SELECT
            TRIM(subject_name) AS subject_name,
            MAX(TRIM(COALESCE(subject_code, ''))) AS subject_code
        FROM subjects
        WHERE UPPER(TRIM(COALESCE(course_type, ''))) = ?
          AND TRIM(COALESCE(subject_name, '')) != ''
        GROUP BY LOWER(TRIM(subject_name))
        ORDER BY subject_name COLLATE NOCASE
    """, (course_type,)).fetchall()

    conn.close()
    return subjects


def validate_subject(course_type, subject_name):
    conn = get_db()

    subject = conn.execute("""
        SELECT subject_name, subject_code
        FROM subjects
        WHERE UPPER(TRIM(COALESCE(course_type, ''))) = ?
          AND LOWER(TRIM(subject_name)) = LOWER(TRIM(?))
        LIMIT 1
    """, (course_type, subject_name)).fetchone()

    conn.close()
    return subject


def get_assignment_status(assignment, today):

    if int(assignment["is_completed"] or 0) == 1:
        return "Completed"

    if assignment["assigned_date"] > today:
        return "Upcoming"

    if assignment["due_date"] < today:
        return "Overdue"

    return "Active"


# Assignment Dashboard
@assignment_management_bp.route("/")
def assignment_management():

    conn = get_db()

    assignments = conn.execute("""
        SELECT *
        FROM assignments
        ORDER BY due_date ASC, id DESC
    """).fetchall()

    conn.close()

    today = date.today().isoformat()

    status_counts = {
        "Upcoming": 0,
        "Active": 0,
        "Overdue": 0,
        "Completed": 0
    }

    assignment_rows = []

    for assignment in assignments:

        row = dict(assignment)

        row["status"] = get_assignment_status(
            row, today
        )

        status_counts[row["status"]] += 1

        assignment_rows.append(row)

    return render_template(
        "assignment_management.html",
        assignments=assignment_rows,
        total_assignments=len(assignment_rows),
        upcoming_assignments=status_counts["Upcoming"],
        active_assignments=status_counts["Active"],
        overdue_assignments=status_counts["Overdue"],
        completed_assignments=status_counts["Completed"],
        today=today
    )


# Load UG / PG Subjects
@assignment_management_bp.route("/subjects/<course_type>")
def subjects_for_course(course_type):

    course_type = (course_type or "").upper()

    if course_type not in ["UG", "PG"]:
        return jsonify({"subjects": []}), 400

    subjects = get_subjects(course_type)

    return jsonify({
        "subjects": [
            {
                "subject_name": s["subject_name"],
                "subject_code": s["subject_code"]
            }
            for s in subjects
        ]
    })


# Create Assignment
@assignment_management_bp.route(
    "/create", methods=["GET", "POST"]
)
def create_assignment():

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        course_type = request.form.get("course_type", "").upper()
        subject_name = request.form.get("subject_name", "").strip()
        assigned_date = request.form.get("assigned_date", "")
        due_date = request.form.get("due_date", "")

        try:
            total_marks = int(
                request.form.get("total_marks", 100)
            )

            if total_marks <= 0:
                raise ValueError

        except (TypeError, ValueError):

            flash("Enter valid total marks.", "error")

            return redirect(url_for(
                "assignment_management.create_assignment"
            ))

        if course_type not in ["UG", "PG"]:

            flash("Please select UG or PG.", "error")

            return redirect(url_for(
                "assignment_management.create_assignment"
            ))

        if not all([
            title, subject_name,
            assigned_date, due_date
        ]):

            flash("Please fill all required fields.", "error")

            return redirect(url_for(
                "assignment_management.create_assignment"
            ))

        if due_date < assigned_date:

            flash(
                "Due date cannot be before assignment date.",
                "error"
            )

            return redirect(url_for(
                "assignment_management.create_assignment"
            ))

        subject = validate_subject(
            course_type, subject_name
        )

        if not subject:

            flash(
                "Selected subject does not belong to this course.",
                "error"
            )

            return redirect(url_for(
                "assignment_management.create_assignment"
            ))

        conn = get_db()

        conn.execute("""
            INSERT INTO assignments (
                title,
                description,
                course_type,
                subject_name,
                subject_code,
                assigned_date,
                due_date,
                total_marks,
                is_completed
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
        """, (
            title,
            description,
            course_type,
            subject["subject_name"],
            subject["subject_code"] or "",
            assigned_date,
            due_date,
            total_marks
        ))

        conn.commit()
        conn.close()

        flash(
            "Assignment created successfully!",
            "success"
        )

        return redirect(url_for(
            "assignment_management.assignment_management"
        ))

    return render_template(
        "create_assignment.html",
        assignment=None,
        selected_course_type="",
        today=date.today().isoformat()
    )


# Edit Assignment
@assignment_management_bp.route(
    "/edit/<int:assignment_id>",
    methods=["GET", "POST"]
)
def edit_assignment(assignment_id):

    conn = get_db()

    assignment = conn.execute("""
        SELECT *
        FROM assignments
        WHERE id = ?
    """, (assignment_id,)).fetchone()

    conn.close()

    if not assignment:

        flash("Assignment not found.", "error")

        return redirect(url_for(
            "assignment_management.assignment_management"
        ))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        course_type = request.form.get("course_type", "").upper()
        subject_name = request.form.get("subject_name", "").strip()
        assigned_date = request.form.get("assigned_date", "")
        due_date = request.form.get("due_date", "")

        try:
            total_marks = int(
                request.form.get("total_marks", 100)
            )

            if total_marks <= 0:
                raise ValueError

        except (TypeError, ValueError):

            flash("Enter valid total marks.", "error")

            return redirect(url_for(
                "assignment_management.edit_assignment",
                assignment_id=assignment_id
            ))

        if course_type not in ["UG", "PG"]:

            flash("Please select UG or PG.", "error")

            return redirect(url_for(
                "assignment_management.edit_assignment",
                assignment_id=assignment_id
            ))

        if not all([
            title, subject_name,
            assigned_date, due_date
        ]):

            flash("Please fill all required fields.", "error")

            return redirect(url_for(
                "assignment_management.edit_assignment",
                assignment_id=assignment_id
            ))

        if due_date < assigned_date:

            flash(
                "Due date cannot be before assignment date.",
                "error"
            )

            return redirect(url_for(
                "assignment_management.edit_assignment",
                assignment_id=assignment_id
            ))

        subject = validate_subject(
            course_type, subject_name
        )

        if not subject:

            flash(
                "Invalid subject for selected course.",
                "error"
            )

            return redirect(url_for(
                "assignment_management.edit_assignment",
                assignment_id=assignment_id
            ))

        conn = get_db()

        conn.execute("""
            UPDATE assignments
            SET
                title = ?,
                description = ?,
                course_type = ?,
                subject_name = ?,
                subject_code = ?,
                assigned_date = ?,
                due_date = ?,
                total_marks = ?
            WHERE id = ?
        """, (
            title,
            description,
            course_type,
            subject["subject_name"],
            subject["subject_code"] or "",
            assigned_date,
            due_date,
            total_marks,
            assignment_id
        ))

        conn.commit()
        conn.close()

        flash(
            "Assignment updated successfully!",
            "success"
        )

        return redirect(url_for(
            "assignment_management.assignment_management"
        ))

    return render_template(
        "create_assignment.html",
        assignment=assignment,
        selected_course_type=assignment["course_type"],
        today=date.today().isoformat()
    )


# Mark Completed / Reopen Assignment
@assignment_management_bp.route(
    "/complete/<int:assignment_id>",
    methods=["POST"]
)
def toggle_assignment_completion(assignment_id):

    conn = get_db()

    assignment = conn.execute("""
        SELECT id, is_completed
        FROM assignments
        WHERE id = ?
    """, (assignment_id,)).fetchone()

    if not assignment:

        conn.close()

        flash("Assignment not found.", "error")

        return redirect(url_for(
            "assignment_management.assignment_management"
        ))

    new_value = (
        0 if int(assignment["is_completed"] or 0) else 1
    )

    conn.execute("""
        UPDATE assignments
        SET is_completed = ?
        WHERE id = ?
    """, (new_value, assignment_id))

    conn.commit()
    conn.close()

    if new_value:
        flash(
            "Assignment marked as completed.",
            "success"
        )
    else:
        flash(
            "Assignment reopened successfully.",
            "success"
        )

    return redirect(url_for(
        "assignment_management.assignment_management"
    ))


# Delete Assignment
@assignment_management_bp.route(
    "/delete/<int:assignment_id>",
    methods=["POST"]
)
def delete_assignment(assignment_id):

    conn = get_db()

    cursor = conn.execute("""
        DELETE FROM assignments
        WHERE id = ?
    """, (assignment_id,))

    conn.commit()

    deleted = cursor.rowcount

    conn.close()

    if deleted:
        flash(
            "Assignment deleted successfully!",
            "success"
        )
    else:
        flash(
            "Assignment not found.",
            "error"
        )

    return redirect(url_for(
        "assignment_management.assignment_management"
    ))