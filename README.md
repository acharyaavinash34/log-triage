# log-triage

A small Python command-line tool that answers the first questions a support engineer asks during an incident:

- How many errors are there, and which services are they coming from?
- What are the most common failures, and when was each first seen?
- Was there a spike, and when did it start?

It reads plain-text logs or JSON-lines logs, groups similar errors together (so `HTTP 500` and `HTTP 502` count as one pattern), and flags time windows where errors jump well above normal.

I built this to automate the first few minutes of log triage I do manually in tools like Datadog, Splunk and Kibana.

## Example

```
$ python -m log_triage sample_logs/app.log

Records analyzed: 418
By level: INFO=275, ERROR=103, WARN=40

Errors by service:
  export-worker          51
  webhook-dispatcher     26
  auth-service           14
  payments-api           12

Top 5 errors:
    51x  [export-worker] Message moved to dead-letter queue: schema validation failed  (first seen 09:03:26)
    15x  [webhook-dispatcher] Webhook delivery failed: HTTP <n> from customer endpoint  (first seen 09:01:30)
    14x  [auth-service] Token validation failed: expired JWT  (first seen 09:02:40)
    12x  [payments-api] Timeout calling bank gateway after 30s  (first seen 09:12:23)
    11x  [webhook-dispatcher] Webhook delivery failed: HTTP <n> invalid signature  (first seen 09:00:37)

Error spikes (5-minute windows):
  2026-11-20 10:00  20 errors (average 5.7)
  2026-11-20 10:05  22 errors (average 5.7)
```

Reading this like an incident: the export worker is pushing messages to the dead-letter queue, it is the top error overall, and it spiked between 10:00 and 10:10. That is where to start investigating.

## Usage

Requires Python 3.10 or later. No extra packages are needed to run it.

```bash
# Summarize a log file
python -m log_triage sample_logs/app.log

# Focus on one service
python -m log_triage sample_logs/app.log --service webhook-dispatcher

# JSON-lines logs work too
python -m log_triage sample_logs/app.jsonl

# Machine-readable output (for scripts or dashboards)
python -m log_triage sample_logs/app.log --json

# Change the spike window or how many top errors to show
python -m log_triage sample_logs/app.log --window 10 --top 3
```

## Supported log formats

**Plain text**

```
2026-11-20T09:00:37Z ERROR [webhook-dispatcher] Webhook delivery failed: HTTP 401 invalid signature request_id=req-64810
```

**JSON lines**

```json
{"timestamp": "2026-11-20T09:00:37Z", "level": "ERROR", "service": "webhook-dispatcher", "message": "Webhook delivery failed: HTTP 401 invalid signature", "request_id": "req-64810"}
```

Lines that can't be read are skipped instead of stopping the run, because real log files are often messy.

## How it works

| File | What it does |
| --- | --- |
| `log_triage/parser.py` | Reads each line into a common record (time, level, service, message, request ID). Uses a regular expression for text logs and `json` for JSON lines. |
| `log_triage/analyzer.py` | Counts errors by service, groups similar messages by replacing numbers and IDs with placeholders, and finds spikes. |
| `log_triage/cli.py` | The command-line interface (`argparse`) and the printed report. |

**Spike detection:** errors are counted in clock-aligned windows (5 minutes by default). A window is flagged when it has at least 2.5 times the average number of errors per window.

## Run with Docker

```bash
# Build the image
docker build -t log-triage .

# Analyze the bundled sample log
docker run --rm log-triage

# Analyze your own log file (mount the folder that contains it)
docker run --rm -v "$PWD/logs:/logs" log-triage /logs/app.log --top 3
```

## Running the tests

```bash
pip install pytest
python -m pytest
```

Tests also run automatically on every push through GitHub Actions (`.github/workflows/tests.yml`), on Python 3.9, 3.11 and 3.12.

## Ideas for next steps

- Read logs directly from an API (for example, a Datadog or Elasticsearch query) instead of a file
- Compare two time ranges ("before the deploy" vs "after the deploy")
- Send a Slack alert when a spike is detected

The sample logs in `sample_logs/` are generated test data, not real customer data.

## License

MIT
