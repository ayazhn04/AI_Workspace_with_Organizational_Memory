"""Infer concrete dates from natural language snippets."""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional


WEEKDAY_MAP = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

WEEKDAY_PATTERN = re.compile(
    r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)\b",
    re.IGNORECASE,
)
ISO_DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


def _next_occurrence(today: date, weekday_name: str) -> Optional[date]:
    key = weekday_name.strip().lower()
    target = WEEKDAY_MAP.get(key)
    if target is None:
        return None
    delta = (target - today.weekday()) % 7
    if delta == 0:
        delta = 7
    return today + timedelta(days=delta)


def infer_due_date(text: str, today: Optional[date] = None) -> Optional[date]:
    """Infer a due date from free text, preferring explicit ISO then relative weekday words."""
    if not text or not isinstance(text, str):
        return None
    today = today or date.today()
    lower = text.lower()

    match = ISO_DATE_PATTERN.search(lower)
    if match:
        try:
            return date.fromisoformat(match.group(1))
        except ValueError:
            pass

    if re.search(r"\btoday\b", lower):
        return today
    if re.search(r"\btomorrow\b", lower):
        return today + timedelta(days=1)

    weekday_match = WEEKDAY_PATTERN.search(lower)
    if weekday_match:
        return _next_occurrence(today, weekday_match.group(1))

    return None
