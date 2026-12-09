"""Summarize parsed log records the way a support engineer triages an incident:

  * How many errors and warnings, and in which services?
  * What are the most common error messages?
  * Was there a spike, and when did it start?
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Iterable, List, Tuple

from .parser import LogRecord

# Numbers and IDs make otherwise identical errors look different
# (e.g. "timeout after 30s" vs "timeout after 31s"). We replace them with
# placeholders so similar errors are grouped together.
_NUMBER = re.compile(r"\b\d+\b")
_HEX_ID = re.compile(r"\b[0-9a-f]{8,}\b", re.IGNORECASE)


def normalize_message(message: str) -> str:
    message = _HEX_ID.sub("<id>", message)
    return _NUMBER.sub("<n>", message)


@dataclass
class Spike:
    start: datetime
    errors: int
    baseline: float


@dataclass
class Report:
    total: int = 0
    levels: Counter = field(default_factory=Counter)
    errors_by_service: Counter = field(default_factory=Counter)
    top_errors: List[Tuple[str, int]] = field(default_factory=list)
    spikes: List[Spike] = field(default_factory=list)
    first_seen: Dict[str, datetime] = field(default_factory=dict)


def analyze(
    records: Iterable[LogRecord],
    window_minutes: int = 5,
    spike_factor: float = 2.5,
    top_n: int = 5,
) -> Report:
    """Build a triage report.

    A time window counts as a spike when its error count is at least
    `spike_factor` (default 2.5) times the average error count of all windows.
    """
    report = Report()
    error_messages: Counter = Counter()
    errors_per_window: Dict[datetime, int] = defaultdict(int)

    for rec in records:
        report.total += 1
        report.levels[rec.level] += 1
        if rec.level == "ERROR":
            key = f"[{rec.service}] {normalize_message(rec.message)}"
            error_messages[key] += 1
            report.errors_by_service[rec.service] += 1
            report.first_seen.setdefault(key, rec.timestamp)

            # Which clock-aligned window does this error fall into?
            # e.g. with 5-minute windows, 10:03:41 belongs to the 10:00 window.
            ts = rec.timestamp
            bucket = ts.replace(second=0, microsecond=0,
                                minute=ts.minute - ts.minute % window_minutes)
            errors_per_window[bucket] += 1

    report.top_errors = error_messages.most_common(top_n)

    if errors_per_window:
        average = sum(errors_per_window.values()) / len(errors_per_window)
        for bucket in sorted(errors_per_window):
            count = errors_per_window[bucket]
            if count >= spike_factor * average and count > 1:
                report.spikes.append(Spike(start=bucket, errors=count, baseline=average))

    return report
