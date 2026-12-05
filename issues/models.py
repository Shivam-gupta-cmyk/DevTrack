"""Domain OOP entities for DevTrack."""

from abc import ABC, abstractmethod
from datetime import datetime


def _validate_positive_int(value, field_name):
    """Ensure ``value`` is a positive integer (rejecting booleans)."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} must be a positive integer")


def _validate_non_empty_str(value, message):
    """Ensure ``value`` is a non-empty, non-whitespace string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(message)


class BaseEntity(ABC):
    """Abstract base class for all DevTrack domain entities."""

    @abstractmethod
    def validate(self):
        """Validate entity invariants or raise ValueError."""

    def to_dict(self):
        """Return a JSON-serializable dictionary of entity attributes."""
        return dict(self.__dict__)


class Reporter(BaseEntity):
    """An engineering team member who files issues."""

    def __init__(self, id, name, email, team):
        self.id = id
        self.name = name
        self.email = email
        self.team = team

    def validate(self):
        """Validate reporter fields."""
        _validate_positive_int(self.id, "id")
        _validate_non_empty_str(self.name, "Name cannot be empty")
        if not isinstance(self.email, str) or "@" not in self.email or not self.email.strip():
            raise ValueError("Invalid email")
        _validate_non_empty_str(self.team, "Team cannot be empty")


class Issue(BaseEntity):
    """A bug report or engineering task filed by a Reporter."""

    ALLOWED_STATUSES = ("open", "in_progress", "resolved", "closed")
    ALLOWED_PRIORITIES = ("low", "medium", "high", "critical")

    def __init__(self, id, title, description, status, priority, reporter_id, created_at=None):
        self.id = id
        self.title = title
        self.description = description
        self.status = status
        self.priority = priority
        self.reporter_id = reporter_id
        self.created_at = created_at if created_at is not None else str(datetime.now())

    def validate(self):
        """Validate issue fields against allowed types and enum values."""
        _validate_positive_int(self.id, "id")
        _validate_non_empty_str(self.title, "Title cannot be empty")
        if not isinstance(self.description, str):
            raise ValueError("Description must be a string")
        if self.status not in self.ALLOWED_STATUSES:
            allowed = ", ".join(self.ALLOWED_STATUSES)
            raise ValueError(f"Invalid status. Must be one of: {allowed}")
        if self.priority not in self.ALLOWED_PRIORITIES:
            allowed = ", ".join(self.ALLOWED_PRIORITIES)
            raise ValueError(f"Invalid priority. Must be one of: {allowed}")
        _validate_positive_int(self.reporter_id, "reporter_id")

    def describe(self):
        """Return a human-readable summary of the issue."""
        return f"{self.title} [{self.priority}]"


class CriticalIssue(Issue):
    """High-urgency issue overriding describe() with an urgent banner."""

    def describe(self):
        return f"[URGENT] {self.title} — needs immediate attention"


class LowPriorityIssue(Issue):
    """Low-urgency issue overriding describe() with a deferred note."""

    def describe(self):
        return f"{self.title} — low priority, handle when free"
