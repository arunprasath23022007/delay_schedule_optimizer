import csv
import random
from pathlib import Path
from datetime import date, timedelta

random.seed(42)

BASE_DIR = Path(**file**).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"
OUTPUT_FILE = DATASET_DIR / "tasks_dataset.csv"

DATASET_DIR.mkdir(parents=True, exist_ok=True)

COLUMNS = [
"Task_ID", "Task_Name", "Category", "Priority",
"Start_Date", "Due_Date", "Actual_Completion_Date",
"Estimated_Days", "Actual_Days", "Workload", "Team_Size"
]

TASKS = {
"Academic": [
"Prepare FDS Report",
"Complete AI Assignment",
"Prepare Technical Presentation",
"Revise Lab Record",
"Submit Project Documentation"
],
"Software Development": [
"Build Login Page",
"Fix Dashboard Layout",
"Implement Task CRUD",
"Test Database Integration",
"Develop Analytics Module"
],
"Documentation": [
"Write Abstract",
"Prepare Literature Survey",
"Format Project Report",
"Update References",
"Create User Manual"
],
"Testing": [
"Run Functional Tests",
"Fix Validation Errors",
"Test CSV Upload",
"Verify Prediction Results",
"Check Responsive Design"
],
"Research": [
"Review Research Papers",
"Analyze Dataset",
"Compare Algorithms",
"Summarize Findings",
"Prepare Evaluation Metrics"
]
}

rows = []
base_date = date(2025, 1, 1)

for number in range(1, 301):
category = random.choice(list(TASKS.keys()))
task_name = random.choice(TASKS[category])
priority = random.choice(["Low", "Medium", "High"])

```
estimated_days = random.randint(1, 12)
workload = random.randint(1, 10)
team_size = random.randint(1, 6)

delay_probability = 0.12

if category in ("Documentation", "Testing"):
    delay_probability += 0.16

if priority == "High":
    delay_probability += 0.05

if workload >= 8:
    delay_probability += 0.18

if team_size == 1:
    delay_probability += 0.08

delay_probability = min(delay_probability, 0.85)

extra_days = (
    random.randint(1, 5)
    if random.random() < delay_probability
    else 0
)

actual_days = estimated_days + extra_days

start = base_date + timedelta(days=random.randint(0, 620))
due = start + timedelta(days=estimated_days)
completion = start + timedelta(days=actual_days)

if random.random() < 0.025:
    priority = ""

workload_value = (
    "" if random.random() < 0.02 else workload
)

actual_days_value = (
    "" if random.random() < 0.015 else actual_days
)

rows.append({
    "Task_ID": f"TASK-{number:03d}",
    "Task_Name": task_name,
    "Category": category,
    "Priority": priority,
    "Start_Date": start.isoformat(),
    "Due_Date": due.isoformat(),
    "Actual_Completion_Date": completion.isoformat(),
    "Estimated_Days": estimated_days,
    "Actual_Days": actual_days_value,
    "Workload": workload_value,
    "Team_Size": team_size
})


# Add three duplicate records for testing data cleaning.

for index in (9, 34, 79):
rows.append(rows[index].copy())

with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as file:
writer = csv.DictWriter(file, fieldnames=COLUMNS)
writer.writeheader()
writer.writerows(rows)

print("=" * 50)
print("SCHEDULEIQ - DATASET CREATED")
print("=" * 50)
print("Total records:", len(rows))
print("Columns:", len(COLUMNS))
print("Saved to:", OUTPUT_FILE)
print("Dataset generation completed successfully!")
