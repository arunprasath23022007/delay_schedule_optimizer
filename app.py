
import os
import csv
import io
import secrets
from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
    make_response
)
from werkzeug.utils import secure_filename

from database import (
    init_db,
    get_all_tasks,
    add_task,
    delete_task,
    clear_tasks,
    import_tasks
)

from file_analyzer import (
    analyze_tasks,
    read_task_file,
    normalize_task_rows
)


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    secrets.token_hex(32)
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

ALLOWED_EXTENSIONS = {"csv", "xlsx", "xlsm"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

init_db()


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


def task_value(task, key, default=""):
    """Read a field from a dictionary or database row."""

    try:
        value = task[key]
        return default if value is None else value
    except (KeyError, IndexError, TypeError):
        return getattr(task, key, default)


def task_to_dict(task):
    """Convert a database task row into a normal dictionary."""

    try:
        return dict(task)
    except (TypeError, ValueError):
        return {
            "id": task_value(task, "id"),
            "task_name": task_value(task, "task_name"),
            "priority": task_value(task, "priority", "Medium"),
            "planned_days": task_value(task, "planned_days", 0),
            "actual_days": task_value(task, "actual_days", 0),
            "deadline": task_value(task, "deadline", ""),
            "category": task_value(task, "category", "General"),
            "status": task_value(task, "status", "Pending")
        }


def calculate_dashboard_metrics(tasks, analysis):
    """Calculate additional dashboard metrics."""

    total = len(tasks)

    completed = sum(
        1 for task in tasks
        if str(task_value(task, "status", "")).lower() == "completed"
    )

    pending = sum(
        1 for task in tasks
        if str(task_value(task, "status", "")).lower() == "pending"
    )

    in_progress = sum(
        1 for task in tasks
        if str(task_value(task, "status", "")).lower()
        in {"in progress", "in_progress", "in-progress"}
    )

    completion_rate = round(
        (completed / total) * 100, 1
    ) if total else 0

    delayed_count = int(analysis.get("delayed_count", 0))

    delay_rate = round(
        (delayed_count / total) * 100, 1
    ) if total else 0

    high_priority_pending = sum(
        1 for task in tasks
        if str(task_value(task, "priority", "")).lower() == "high"
        and str(task_value(task, "status", "")).lower()
        in {"pending", "in progress", "in_progress", "in-progress"}
    )

    category_counts = {}

    for task in tasks:
        category = str(
            task_value(task, "category", "General") or "General"
        )

        category_counts[category] = (
            category_counts.get(category, 0) + 1
        )

    return {
        "total": total,
        "completed": completed,
        "pending": pending,
        "in_progress": in_progress,
        "completion_rate": completion_rate,
        "delay_rate": delay_rate,
        "high_priority_pending": high_priority_pending,
        "category_labels": list(category_counts.keys()),
        "category_values": list(category_counts.values())
    }


def create_recommendations(tasks, analysis):
    """Generate additional recommendations from recorded task data."""

    recommendations = []

    if not tasks:
        return [
            "Add tasks or upload historical task records to receive "
            "personalized recommendations."
        ]

    delayed_count = int(analysis.get("delayed_count", 0))
    delay_days = float(analysis.get("delay_days", 0) or 0)

    if delayed_count:
        recommendations.append(
            f"{delayed_count} task(s) were delayed. Compare their "
            "planned and actual durations before estimating similar tasks."
        )

    if delay_days > 0:
        buffer = round(
            delay_days / max(delayed_count, 1), 1
        )

        recommendations.append(
            f"The recorded average extra time per delayed task is "
            f"approximately {buffer} day(s). Consider this historical "
            "evidence when planning similar work; it is not a guaranteed buffer."
        )

    recurring = analysis.get("recurring_categories", [])

    for item in recurring:
        category = item.get("category", "General")
        count = item.get("delay_count", 0)

        recommendations.append(
            f"Review the {category} category: it has {count} delayed "
            "records. Check workload, dependencies, interruptions, and "
            "whether the original estimates were realistic."
        )

    high_priority = [
        task for task in tasks
        if str(task_value(task, "priority", "")).lower() == "high"
        and str(task_value(task, "status", "")).lower()
        in {"pending", "in progress", "in_progress", "in-progress"}
    ]

    if high_priority:
        recommendations.append(
            f"Review your {len(high_priority)} unfinished high-priority "
            "task(s) first, while considering their deadlines and dependencies."
        )

    unfinished = [
        task for task in tasks
        if str(task_value(task, "status", "")).lower()
        not in {"completed"}
    ]

    long_tasks = []

    for task in unfinished:
        try:
            planned = float(task_value(task, "planned_days", 0))

            if planned >= 5:
                long_tasks.append(
                    str(task_value(task, "task_name", "Unnamed task"))
                )
        except (TypeError, ValueError):
            continue

    if long_tasks:
        recommendations.append(
            "Consider breaking long tasks into smaller milestones: "
            + ", ".join(long_tasks[:5])
            + "."
        )

    if not recommendations:
        recommendations.append(
            "Continue recording planned and actual durations. "
            "Consistent records will help reveal patterns over time."
        )

    return recommendations


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.route("/", methods=["GET", "POST"])
def login():

    if session.get("logged_in"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if (
            email == "admin@example.com"
            and password == "admin123"
        ):
            session["logged_in"] = True

            flash("Login successful!", "success")

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    tasks = get_all_tasks()

    analysis = analyze_tasks(tasks)

    metrics = calculate_dashboard_metrics(tasks, analysis)

    recommendations = create_recommendations(
        tasks,
        analysis
    )

    # Convert database records to dictionaries for chart data.
    chart_tasks = [
        task_to_dict(task)
        for task in tasks
    ]

    # These are the actual task records, not sample data.
    chart_data = {
        "status_labels": [
            "Completed",
            "Pending",
            "In Progress"
        ],
        "status_values": [
            metrics["completed"],
            metrics["pending"],
            metrics["in_progress"]
        ],
        "category_labels": metrics["category_labels"],
        "category_values": metrics["category_values"]
    }

    return render_template(
        "index.html",
        tasks=tasks,
        analysis=analysis,
        metrics=metrics,
        recommendations=recommendations,
        chart_data=chart_data
    )


# --------------------------------------------------
# ADD TASK
# --------------------------------------------------

@app.route("/add-task", methods=["GET", "POST"])
@login_required
def add_task_route():

    if request.method == "GET":
        return redirect(url_for("dashboard"))

    task_name = request.form.get(
        "task_name", ""
    ).strip()

    priority = request.form.get(
        "priority", "Medium"
    ).strip().title()

    planned_days = request.form.get(
        "planned_days", "1"
    )

    actual_days = request.form.get(
        "actual_days", "0"
    )

    deadline = request.form.get(
        "deadline", ""
    ).strip()

    category = request.form.get(
        "category", "General"
    ).strip()

    status = request.form.get(
        "status", "Pending"
    ).strip().title()

    if not task_name:
        flash("Please enter a task name.", "error")
        return redirect(url_for("dashboard"))

    if priority not in {"High", "Medium", "Low"}:
        priority = "Medium"

    if status not in {"Pending", "In Progress", "Completed"}:
        status = "Pending"

    try:
        planned = float(planned_days)
        actual = float(actual_days)

        if planned <= 0 or actual < 0:
            raise ValueError

    except (ValueError, TypeError):
        flash(
            "Planned days must be greater than zero, "
            "and actual days cannot be negative.",
            "error"
        )

        return redirect(url_for("dashboard"))

    add_task(
        task_name,
        priority,
        planned,
        actual,
        deadline,
        category or "General",
        status
    )

    flash("Task added successfully!", "success")

    return redirect(url_for("dashboard"))


# --------------------------------------------------
# CSV / EXCEL UPLOAD
# --------------------------------------------------

@app.route("/upload", methods=["POST"])
@login_required
def upload_file():

    if "file" not in request.files:
        flash("Please select a CSV or Excel file.", "error")
        return redirect(url_for("dashboard"))

    uploaded_file = request.files["file"]

    if not uploaded_file.filename:
        flash("No file selected.", "error")
        return redirect(url_for("dashboard"))

    if not allowed_file(uploaded_file.filename):
        flash(
            "Upload a CSV, XLSX, or XLSM file.",
            "error"
        )

        return redirect(url_for("dashboard"))

    original_name = secure_filename(
        uploaded_file.filename
    )

    if not original_name:
        flash("Invalid filename.", "error")
        return redirect(url_for("dashboard"))

    extension = original_name.rsplit(".", 1)[1].lower()

    saved_name = (
        datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        + "_"
        + original_name
    )

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        saved_name
    )

    try:
        uploaded_file.save(file_path)

        raw_rows = read_task_file(
            file_path,
            extension
        )

        normalized_tasks = normalize_task_rows(
            raw_rows
        )

        if not normalized_tasks:
            flash(
                "No valid tasks found. Check the file headings "
                "and task records.",
                "error"
            )

            return redirect(url_for("dashboard"))

        import_tasks(normalized_tasks)

        flash(
            f"Successfully imported {len(normalized_tasks)} task(s).",
            "success"
        )

    except Exception:
        app.logger.exception("File import failed")

        flash(
            "Could not import this file. Check its format, "
            "column names, and contents.",
            "error"
        )

    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                app.logger.warning(
                    "Could not remove temporary upload."
                )

    return redirect(url_for("dashboard"))


# --------------------------------------------------
# DELETE TASK
# --------------------------------------------------

@app.route(
    "/delete-task/<int:task_id>",
    methods=["POST"]
)
@login_required
def delete_task_route(task_id):

    delete_task(task_id)

    flash("Task deleted successfully.", "success")

    return redirect(url_for("dashboard"))


# --------------------------------------------------
# CLEAR TASKS
# --------------------------------------------------

@app.route("/clear-tasks", methods=["POST"])
@login_required
def clear_tasks_route():

    clear_tasks()

    flash("All tasks have been cleared.", "success")

    return redirect(url_for("dashboard"))


# --------------------------------------------------
# DOWNLOAD CSV REPORT
# --------------------------------------------------

@app.route("/export-csv")
@login_required
def export_csv():

    tasks = [
        task_to_dict(task)
        for task in get_all_tasks()
    ]

    output = io.StringIO()

    fieldnames = [
        "id",
        "task_name",
        "priority",
        "planned_days",
        "actual_days",
        "deadline",
        "category",
        "status"
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=fieldnames,
        extrasaction="ignore"
    )

    writer.writeheader()

    for task in tasks:
        writer.writerow({
            field: task.get(field, "")
            for field in fieldnames
        })

    response = make_response(
        "\ufeff" + output.getvalue()
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=task_analysis_report.csv"
    )

    response.headers["Content-Type"] = (
        "text/csv; charset=utf-8"
    )

    return response


# --------------------------------------------------
# BUILT-IN TASK CHATBOT
# --------------------------------------------------

@app.route("/chat", methods=["POST"])
@login_required
def chatbot():

    data = request.get_json(silent=True) or {}

    message = str(
        data.get("message", "")
    ).strip().lower()

    if not message:
        return jsonify({
            "reply": "Please enter a question about your tasks."
        }), 400

    tasks = [
        task_to_dict(task)
        for task in get_all_tasks()
    ]

    analysis = analyze_tasks(
        get_all_tasks()
    )

    metrics = calculate_dashboard_metrics(
        tasks,
        analysis
    )

    total = metrics["total"]
    completed = metrics["completed"]
    pending = metrics["pending"]
    in_progress = metrics["in_progress"]

    delayed = int(
        analysis.get("delayed_count", 0)
    )

    delay_days = float(
        analysis.get("delay_days", 0) or 0
    )

    recommendations = create_recommendations(
        tasks,
        analysis
    )

    high_priority_tasks = [
        task for task in tasks
        if str(task.get("priority", "")).lower() == "high"
        and str(task.get("status", "")).lower()
        in {"pending", "in progress", "in_progress", "in-progress"}
    ]

    if any(word in message for word in [
        "hello", "hi", "hey"
    ]):
        reply = (
            "Hello! I'm your Schedule Assistant. "
            "Ask me about your delays, pending tasks, priorities, "
            "schedule, or time-management recommendations."
        )

    elif any(word in message for word in [
        "how many", "total task", "number of task", "task count"
    ]):
        reply = (
            f"You currently have {total} task(s): "
            f"{completed} completed, {pending} pending, "
            f"and {in_progress} in progress."
        )

    elif any(word in message for word in [
        "delay", "late", "recurring", "behind schedule"
    ]):
        recurring = analysis.get(
            "recurring_categories", []
        )

        if delayed == 0:
            reply = (
                "The current analysis has not identified delayed tasks. "
                "Continue recording actual durations to monitor future delays."
            )
        else:
            reply = (
                f"The analysis identifies {delayed} delayed task(s), "
                f"with approximately {delay_days:.1f} extra day(s) recorded."
            )

            if recurring:
                names = ", ".join(
                    str(item.get("category", "General"))
                    for item in recurring
                )

                reply += (
                    f" Categories with repeated delays include: {names}. "
                    "Review their workload, dependencies, interruptions, "
                    "and duration estimates."
                )
            else:
                reply += (
                    " Review delayed task records to identify common causes."
                )

    elif any(word in message for word in [
        "priority", "important", "first", "urgent"
    ]):
        if high_priority_tasks:
            names = [
                str(task.get("task_name", "Unnamed task"))
                for task in high_priority_tasks[:5]
            ]

            reply = (
                "Start by reviewing these unfinished high-priority tasks: "
                + ", ".join(names)
                + ". Check deadlines and dependencies before finalizing "
                "the order."
            )
        else:
            reply = (
                "There are no unfinished high-priority tasks recorded. "
                "Check deadlines and mark genuinely urgent tasks as High."
            )

    elif any(word in message for word in [
        "suggest", "improve", "reduce", "recommend", "help"
    ]):
        reply = "Here are recommendations based on your current records:\n"

        reply += "\n".join(
            "- " + item
            for item in recommendations[:6]
        )

    elif any(word in message for word in [
        "schedule", "plan", "today", "organize", "order"
    ]):
        scheduled = analysis.get("scheduled", [])

        if scheduled:
            names = [
                str(task_value(task, "task_name", "Unnamed task"))
                for task in scheduled[:5]
            ]

            reply = (
                "Your current recommended task order begins with: "
                + " → ".join(names)
                + ". This order uses the application's priority and "
                "deadline rules; check real-world dependencies as well."
            )
        else:
            reply = (
                "No unfinished tasks are available for scheduling. "
                "Add a task or update its status."
            )

    elif any(word in message for word in [
        "completed", "progress", "performance", "rate"
    ]):
        reply = (
            f"Your current completion rate is "
            f"{metrics['completion_rate']:.1f}%. "
            f"You have completed {completed} out of {total} recorded tasks. "
            f"The recorded delay rate is {metrics['delay_rate']:.1f}%."
        )

    elif any(word in message for word in [
        "buffer", "duration", "estimate", "time"
    ]):
        reply = (
            f"The records show approximately {delay_days:.1f} extra day(s) "
            f"across {delayed} delayed task(s). Compare actual durations "
            "with planned durations for similar work. Use that evidence "
            "to adjust future estimates and add a realistic buffer."
        )

    else:
        reply = (
            "I can help with your current task records. Try asking:\n"
            "• How many tasks do I have?\n"
            "• Which tasks should I prioritize?\n"
            "• Why are tasks delayed?\n"
            "• How can I reduce recurring delays?\n"
            "• Give me time-management suggestions.\n"
            "• Show my progress."
        )

    return jsonify({
        "reply": reply
    })


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# --------------------------------------------------
# ERROR HANDLING
# --------------------------------------------------

@app.errorhandler(413)
def file_too_large(error):

    flash(
        "The uploaded file exceeds the 10 MB limit.",
        "error"
    )

    return redirect(url_for("dashboard"))


# --------------------------------------------------
# START APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
