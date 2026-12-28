
import csv
import io
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader

from csv_analyzer import analyze_csv


SUPPORTED_EXTENSIONS = {
    ".csv", ".xlsx", ".pdf", ".txt", ".json"
}


def decode_text(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(
            "The file is not valid UTF-8 text. "
            "Save it as UTF-8 and try again."
        )


def basic_text_analysis(text, file_type):
    words = re.findall(r"\b[\w'-]+\b", text.lower())
    word_counts = Counter(words)

    return {
        "file_type": file_type,
        "original_count": len(words),
        "duplicates_removed": 0,
        "invalid_rows_removed": 0,
        "cleaned_count": len(words),
        "delayed_count": 0,
        "on_schedule_count": 0,
        "delay_rate": 0,
        "average_delay": 0,
        "category_delays": {},
        "cleaned_csv": "",
        "text_preview": text[:5000],
        "word_count": len(words),
        "unique_words": len(word_counts),
        "top_words": word_counts.most_common(10),
    }


def analyze_excel(data):
    try:
        workbook = load_workbook(
            io.BytesIO(data),
            read_only=True,
            data_only=True,
        )

        worksheet = workbook.active
        rows = list(worksheet.values)
        workbook.close()

    except Exception as error:
        raise ValueError(f"Could not read the Excel file: {error}")

    if not rows or not rows[0]:
        raise ValueError("The Excel worksheet is empty.")

    headers = [
        str(value).strip() if value is not None else ""
        for value in rows[0]
    ]

    if not any(headers):
        raise ValueError("The Excel file has no column headers.")

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=headers)
    writer.writeheader()

    for values in rows[1:]:
        record = {}

        for index, header in enumerate(headers):
            if not header:
                continue

            value = values[index] if index < len(values) else None
            record[header] = "" if value is None else str(value)

        if any(value.strip() for value in record.values()):
            writer.writerow(record)

    csv_result = analyze_csv(io.BytesIO(output.getvalue().encode("utf-8-sig")))
    csv_result["file_type"] = "Excel task dataset (.xlsx)"
    return csv_result


def analyze_json(data):
    try:
        content = json.loads(decode_text(data))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON file: {error}")

    if isinstance(content, dict):
        records = content.get("tasks", content.get("data", content))
    else:
        records = content

    if isinstance(records, list) and records and all(
        isinstance(item, dict) for item in records
    ):
        keys = list(dict.fromkeys(
            key for item in records for key in item
        ))

        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=keys)
        writer.writeheader()
        writer.writerows(records)

        try:
            result = analyze_csv(
                io.BytesIO(output.getvalue().encode("utf-8-sig"))
            )
            result["file_type"] = "JSON task dataset"
            return result
        except ValueError:
            pass

    pretty = json.dumps(content, indent=2, ensure_ascii=False)
    result = basic_text_analysis(pretty, "JSON document")
    result["json_records"] = (
        len(records) if isinstance(records, list) else 1
    )
    return result


def analyze_pdf(data):
    try:
        reader = PdfReader(io.BytesIO(data))

        if reader.is_encrypted:
            raise ValueError(
                "This PDF is password-protected. "
                "Please upload an unlocked PDF."
            )

        pages = []

        for page in reader.pages:
            pages.append(page.extract_text() or "")

        text = "\n".join(pages)

    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"Could not read the PDF: {error}")

    if not text.strip():
        raise ValueError(
            "No selectable text was found. "
            "Scanned PDFs need OCR, which is not enabled."
        )

    result = basic_text_analysis(text, "PDF document")
    result["page_count"] = len(reader.pages)
    return result


def analyze_uploaded_file(filename, data):
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Unsupported file type. Upload CSV, XLSX, PDF, TXT, or JSON."
        )

    if not data:
        raise ValueError("The uploaded file is empty.")

    if extension == ".csv":
        return analyze_csv(io.BytesIO(data))

    if extension == ".xlsx":
        return analyze_excel(data)

    if extension == ".json":
        return analyze_json(data)

    if extension == ".pdf":
        return analyze_pdf(data)

    if extension == ".txt":
        text = decode_text(data)

        if not text.strip():
            raise ValueError("The text file is empty.")

        return basic_text_analysis(text, "Text document")
