
import csv
from pathlib import Path
from datetime import datetime
from collections import Counter
import statistics

# Project directory
BASE_DIR = Path(__file__).resolve().parent

# Input and output CSV files
INPUT_FILE = BASE_DIR / "dataset" / "tasks_dataset.csv"
OUTPUT_FILE = BASE_DIR / "dataset" / "preprocessed_tasks.csv"

REQUIRED_COLUMNS = [
    "Task_ID",
    "Task_Name",
    "Category",
    "Priority",
    "Start_Date",
    "Due_Date",
    "Actual_Completion_Date",
    "Estimated_Days",
    "Actual_Days",
    "Workload",
    "Team_Size"
]


def read_dataset():
    """Load CSV records using Python's built-in csv module."""

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Dataset not found: {INPUT_FILE}\n"
            "Place tasks_dataset.csv inside the dataset folder."
        )

    with INPUT_FILE.open(
        "r",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("The CSV file has no header row.")

        missing_columns = [
            column
            for column in REQUIRED_COLUMNS
            if column not in reader.fieldnames
        ]

        if missing_columns:
            raise ValueError(
                "Missing required columns: "
                + ", ".join(missing_columns)
            )

        records = list(reader)

    return records


def parse_number(value):
    """Convert a value to a number, or return None if invalid."""

    try:
        if value is None or value.strip() == "":
            return None

        return float(value)
    except (ValueError, AttributeError):
        return None


def parse_date(value):
    """Validate an ISO-format date."""

    try:
        if not value or not value.strip():
            return None

        return datetime.strptime(
            value.strip(),
            "%Y-%m-%d"
        ).date()
    except ValueError:
        return None


def preprocess_dataset():
    print("=" * 60)
    print("SCHEDULEIQ - CSV DATA PREPROCESSING")
    print("=" * 60)

    records = read_dataset()

    print("\n1. ORIGINAL DATASET")
    print("-" * 40)
    print("Original records:", len(records))
    print("Original columns:", len(REQUIRED_COLUMNS))

    # Count missing values
    missing_counts = Counter()

    for row in records:
        for column in REQUIRED_COLUMNS:
            if not row.get(column, "").strip():
                missing_counts[column] += 1

    print("\n2. MISSING VALUES")
    print("-" * 40)

    for column in REQUIRED_COLUMNS:
        print(f"{column}: {missing_counts[column]}")

    # Remove exact duplicate records
    unique_records = []
    seen_records = set()

    for row in records:
        record_key = tuple(
            (row.get(column) or "").strip()
            for column in REQUIRED_COLUMNS
        )

        if record_key not in seen_records:
            seen_records.add(record_key)
            unique_records.append(row)

    duplicate_count = len(records) - len(unique_records)

    print("\n3. DUPLICATE REMOVAL")
    print("-" * 40)
    print("Duplicate records removed:", duplicate_count)

    # Prepare numeric values for imputation
    numeric_columns = [
        "Estimated_Days",
        "Actual_Days",
        "Workload",
        "Team_Size"
    ]

    numeric_values = {
        column: [
            parse_number(row.get(column, ""))
            for row in unique_records
        ]
        for column in numeric_columns
    }

    # Calculate medians from valid, domain-appropriate values.
    valid_values = {}

    for column, values in numeric_values.items():
        cleaned_values = []

        for value in values:
            if value is None:
                continue

            if column in ("Estimated_Days", "Team_Size") and value <= 0:
                continue

            if column in ("Actual_Days", "Workload") and value < 0:
                continue

            cleaned_values.append(value)

        valid_values[column] = cleaned_values

    medians = {}

    for column, values in valid_values.items():
        if values:
            medians[column] = statistics.median(values)
        else:
            medians[column] = None

    cleaned_records = []

    for row in unique_records:
        cleaned = {
            column: (row.get(column) or "").strip()
            for column in REQUIRED_COLUMNS
        }

        # Clean required text fields.
        if not all(
            cleaned[column]
            for column in ("Task_ID", "Task_Name", "Category")
        ):
            continue

        # Normalize priority values.
        priority = cleaned["Priority"].title()

        if priority not in ("High", "Medium", "Low"):
            priority = "Medium"

        cleaned["Priority"] = priority

        # Clean and impute numeric values.
        numbers = {}

        valid_row = True

        for column in numeric_columns:
            value = parse_number(cleaned[column])

            invalid = (
                value is None
                or (
                    column in ("Estimated_Days", "Team_Size")
                    and value <= 0
                )
                or (
                    column in ("Actual_Days", "Workload")
                    and value < 0
                )
            )

            if invalid:
                value = medians[column]

            if value is None:
                valid_row = False
                break

            # Duration and team size must be whole numbers.
            if column in ("Estimated_Days", "Actual_Days", "Team_Size"):
                value = int(round(value))

            numbers[column] = value
            cleaned[column] = str(value)

        if not valid_row:
            continue

        if numbers["Estimated_Days"] <= 0 or numbers["Team_Size"] <= 0:
            continue

        # Validate date formats.
        for column in (
            "Start_Date",
            "Due_Date",
            "Actual_Completion_Date"
        ):
            parsed = parse_date(cleaned[column])

            if parsed is None:
                cleaned[column] = ""
            else:
                cleaned[column] = parsed.isoformat()

        # Create delay features from task durations.
        delay_days = max(
            0,
            numbers["Actual_Days"] - numbers["Estimated_Days"]
        )

        delay_rate = (
            delay_days / numbers["Estimated_Days"]
        ) * 100

        cleaned["Delay_Days"] = str(delay_days)
        cleaned["Delay_Status"] = (
            "Delayed" if delay_days > 0 else "On Schedule"
        )
        cleaned["Delay_Rate"] = f"{delay_rate:.2f}"

        completion_date = parse_date(
            cleaned["Actual_Completion_Date"]
        )

        cleaned["Completion_Month"] = (
            str(completion_date.month)
            if completion_date
            else ""
        )

        cleaned_records.append(cleaned)

    # Save processed dataset.
    output_columns = REQUIRED_COLUMNS + [
        "Delay_Days",
        "Delay_Status",
        "Delay_Rate",
        "Completion_Month"
    ]

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=output_columns
        )

        writer.writeheader()
        writer.writerows(cleaned_records)

    # Display summary.
    delayed_count = sum(
        row["Delay_Status"] == "Delayed"
        for row in cleaned_records
    )

    on_schedule_count = (
        len(cleaned_records) - delayed_count
    )

    average_delay = (
        sum(
            float(row["Delay_Days"])
            for row in cleaned_records
        ) / len(cleaned_records)
        if cleaned_records
        else 0
    )

    print("\n4. PREPROCESSING SUMMARY")
    print("-" * 40)
    print("Original records:", len(records))
    print("Duplicates removed:", duplicate_count)
    print("Records after cleaning:", len(cleaned_records))
    print("Delayed tasks:", delayed_count)
    print("On-schedule tasks:", on_schedule_count)
    print("Average delay days:", round(average_delay, 2))

    print("\n5. OUTPUT")
    print("-" * 40)
    print("Saved cleaned CSV to:")
    print(OUTPUT_FILE)
    print("\nPreprocessing completed successfully!")


if __name__ == "__main__":
    try:
        preprocess_dataset()
    except (FileNotFoundError, ValueError, OSError) as error:
        print("\nERROR:", error)