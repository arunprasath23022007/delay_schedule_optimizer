
import sqlite3
from pathlib import Path

# Always use the database stored in the project folder.
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "tasks.db"


def get_connection():
    connection = sqlite3.connect(str(DB_PATH))
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    """Create the tasks table and upgrade older databases safely."""
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Create the table if it does not already exist.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_name TEXT NOT NULL,
                priority TEXT DEFAULT 'Medium',
                planned_days REAL DEFAULT 1,
                actual_days REAL DEFAULT 0,
                deadline TEXT DEFAULT '',
                category TEXT DEFAULT 'General',
                status TEXT DEFAULT 'Pending'
            )
        """)

        # Read existing columns so older databases can be upgraded.
        cursor.execute("PRAGMA table_info(tasks)")
        existing_columns = {
            column["name"] for column in cursor.fetchall()
        }

        # Add missing columns without deleting existing task records.
        required_columns = {
            "task_name": "TEXT DEFAULT ''",
            "priority": "TEXT DEFAULT 'Medium'",
            "planned_days": "REAL DEFAULT 1",
            "actual_days": "REAL DEFAULT 0",
            "deadline": "TEXT DEFAULT ''",
            "category": "TEXT DEFAULT 'General'",
            "status": "TEXT DEFAULT 'Pending'"
        }

        for column_name, column_type in required_columns.items():
            if column_name not in existing_columns:
                cursor.execute(
                    f"ALTER TABLE tasks ADD COLUMN "
                    f"{column_name} {column_type}"
                )

        connection.commit()

    finally:
        connection.close()


def get_all_tasks():
    """Return all tasks as dictionaries."""
    init_db()
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM tasks ORDER BY id DESC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        connection.close()


def add_task(
    task_name,
    priority,
    planned_days,
    actual_days,
    deadline="",
    category="General",
    status="Pending"
):
    """Add a task using the current database structure."""
    init_db()
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("""
            INSERT INTO tasks (
                task_name,
                priority,
                planned_days,
                actual_days,
                deadline,
                category,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            task_name,
            priority,
            planned_days,
            actual_days,
            deadline,
            category,
            status
        ))

        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def delete_task(task_id):
    """Delete one task."""
    init_db()
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def clear_tasks():
    """Delete all task records when explicitly requested."""
    init_db()
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("DELETE FROM tasks")
        connection.commit()
    finally:
        connection.close()


def import_tasks(tasks):
    """Import multiple tasks while preserving the existing database."""
    init_db()

    if not tasks:
        return 0

    connection = get_connection()
    imported_count = 0

    try:
        cursor = connection.cursor()

        for task in tasks:
            task_name = (
                task.get("task_name")
                or task.get("name")
                or task.get("task")
                or "Untitled Task"
            )

            priority = task.get("priority") or "Medium"
            planned_days = task.get("planned_days", 1)
            actual_days = task.get("actual_days", 0)
            deadline = task.get("deadline") or ""
            category = task.get("category") or "General"
            status = task.get("status") or "Pending"

            cursor.execute("""
                INSERT INTO tasks (
                    task_name,
                    priority,
                    planned_days,
                    actual_days,
                    deadline,
                    category,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                str(task_name),
                str(priority),
                float(planned_days or 1),
                float(actual_days or 0),
                str(deadline),
                str(category),
                str(status)
            ))

            imported_count += 1

        connection.commit()
        return imported_count

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# Initialize and upgrade the database when this module is loaded.
init_db()
