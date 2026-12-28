
import csv
import os
from collections import Counter


# =====================================================
# 1. READ CSV AND EXCEL FILES WITHOUT PANDAS
# =====================================================

def read_task_file(file_path, extension):

    extension = extension.lower()

    if extension == "csv":

        with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            if not reader.fieldnames:
                raise ValueError(
                    "The CSV file has no column headings."
                )

            rows = []

            for row in reader:

                cleaned_row = {}

                for key, value in row.items():

                    if key is not None:
                        cleaned_key = (
                            str(key)
                            .strip()
                            .lower()
                            .replace(" ", "_")
                        )

                        cleaned_row[cleaned_key] = (
                            value.strip()
                            if isinstance(value, str)
                            else value
                        )

                rows.append(cleaned_row)

            return rows

    elif extension in ["xlsx", "xlsm"]:

        try:
            from openpyxl import load_workbook
        except ImportError:
            raise ImportError(
                "Excel support is unavailable. Run: "
                "python -m pip install openpyxl"
            )

        workbook = load_workbook(
            file_path,
            read_only=True,
            data_only=True
        )

        sheet = workbook.active

        values = sheet.iter_rows(
            values_only=True
        )

        headers = next(values, None)

        if not headers:
            workbook.close()

            raise ValueError(
                "The Excel file is empty."
            )

        headers = [
            str(header).strip().lower().replace(" ", "_")
            if header is not None
            else ""
            for header in headers
        ]

        rows = []

        for values_row in values:

            row = {}

            for index, value in enumerate(values_row):

                if index < len(headers) and headers[index]:

                    row[headers[index]] = (
                        str(value).strip()
                        if value is not None
                        else ""
                    )

            rows.append(row)

        workbook.close()

        return rows

    else:

        raise ValueError(
            "Supported formats are CSV and XLSX."
        )


# =====================================================
# 2. FIND VALUES USING ALTERNATIVE COLUMN NAMES
# =====================================================

def get_value(row, possible_names, default=""):

    for name in possible_names:

        value = row.get(name, "")

        if value is not None and str(value).strip() != "":
            return value

    return default


# =====================================================
# 3. CONVERT VALUES TO NUMBERS
# =====================================================

def convert_number(value, default):

    try:

        number = float(value)

        if number != number:
            return default

        return number

    except (ValueError, TypeError):

        return default


# =====================================================
# 4. PREPROCESS HISTORICAL TASK DATA
# =====================================================

def normalize_task_rows(raw_rows):

    cleaned_tasks = []

    for row in raw_rows:

        task_name = str(
            get_value(
                row,
                [
                    "task_name",
                    "task",
                    "title",
                    "activity",
                    "name"
                ]
            )
        ).strip()

        if not task_name:
            continue

        priority = str(
            get_value(
                row,
                ["priority"],
                "Medium"
            )
        ).strip().title()

        if priority not in ["High", "Medium", "Low"]:
            priority = "Medium"

        planned_days = convert_number(
            get_value(
                row,
                [
                    "planned_days",
                    "estimated_days",
                    "estimated_duration",
                    "planned_duration",
                    "duration"
                ],
                1
            ),
            1
        )

        actual_days = convert_number(
            get_value(
                row,
                [
                    "actual_days",
                    "days_taken",
                    "actual_duration",
                    "time_taken"
                ],
                0
            ),
            0
        )

        # Correct invalid duration values.
        planned_days = max(planned_days, 0.1)
        actual_days = max(actual_days, 0)

        deadline = str(
            get_value(
                row,
                ["deadline", "due_date", "date"],
                ""
            )
        ).strip()

        category = str(
            get_value(
                row,
                ["category", "type", "project"],
                "General"
            )
        ).strip()

        if not category:
            category = "General"

        # Determine the current task status.
        if actual_days > planned_days:
            status = "Delayed"

        elif actual_days > 0:
            status = "Completed"

        else:
            status = "Pending"

        cleaned_tasks.append({

            "task_name": task_name,

            "priority": priority,

            "planned_days": planned_days,

            "actual_days": actual_days,

            "deadline": deadline,

            "category": category,

            "status": status

        })

    return cleaned_tasks


# =====================================================
# 5. DETECT RECURRING DELAYS
# =====================================================

def detect_recurring_delays(tasks):

    category_counts = Counter()
    task_counts = Counter()

    for task in tasks:

        planned = float(
            task.get("planned_days", 0)
        )

        actual = float(
            task.get("actual_days", 0)
        )

        if actual > planned:

            category = task.get(
                "category",
                "General"
            )

            task_name = task.get(
                "task_name",
                "Unknown"
            )

            category_counts[category] += 1
            task_counts[task_name] += 1

    recurring_categories = [

        {
            "category": category,
            "delay_count": count
        }

        for category, count in category_counts.most_common()

        if count >= 2

    ]

    recurring_tasks = [

        {
            "task_name": task_name,
            "delay_count": count
        }

        for task_name, count in task_counts.most_common()

        if count >= 2

    ]

    return recurring_categories, recurring_tasks


# =====================================================
# 6. OPTIMIZE TASK SCHEDULE
# =====================================================

def optimize_schedule(tasks):

    priority_rank = {
        "High": 1,
        "Medium": 2,
        "Low": 3
    }

    pending_tasks = [

        task for task in tasks

        if task.get("status") != "Completed"

    ]

    optimized_tasks = sorted(

        pending_tasks,

        key=lambda task: (

            priority_rank.get(
                task.get("priority", "Medium"),
                2
            ),

            task.get("deadline") or "9999-12-31",

            float(task.get("planned_days", 1))

        )

    )

    return optimized_tasks


