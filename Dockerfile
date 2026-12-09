FROM python:3.12-slim

WORKDIR /app
COPY log_triage/ log_triage/
COPY sample_logs/ sample_logs/

# No third-party packages are needed to run the tool.
ENTRYPOINT ["python", "-m", "log_triage"]
CMD ["sample_logs/app.log"]
