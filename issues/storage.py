"""JSON file persistence helpers for reporters and issues."""

import json
from pathlib import Path

from django.conf import settings


def get_reporters_file():
    """Return the configured path to reporters.json."""
    return Path(settings.REPORTERS_FILE)


def get_issues_file():
    """Return the configured path to issues.json."""
    return Path(settings.ISSUES_FILE)


def load_records(file_path):
    """Load a list of JSON records from ``file_path``, returning [] if missing/empty."""
    path = Path(file_path)
    if not path.exists():
        return []
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        return []
    return json.loads(content)


def save_records(file_path, records):
    """Write ``records`` as formatted JSON to ``file_path``."""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def find_by_id(records, record_id):
    """Return the first record matching ``record_id``, or None."""
    for record in records:
        if record.get("id") == record_id:
            return record
    return None
