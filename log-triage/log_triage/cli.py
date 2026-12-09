"""Command-line entry point.

Example:
    python -m log_triage sample_logs/app.log
    python -m log_triage sample_logs/app.log --service export-worker --json
"""

import argparse
import json
import sys

from .analyzer import analyze
from .parser import read_logs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="log_triage",
        description="Summarize errors, top failure patterns and spikes in a log file.",
    )
    parser.add_argument("logfile", help="Path to a .log (text) or .jsonl (JSON lines) file")
    parser.add_argument("--service", help="Only analyze records from this service")
    parser.add_argument("--window", type=int, default=5, help="Spike window in minutes (default 5)")
    parser.add_argument("--top", type=int, default=5, help="How many top errors to show (default 5)")
    parser.add_argument("--json", action="store_true", help="Print the report as JSON")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    try:
        records = list(read_logs(args.logfile))
    except FileNotFoundError:
        print(f"File not found: {args.logfile}", file=sys.stderr)
        return 1

    if args.service:
        records = [r for r in records if r.service == args.service]

    report = analyze(records, window_minutes=args.window, top_n=args.top)

    if args.json:
        print(json.dumps({
            "total_records": report.total,
            "levels": dict(report.levels),
            "errors_by_service": dict(report.errors_by_service),
            "top_errors": [{"error": e, "count": c} for e, c in report.top_errors],
            "spikes": [
                {"window_start": s.start.isoformat(), "errors": s.errors,
                 "average_per_window": round(s.baseline, 1)}
                for s in report.spikes
            ],
        }, indent=2))
        return 0

    print(f"Records analyzed: {report.total}")
    print("By level: " + ", ".join(f"{k}={v}" for k, v in report.levels.most_common()))

    print("\nErrors by service:")
    for service, count in report.errors_by_service.most_common():
        print(f"  {service:<22} {count}")

    print(f"\nTop {len(report.top_errors)} errors:")
    for error, count in report.top_errors:
        first = report.first_seen[error].strftime("%H:%M:%S")
        print(f"  {count:>4}x  {error}  (first seen {first})")

    if report.spikes:
        print(f"\nError spikes ({args.window}-minute windows):")
        for spike in report.spikes:
            print(f"  {spike.start:%Y-%m-%d %H:%M}  {spike.errors} errors "
                  f"(average {spike.baseline:.1f})")
    else:
        print("\nNo error spikes detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
