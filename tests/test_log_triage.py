from datetime import datetime, timedelta, timezone

from log_triage.analyzer import analyze, normalize_message
from log_triage.parser import LogRecord, parse_line


def test_parse_text_line():
    rec = parse_line(
        "2026-11-20T09:00:37Z ERROR [webhook-dispatcher] Webhook delivery failed: HTTP 401 request_id=req-1"
    )
    assert rec.level == "ERROR"
    assert rec.service == "webhook-dispatcher"
    assert rec.message == "Webhook delivery failed: HTTP 401"
    assert rec.request_id == "req-1"


def test_parse_json_line():
    rec = parse_line(
        '{"timestamp": "2026-11-20T09:00:37Z", "level": "warn", "service": "auth-service", "message": "MFA timeout"}'
    )
    assert rec.level == "WARN"
    assert rec.service == "auth-service"


def test_bad_lines_are_skipped():
    assert parse_line("") is None
    assert parse_line("not a log line") is None
    assert parse_line("{broken json") is None


def test_normalize_groups_similar_errors():
    assert normalize_message("Timeout after 30 seconds") == normalize_message("Timeout after 45 seconds")
    assert normalize_message("HTTP 500 on order 12345") == "HTTP <n> on order <n>"


def test_spike_detection():
    start = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)
    records = []
    # One error every 5 minutes for an hour (the baseline)...
    for i in range(12):
        records.append(LogRecord(start + timedelta(minutes=5 * i), "ERROR", "api", "boom"))
    # ...then a burst of 20 errors in the 10:00 window.
    for i in range(20):
        records.append(LogRecord(start + timedelta(minutes=60, seconds=i), "ERROR", "api", "boom"))

    report = analyze(sorted(records, key=lambda r: r.timestamp), window_minutes=5)
    assert len(report.spikes) == 1
    assert report.spikes[0].start == start + timedelta(minutes=60)
    assert report.errors_by_service["api"] == 32
