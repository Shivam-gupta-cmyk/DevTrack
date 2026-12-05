"""API views for DevTrack reporters and issues."""

import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from issues.models import CriticalIssue, Issue, LowPriorityIssue, Reporter
from issues.storage import (
    find_by_id,
    get_issues_file,
    get_reporters_file,
    load_records,
    save_records,
)


def _error(message, status=400):
    """Return a consistent JSON error response."""
    return JsonResponse({"error": message}, status=status)


def _parse_json_body(request):
    """Decode a JSON object request body, raising ValueError on invalid input."""
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid JSON payload") from exc
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    return data


def _require_fields(data, required_fields):
    """Raise ValueError if any required field is missing from ``data``."""
    missing = [field for field in required_fields if field not in data]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")


def _parse_int_param(raw_value, param_name):
    """Parse an integer query parameter or raise ValueError."""
    try:
        return int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {param_name} parameter; must be an integer") from exc


def _create_issue_instance(data):
    """Instantiate the appropriate Issue subclass based on priority."""
    kwargs = {
        "id": data["id"],
        "title": data["title"],
        "description": data["description"],
        "status": data["status"],
        "priority": data["priority"],
        "reporter_id": data["reporter_id"],
        "created_at": data.get("created_at"),
    }
    priority = data["priority"]
    if priority == "critical":
        return CriticalIssue(**kwargs)
    if priority == "low":
        return LowPriorityIssue(**kwargs)
    return Issue(**kwargs)


@csrf_exempt
def reporters_view(request):
    """Handle GET and POST requests for /api/reporters/."""
    reporters_file = get_reporters_file()

    if request.method == "POST":
        try:
            data = _parse_json_body(request)
            _require_fields(data, ("id", "name", "email", "team"))
            reporter = Reporter(
                id=data["id"],
                name=data["name"],
                email=data["email"],
                team=data["team"],
            )
            reporter.validate()
        except ValueError as exc:
            return _error(str(exc), status=400)

        reporters = load_records(reporters_file)
        if find_by_id(reporters, reporter.id) is not None:
            return _error("Reporter with this ID already exists", status=400)

        record = reporter.to_dict()
        reporters.append(record)
        save_records(reporters_file, reporters)
        return JsonResponse(record, status=201)

    if request.method == "GET":
        reporters = load_records(reporters_file)
        raw_id = request.GET.get("id")
        if raw_id is not None:
            try:
                reporter_id = _parse_int_param(raw_id, "id")
            except ValueError as exc:
                return _error(str(exc), status=400)
            reporter = find_by_id(reporters, reporter_id)
            if reporter is None:
                return _error("Reporter not found", status=404)
            return JsonResponse(reporter, status=200)

        return JsonResponse(reporters, safe=False, status=200)

    return _error("Method not allowed", status=405)


@csrf_exempt
def issues_view(request):
    """Handle GET and POST requests for /api/issues/."""
    issues_file = get_issues_file()

    if request.method == "POST":
        try:
            data = _parse_json_body(request)
            _require_fields(data, ("id", "title", "description", "status", "priority", "reporter_id"))
            issue = _create_issue_instance(data)
            issue.validate()
        except ValueError as exc:
            return _error(str(exc), status=400)

        reporters = load_records(get_reporters_file())
        if find_by_id(reporters, issue.reporter_id) is None:
            return _error("Reporter not found", status=404)

        issues = load_records(issues_file)
        if find_by_id(issues, issue.id) is not None:
            return _error("Issue with this ID already exists", status=400)

        record = issue.to_dict()
        issues.append(record)
        save_records(issues_file, issues)

        response_data = dict(record)
        response_data["message"] = issue.describe()
        return JsonResponse(response_data, status=201)

    if request.method == "GET":
        issues = load_records(issues_file)
        raw_id = request.GET.get("id")
        if raw_id is not None:
            try:
                issue_id = _parse_int_param(raw_id, "id")
            except ValueError as exc:
                return _error(str(exc), status=400)
            issue = find_by_id(issues, issue_id)
            if issue is None:
                return _error("Issue not found", status=404)
            return JsonResponse(issue, status=200)

        status_filter = request.GET.get("status")
        if status_filter is not None:
            if status_filter not in Issue.ALLOWED_STATUSES:
                allowed = ", ".join(Issue.ALLOWED_STATUSES)
                return _error(f"Invalid status. Must be one of: {allowed}", status=400)
            filtered = [item for item in issues if item.get("status") == status_filter]
            return JsonResponse(filtered, safe=False, status=200)

        return JsonResponse(issues, safe=False, status=200)

    return _error("Method not allowed", status=405)