# =====================================================
# 7. GENERATE TIME MANAGEMENT SUGGESTIONS
# =====================================================

def generate_suggestions(
    tasks,
    delayed_tasks,
    recurring_categories,
    total_delay_days
):

    suggestions = []

    if not tasks:

        suggestions.append(
            "Add tasks or upload historical records "
            "to begin the analysis."
        )

        return suggestions

    if delayed_tasks:

        suggestions.append(
            f"{len(delayed_tasks)} task(s) took longer "
            "than planned. Review their estimates and "
            "dependencies."
        )

        suggestions.append(
            f"The recorded extra time is approximately "
            f"{total_delay_days:.1f} days. Consider adding "
            "a realistic time buffer to similar tasks."
        )

    else:

        suggestions.append(
            "No recorded task exceeded its planned duration. "
            "Continue tracking actual completion times."
        )

    if recurring_categories:

        category = recurring_categories[0]["category"]

        suggestions.append(
            f"The '{category}' category has repeated "
            "delays. Review its workload and estimates."
        )

    high_priority_pending = [

        task for task in tasks

        if task.get("priority") == "High"

        and task.get("status") != "Completed"

    ]

    if high_priority_pending:

        suggestions.append(
            f"Schedule the {len(high_priority_pending)} "
            "pending high-priority task(s) early."
        )

    pending_count = sum(

        1 for task in tasks

        if task.get("status") == "Pending"

    )

    if pending_count >= 3:

        suggestions.append(
            "Avoid starting too many tasks simultaneously. "
            "Finish or pause existing work before starting "
            "more tasks."
        )

    suggestions.append(
        "Split large tasks into smaller milestones and "
        "compare estimated duration with actual duration."
    )

    return suggestions


# =====================================================
# 8. ANALYZE ALL TASK RECORDS
# =====================================================

def analyze_tasks(tasks):

    total_tasks = len(tasks)

    delayed_tasks = [

        task for task in tasks

        if float(task.get("actual_days", 0))
        > float(task.get("planned_days", 0))

    ]

    completed_tasks = [

        task for task in tasks

        if task.get("status") == "Completed"

    ]

    pending_tasks = [

        task for task in tasks

        if task.get("status") == "Pending"

    ]

    total_planned_days = sum(

        float(task.get("planned_days", 0))

        for task in tasks

    )

    total_actual_days = sum(

        float(task.get("actual_days", 0))

        for task in tasks

    )

    total_delay_days = sum(

        max(

            0,

            float(task.get("actual_days", 0))
            - float(task.get("planned_days", 0))

        )

        for task in tasks

    )

    delay_percentage = (

        len(delayed_tasks) / total_tasks * 100

        if total_tasks else 0

    )

    duration_difference_percentage = (

        (total_actual_days - total_planned_days)
        / total_planned_days * 100

        if total_planned_days else 0

    )

    recurring_categories, recurring_tasks = (
        detect_recurring_delays(tasks)
    )

    optimized_schedule = optimize_schedule(tasks)

    suggestions = generate_suggestions(

        tasks,

        delayed_tasks,

        recurring_categories,

        total_delay_days

    )

    return {

        "total": total_tasks,

        "delayed_count": len(delayed_tasks),

        "completed_count": len(completed_tasks),

        "pending_count": len(pending_tasks),

        "delay_rate": round(delay_percentage, 1),

        "delay_days": round(total_delay_days, 1),

        "overrun": round(
            duration_difference_percentage,
            1
        ),

        "total_planned": round(
            total_planned_days,
            1
        ),

        "total_actual": round(
            total_actual_days,
            1
        ),

        "suggestions": suggestions,

        "scheduled": optimized_schedule,

        "recurring_categories": recurring_categories,

        "recurring_tasks": recurring_tasks

    }


# =====================================================
# 9. TEST THE ANALYSIS ENGINE
# =====================================================

if __name__ == "__main__":

    sample_data = [

        {
            "task_name": "Prepare Presentation",
            "priority": "High",
            "planned_days": 2,
            "actual_days": 4,
            "deadline": "2026-11-02",
            "category": "College"
        },

        {
            "task_name": "Prepare Presentation",
            "priority": "High",
            "planned_days": 2,
            "actual_days": 3,
            "deadline": "2026-11-03",
            "category": "College"
        },

        {
            "task_name": "Study Python",
            "priority": "Medium",
            "planned_days": 3,
            "actual_days": 0,
            "deadline": "2026-11-05",
            "category": "Study"
        }

    ]

    cleaned_data = normalize_task_rows(sample_data)

    results = analyze_tasks(cleaned_data)

    print("\n===== DELAY ANALYSIS RESULT =====")

    print("Total tasks:", results["total"])

    print(
        "Delayed tasks:",
        results["delayed_count"]
    )

    print(
        "Total extra days:",
        results["delay_days"]
    )

    print("\nRecurring delay categories:")

    print(results["recurring_categories"])

    print("\nOptimized schedule:")

    for number, task in enumerate(
        results["scheduled"],
        start=1
    ):

        print(
            number,
            task["task_name"],
            "- Priority:",
            task["priority"]
        )

    print("\nTime management suggestions:")

    for suggestion in results["suggestions"]:

        print("-", suggestion)
