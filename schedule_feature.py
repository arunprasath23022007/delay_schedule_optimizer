from flask import Blueprint, request, redirect, url_for, render_template_string
import sqlite3
import os
from datetime import datetime, timedelta

schedule_bp = Blueprint("schedule", __name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEDULE_DB = os.path.join(BASE_DIR, "schedule_planner.db")


# ---------------- DATABASE ----------------

def init_schedule_db():
    connection = sqlite3.connect(SCHEDULE_DB)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_name TEXT NOT NULL,
            scheduled_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            duration_hours REAL NOT NULL,
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


init_schedule_db()


# ---------------- HELPERS ----------------

def get_schedule():
    connection = sqlite3.connect(SCHEDULE_DB)
    connection.row_factory = sqlite3.Row

    tasks = connection.execute("""
        SELECT * FROM scheduled_tasks
        ORDER BY scheduled_date, start_time
    """).fetchall()

    connection.close()

    now = datetime.now()
    results = []

    for task in tasks:
        item = dict(task)

        try:
            start = datetime.strptime(
                item["scheduled_date"] + " " + item["start_time"],
                "%Y-%m-%d %H:%M"
            )

            finish = start + timedelta(
                hours=float(item["duration_hours"])
            )

            item["finish_time"] = finish.strftime("%H:%M")

            if item["status"] == "Completed":
                item["alert"] = "Completed"
                item["alert_type"] = "success"

            elif now > finish:
                item["alert"] = "Overdue"
                item["alert_type"] = "danger"

            elif start <= now <= finish:
                item["alert"] = "In Progress / Due Now"
                item["alert_type"] = "warning"

            elif timedelta(0) <= start - now <= timedelta(minutes=30):
                item["alert"] = "Starting Soon"
                item["alert_type"] = "warning"

            else:
                item["alert"] = "Upcoming"
                item["alert_type"] = "normal"

        except (ValueError, TypeError):
            item["finish_time"] = "-"
            item["alert"] = "Check Schedule"
            item["alert_type"] = "warning"

        results.append(item)

    return results


# ---------------- PLANNER PAGE ----------------

PLANNER_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">

<title>Smart Schedule Planner</title>

<style>
body {
    font-family: Arial, sans-serif;
    background: #f3f5f9;
    color: #202938;
    margin: 0;
    padding: 25px;
}

.container {
    max-width: 1100px;
    margin: auto;
}

h1 {
    color: #233c77;
}

.card {
    background: white;
    padding: 22px;
    border-radius: 12px;
    margin-bottom: 22px;
    box-shadow: 0 3px 12px #00000010;
}

form {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px;
}

input, select, button {
    padding: 11px;
    border-radius: 6px;
    border: 1px solid #ccd2df;
    font-size: 14px;
    box-sizing: border-box;
    width: 100%;
}

button {
    background: #3159bd;
    color: white;
    cursor: pointer;
    border: none;
    font-weight: bold;
}

button:hover {
    background: #233c77;
}

table {
    width: 100%;
    border-collapse: collapse;
    background: white;
}

th, td {
    padding: 12px 9px;
    text-align: left;
    border-bottom: 1px solid #e7eaf0;
}

th {
    background: #eaf0ff;
}

.badge {
    padding: 5px 8px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: bold;
}

.success { background: #d9f8e5; color: #17683a; }
.danger { background: #ffe0e0; color: #a51e1e; }
.warning { background: #fff0c9; color: #825900; }
.normal { background: #e7edff; color: #2549a0; }

.action {
    display: inline-block;
    width: auto;
    margin: 2px;
    padding: 7px;
    text-decoration: none;
    border-radius: 5px;
    background: #3159bd;
    color: white;
    font-size: 12px;
}

.delete {
    background: #b82f36;
}

@media(max-width: 700px) {
    body { padding: 10px; }
    .table-wrap { overflow-x: auto; }
    table { min-width: 850px; }
}
</style>
</head>

<body>
<div class="container">

<h1>📅 Smart Schedule Planner</h1>
<p>Plan your tasks, monitor deadlines and identify delays.</p>

<div class="card">
    <h2>Create a Schedule</h2>

    <form action="{{ url_for('schedule.add_schedule') }}" method="POST">

        <input
            type="text"
            name="task_name"
            placeholder="Task name"
            required
        >

        <input
            type="date"
            name="scheduled_date"
            required
        >

        <input
            type="time"
            name="start_time"
            required
        >

        <input
            type="number"
            name="duration_hours"
            placeholder="Duration in hours"
            min="0.25"
            max="24"
            step="0.25"
            required
        >

        <select name="priority">
            <option value="High">High Priority</option>
            <option value="Medium" selected>Medium Priority</option>
            <option value="Low">Low Priority</option>
        </select>

        <button type="submit">+ Add Schedule</button>

    </form>
</div>

<div class="card">
    <h2>My Daily Schedule</h2>

    <div class="table-wrap">
    <table>
        <thead>
        <tr>
            <th>Task</th>
            <th>Date</th>
            <th>Start</th>
            <th>Finish</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Alert</th>
            <th>Actions</th>
        </tr>
        </thead>

        <tbody>
        {% for task in tasks %}
        <tr>
            <td>{{ task.task_name }}</td>
            <td>{{ task.scheduled_date }}</td>
            <td>{{ task.start_time }}</td>
            <td>{{ task.finish_time }}</td>
            <td>{{ task.priority }}</td>
            <td>{{ task.status }}</td>
            <td>
                <span class="badge {{ task.alert_type }}">
                    {{ task.alert }}
                </span>
            </td>
            <td>
                {% if task.status != 'Completed' %}
                <a class="action"
                   href="{{ url_for('schedule.complete_schedule',
                                    task_id=task.id) }}">
                    Complete
                </a>
                {% endif %}

                <a class="action delete"
                   href="{{ url_for('schedule.delete_schedule',
                                    task_id=task.id) }}"
                   onclick="return confirm('Delete this scheduled task?')">
                    Delete
                </a>
            </td>
        </tr>
        {% else %}
        <tr>
            <td colspan="8">No scheduled tasks yet. Add your first task above!</td>
        </tr>
        {% endfor %}
        </tbody>
    </table>
    </div>
