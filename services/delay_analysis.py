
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
    content = file_stream.read()

    if isinstance(content, bytes):
        content = content.decode("utf-8-sig")

    if not content.strip():
        raise ValueError("The uploaded CSV file is empty.")

    reader = csv.DictReader(io.StringIO(content))

    if not reader.fieldnames:
        raise ValueError("The CSV must contain a header row.")

    reader.fieldnames = [
        name.strip() if name else ""
        for name in reader.fieldnames
    ]

    missing = [
        column for column in REQUIRED_COLUMNS
        if column not in reader.fieldnames
    ]

    if missing:
        raise ValueError(
            "Missing required columns: " + ", ".join(missing)
        )

    original_rows = list(reader)

    if not original_rows:
        raise ValueError("The CSV contains no records.")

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

    cleaned_rows = []
    invalid_rows = 0

    for row in unique_rows:
        name = (row.get("Task_Name") or "").strip()

        try:
            estimated = float(row["Estimated_Days"].strip())
            actual = float(row["Actual_Days"].strip())

            if not name or estimated <= 0 or actual < 0:
                raise ValueError

        except (ValueError, AttributeError):
            invalid_rows += 1
            continue

        cleaned = {
            column: (row.get(column) or "").strip()
            for column in reader.fieldnames
        }

        delay = round(max(0, actual - estimated), 2)

        cleaned["Task_Name"] = name
        cleaned["Priority"] = (
            cleaned.get("Priority", "").title() or "Medium"
        )
        cleaned["Estimated_Days"] = str(estimated)
        cleaned["Actual_Days"] = str(actual)
        cleaned["Delay_Days"] = str(delay)
        cleaned["Delay_Status"] = (
            "Delayed" if delay > 0 else "On Schedule"
        )

        cleaned_rows.append(cleaned)

    if not cleaned_rows:
        raise ValueError("No valid task records were found.")

    delayed = sum(
        row["Delay_Status"] == "Delayed"
        for row in cleaned_rows
    )

    delays = [
        float(row["Delay_Days"])
        for row in cleaned_rows
    ]

    categories = Counter()

    for row in cleaned_rows:
        if row["Delay_Status"] == "Delayed":
            category = row.get("Category", "").strip() or "Unspecified"
            categories[category] += 1

    output = io.StringIO()

    columns = list(reader.fieldnames)

    for column in ("Delay_Days", "Delay_Status"):
        if column not in columns:
            columns.append(column)

    writer = csv.DictWriter(
        output,
        fieldnames=columns,
        extrasaction="ignore",
    )

    writer.writeheader()
    writer.writerows(cleaned_rows)

    return {
        "file_type": "CSV task dataset",
        "original_count": len(original_rows),
        "duplicates_removed": len(original_rows) - len(unique_rows),
        "invalid_rows_removed": invalid_rows,
        "cleaned_count": len(cleaned_rows),
        "delayed_count": delayed,
        "on_schedule_count": len(cleaned_rows) - delayed,
        "delay_rate": round(delayed * 100 / len(cleaned_rows), 2),
        "average_delay": round(statistics.mean(delays), 2),
        "category_delays": dict(categories.most_common()),
        "cleaned_csv": output.getvalue(),
        "text_preview": "",
    }
