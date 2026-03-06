"""
logger.py — Structured failure event logger for REFLEX.

Writes JSON lines to a log file. Each entry captures the full context
of a failure so downstream analyzers can classify root cause.
"""

import json
import uuid
import datetime
import os
from pathlib import Path


SEVERITY_LEVELS = {"low", "medium", "high", "critical"}


def _default_log_path() -> str:
    path = Path.home() / ".reflex" / "failures.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


class FailureLogger:
    """
    Appends structured failure events to a JSONL log file.

    Each event has a unique ID, timestamp, agent metadata, task context,
    expected vs actual outcomes, severity, and an open-ended context dict.
    """

    def __init__(self, log_file: str | None = None):
        self.log_file = log_file or _default_log_path()
        # Ensure parent directory exists
        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)

    def log(
        self,
        agent_id: str,
        task: str,
        expected_outcome: str,
        actual_outcome: str,
        severity: str,
        context: dict | None = None,
        event_id: str | None = None,
    ) -> dict:
        """
        Log a single failure event.

        Returns the event dict that was written.
        """
        if severity not in SEVERITY_LEVELS:
            raise ValueError(f"severity must be one of {SEVERITY_LEVELS}, got: {severity!r}")

        event = {
            "event_id": event_id or f"EVT-{uuid.uuid4().hex[:8].upper()}",
            "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
            "agent_id": agent_id,
            "task": task,
            "expected_outcome": expected_outcome,
            "actual_outcome": actual_outcome,
            "severity": severity,
            "context": context or {},
        }

        with open(self.log_file, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")

        return event

    def read_all(self) -> list[dict]:
        """Return all logged events as a list."""
        if not os.path.exists(self.log_file):
            return []
        events = []
        with open(self.log_file, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        events.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
        return events

    def read_since(self, days: int) -> list[dict]:
        """Return events from the last N days."""
        cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=days)
        results = []
        for ev in self.read_all():
            try:
                ts = datetime.datetime.fromisoformat(ev["timestamp"].rstrip("Z"))
                if ts >= cutoff:
                    results.append(ev)
            except (KeyError, ValueError):
                pass
        return results