</div>

<div class="card">
    <h2>💡 Schedule Recommendations</h2>
    <p>
        Complete overdue high-priority tasks first. Review upcoming tasks
        before starting new work. If a task runs late, adjust its schedule
        and account for the time needed to finish it.
    </p>
    <p>
        <strong>Note:</strong> The alerts are calculated when this page loads.
        This first version does not send notifications while the application
        is closed.
    </p>
</div>

</div>
</body>
</html>
"""


# ---------------- ROUTES ----------------

@schedule_bp.route("/planner")
def planner():
    tasks = get_schedule()

    return render_template_string(
        PLANNER_HTML,
        tasks=tasks
    )


@schedule_bp.route("/planner/add", methods=["POST"])
def add_schedule():
    task_name = request.form.get("task_name", "").strip()
    scheduled_date = request.form.get("scheduled_date", "")
    start_time = request.form.get("start_time", "")
    priority = request.form.get("priority", "Medium")

    try:
        duration = float(request.form.get("duration_hours", "0"))
    except (ValueError, TypeError):
        return "Invalid duration. Please go back and enter a valid number.", 400

    if not task_name or not scheduled_date or not start_time:
        return "Please complete all required fields.", 400

    if duration <= 0 or duration > 24:
        return "Duration must be greater than 0 and no more than 24 hours.", 400

    try:
        datetime.strptime(scheduled_date, "%Y-%m-%d")
        datetime.strptime(start_time, "%H:%M")
    except ValueError:
        return "Invalid date or start time.", 400

    if priority not in ("High", "Medium", "Low"):
        priority = "Medium"

    connection = sqlite3.connect(SCHEDULE_DB)

    connection.execute("""
        INSERT INTO scheduled_tasks
        (task_name, scheduled_date, start_time, duration_hours,
         priority, status, created_at)
        VALUES (?, ?, ?, ?, ?, 'Pending', ?)
    """, (
        task_name,
        scheduled_date,
        start_time,
        duration,
        priority,
        datetime.now().isoformat(timespec="seconds")
    ))

    connection.commit()
    connection.close()

    return redirect(url_for("schedule.planner"))


@schedule_bp.route("/planner/complete/<int:task_id>")
def complete_schedule(task_id):
    connection = sqlite3.connect(SCHEDULE_DB)

    connection.execute("""
        UPDATE scheduled_tasks
        SET status = 'Completed'
        WHERE id = ?
    """, (task_id,))

    connection.commit()
    connection.close()

    return redirect(url_for("schedule.planner"))


@schedule_bp.route("/planner/delete/<int:task_id>")
def delete_schedule(task_id):
    connection = sqlite3.connect(SCHEDULE_DB)

    connection.execute("""
        DELETE FROM scheduled_tasks
        WHERE id = ?
    """, (task_id,))

    connection.commit()
    connection.close()

    return redirect(url_for("schedule.planner"))