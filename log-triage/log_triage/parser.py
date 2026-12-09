"""Read log files into a common record format.

Supports two common formats:
  1. Plain text:  2026-11-20T09:00:37Z ERROR [service] message request_id=req-123
  2. JSON lines:  {"timestamp": "...", "level": "ERROR", "service": "...", "message": "..."}
"""

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Iterator, Optional

# Regex for the plain-text format. Named groups make the fields easy to read.
TEXT_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\s+"
    r"(?P<level>[A-Z]+)\s+"
    r"\[(?P<service>[^\]]+)\]\s+"
    r"(?P<message>.*?)"
    r"(?:\s+request_id=(?P<request_id>\S+))?$"
)


@dataclass
class LogRecord:
    timestamp: datetime
    level: str
    service: str
    message: str
    request_id: Optional[str] = None


def _parse_time(value: str) -> datetime:
    # Python's fromisoformat does not accept a trailing "Z" on older versions.
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def parse_line(line: str) -> Optional[LogRecord]:
    """Parse one log line. Returns None if the line is blank or unreadable."""
    line = line.strip()
    if not line:
        return None

    # JSON lines start with "{".
    if line.startswith("{"):
        try:
            data = json.loads(line)
            return LogRecord(
                timestamp=_parse_time(data["timestamp"]),
                level=data.get("level", "INFO").upper(),
                service=data.get("service", "unknown"),
                message=data.get("message", ""),
                request_id=data.get("request_id"),
            )
        except (json.JSONDecodeError, KeyError, ValueError):
            return None

    match = TEXT_PATTERN.match(line)
    if not match:
        return None
    try:
        timestamp = _parse_time(match["timestamp"])
    except ValueError:
        return None
    return LogRecord(
        timestamp=timestamp,
        level=match["level"],
        service=match["service"],
        message=match["message"],
        request_id=match["request_id"],
    )


def read_logs(path: str) -> Iterator[LogRecord]:
    """Yield every readable record in a file, skipping lines that don't parse."""
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            record = parse_line(line)
            if record is not None:
                yield record
