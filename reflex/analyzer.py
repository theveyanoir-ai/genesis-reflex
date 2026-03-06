"""
analyzer.py — LLM-powered root cause classifier for REFLEX.

Sends failure events to Claude (Anthropic API) and classifies them
into one of six root cause categories. Returns structured analysis
with confidence scores and remediation hints.
"""

import json
import os
from typing import Any

ROOT_CAUSE_CATEGORIES = {
    "reasoning_error":        "The agent made a logical or inferential mistake.",
    "knowledge_gap":          "The agent lacked necessary domain knowledge.",
    "tool_failure":           "An external tool or API call failed or returned bad data.",
    "instruction_ambiguity":  "The task instructions were unclear or contradictory.",
    "context_loss":           "The agent lost track of prior context mid-task.",
    "overconfidence":         "The agent acted on low-confidence information without verification.",
}

SYSTEM_PROMPT = """\
You are REFLEX-ANALYZER, a component of the REFLEX reflexive self-improvement system.
Your job is to classify AI agent failures by root cause and recommend targeted improvements.

Respond ONLY with a valid JSON object matching this schema exactly:
{
  "root_cause": "<one of the six categories>",
  "confidence": <float 0.0–1.0>,
  "explanation": "<1-2 sentences explaining why this category fits>",
  "remediation_hint": "<concrete, actionable suggestion for the agent to avoid this failure>",
  "affected_component": "<SOUL | AGENTS | TOOLS>"
}

Root cause categories:
- reasoning_error: logical or inferential mistake
- knowledge_gap: missing domain knowledge
- tool_failure: external tool/API returned bad data or errored
- instruction_ambiguity: unclear or contradictory instructions
- context_loss: agent lost track of prior conversation/task context
- overconfidence: acted on low-confidence info without verification
"""


class RootCauseAnalyzer:
    """
    Classifies failure events using the Anthropic Claude API.

    Falls back to a heuristic classifier if ANTHROPIC_API_KEY is not set
    or if the API call fails (useful for offline testing / demo mode).
    """

    def __init__(self, api_key: str | None = None, model: str = "claude-3-5-haiku-20241022"):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.model = model
        self._client: Any = None

        if self.api_key:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                pass  # Will fall back to heuristic

    def analyze(self, event: dict) -> dict:
        """
        Analyze a single failure event.

        Returns a dict with: root_cause, confidence, explanation,
        remediation_hint, affected_component.
        """
        if self._client:
            return self._analyze_with_llm(event)
        return self._analyze_heuristic(event)

    def analyze_batch(self, events: list[dict]) -> list[dict]:
        """Analyze a list of failure events and return augmented results."""
        results = []
        for ev in events:
            analysis = self.analyze(ev)
            results.append({**ev, "analysis": analysis})
        return results

    def _analyze_with_llm(self, event: dict) -> dict:
        prompt = f"""Failure event to classify:

Agent ID: {event.get('agent_id', 'unknown')}
Task: {event.get('task', '')}
Expected outcome: {event.get('expected_outcome', '')}
Actual outcome: {event.get('actual_outcome', '')}
Severity: {event.get('severity', '')}
Context: {json.dumps(event.get('context', {}), indent=2)}

Classify this failure and return the JSON object."""

        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=512,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )
            text = response.content[0].text.strip()
            # Strip markdown code fences if present
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text)
        except Exception as exc:
            # Graceful fallback — don't crash the whole pipeline
            result = self._analyze_heuristic(event)
            result["llm_error"] = str(exc)
            return result

    def _analyze_heuristic(self, event: dict) -> dict:
        """
        Simple keyword-based heuristic when LLM is unavailable.
        Good enough for demo / CI environments without API keys.
        """
        actual = (event.get("actual_outcome") or "").lower()
        task = (event.get("task") or "").lower()
        ctx = json.dumps(event.get("context", {})).lower()
        combined = actual + " " + task + " " + ctx

        if any(w in combined for w in ["api error", "timeout", "connection", "tool", "failed to call", "500", "503"]):
            root_cause = "tool_failure"
            affected = "TOOLS"
        elif any(w in combined for w in ["ambiguous", "unclear", "contradict", "didn't understand"]):
            root_cause = "instruction_ambiguity"
            affected = "AGENTS"
        elif any(w in combined for w in ["forgot", "context", "previous", "lost track", "compacted"]):
            root_cause = "context_loss"
            affected = "SOUL"
        elif any(w in combined for w in ["confident", "assumed", "without verify", "hallucin"]):
            root_cause = "overconfidence"
            affected = "SOUL"
        elif any(w in combined for w in ["knowledge", "don't know", "unfamiliar", "never seen"]):
            root_cause = "knowledge_gap"
            affected = "AGENTS"
        else:
            root_cause = "reasoning_error"
            affected = "SOUL"

        return {
            "root_cause": root_cause,
            "confidence": 0.65,
            "explanation": f"Heuristic classification based on keywords in failure description.",
            "remediation_hint": ROOT_CAUSE_CATEGORIES[root_cause],
            "affected_component": affected,
        }

    def summary_stats(self, analyzed_events: list[dict]) -> dict:
        """Aggregate root cause distribution from a batch of analyzed events."""
        counts: dict[str, int] = {}
        for ev in analyzed_events:
            rc = ev.get("analysis", {}).get("root_cause", "unknown")
            counts[rc] = counts.get(rc, 0) + 1
        total = sum(counts.values()) or 1
        return {
            "total": total,
            "distribution": {k: {"count": v, "pct": round(v / total * 100, 1)} for k, v in sorted(counts.items(), key=lambda x: -x[1])},
        }
