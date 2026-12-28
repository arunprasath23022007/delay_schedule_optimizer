
import csv
import io
import statistics
from collections import Counter


REQUIRED_COLUMNS = [
    "Task_Name",
    "Priority",
    "Estimated_Days",
    "Actual_Days",
]


def analyze_csv(file_stream):
    if hasattr(file_stream, "read"):
        content = file_stream.read()
    else:
        content = file_stream

    if isinstance(content, bytes):
        content = content.decode("utf-8-sig")

    if not content.strip():
        raise ValueError("The uploaded CSV file is empty.")

    reader = csv.DictReader(io.StringIO(content))

    if not reader.fieldnames:
        raise ValueError("The CSV file must contain a header row.")

    reader.fieldnames = [
        name.strip() if name else ""
        for name in reader.fieldnames
    ]

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in reader.fieldnames
    ]

    if missing_columns:
        raise ValueError(
            "Your CSV is missing required columns: "
            + ", ".join(missing_columns)
        )

    original_rows = list(reader)

    if not original_rows:
        raise ValueError("The CSV contains no task records.")

    missing_counts = Counter()

    for row in original_rows:
        for column in reader.fieldnames:
            value = row.get(column)

            if value is None or not value.strip():
                missing_counts[column] += 1

    unique_rows = []
    seen = set()

    for row in original_rows:
        key = tuple(
            (row.get(column) or "").strip()
            for column in reader.fieldnames
        )

        if key not in seen:
            seen.add(key)
            unique_rows.append(row)

    duplicates_removed = len(original_rows) - len(unique_rows)

    cleaned_rows = []
    invalid_rows_removed = 0

    for row in unique_rows:
        task_name = (row.get("Task_Name") or "").strip()

        if not task_name:
            invalid_rows_removed += 1
            continue

        try:
            estimated = float(row["Estimated_Days"].strip())
            actual = float(row["Actual_Days"].strip())

            if estimated <= 0 or actual < 0:
                raise ValueError

        except (ValueError, AttributeError):
            invalid_rows_removed += 1
            continue

        cleaned = {
            column: (row.get(column) or "").strip()
            for column in reader.fieldnames
        }

        cleaned["Task_Name"] = task_name
        cleaned["Priority"] = (
            cleaned.get("Priority", "").title() or "Medium"
        )
        cleaned["Estimated_Days"] = str(estimated)
        cleaned["Actual_Days"] = str(actual)

        delay_days = max(0, actual - estimated)

        cleaned["Delay_Days"] = str(round(delay_days, 2))
        cleaned["Delay_Status"] = (
            "Delayed" if delay_days > 0 else "On Schedule"
        )

        cleaned_rows.append(cleaned)

    if not cleaned_rows:
        raise ValueError(
            "No valid task records remain. Check "
            "Estimated_Days and Actual_Days in your CSV."
        )

    delayed = sum(
        row["Delay_Status"] == "Delayed"
        for row in cleaned_rows
    )

    on_schedule = len(cleaned_rows) - delayed

    delay_values = [
        float(row["Delay_Days"])
        for row in cleaned_rows
    ]

    average_delay = statistics.mean(delay_values)

    category_counts = Counter()

    for row in cleaned_rows:
        category = row.get("Category", "").strip() or "Unspecified"

        if row["Delay_Status"] == "Delayed":
            category_counts[category] += 1

    output = io.StringIO()

    output_columns = list(reader.fieldnames)

    for column in ("Delay_Days", "Delay_Status"):
        if column not in output_columns:
            output_columns.append(column)

    writer = csv.DictWriter(
        output,
        fieldnames=output_columns,
        extrasaction="ignore",
    )

    writer.writeheader()
    writer.writerows(cleaned_rows)

    return {
        "original_count": len(original_rows),
        "duplicates_removed": duplicates_removed,
        "invalid_rows_removed": invalid_rows_removed,
        "cleaned_count": len(cleaned_rows),
        "missing_counts": dict(missing_counts),
        "delayed_count": delayed,
        "on_schedule_count": on_schedule,
        "delay_rate": round(
            delayed * 100 / len(cleaned_rows), 2
        ),
        "average_delay": round(average_delay, 2),
        "category_delays": dict(category_counts.most_common()),
        "cleaned_csv": output.getvalue(),
    }
