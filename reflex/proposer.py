"""
proposer.py — Behavioral improvement proposal generator for REFLEX.

Takes analyzed failure events (with root_cause, remediation_hint, etc.)
and uses Claude to synthesize actionable rule proposals with structured diffs
that can be applied to agent config files (SOUL.md, AGENTS.md, TOOLS.md).
"""

import json
import os
import uuid
import datetime
from typing import Any

SYSTEM_PROMPT = """\
You are REFLEX-PROPOSER, a component of the REFLEX reflexive self-improvement system.
Your job is to synthesize AI agent failure analyses into concrete, actionable behavioral improvement proposals.

A "proposal" is a specific rule or behavioral change that — if adopted — would prevent or mitigate the analyzed class of failures.

Respond ONLY with a valid JSON object matching this schema exactly:
{
  "proposed_rule": "<The exact rule text to be added/modified in the agent's configuration>",
  "rationale": "<Why this rule addresses the root cause — 2-3 sentences>",
  "affected_component": "<SOUL | AGENTS | TOOLS>",
  "confidence_score": <float 0.0–1.0>,
  "implementation_hint": "<How to apply this — e.g., append to SOUL.md § Hard Rules, or update tool wrapper>",
  "example_before": "<Optional: what the agent would do wrong without this rule>",
  "example_after": "<Optional: what the agent does correctly with this rule>"
}
"""


class ImprovementProposer:
    """
    Generates structured behavioral improvement proposals from failure analyses.

    Uses the Anthropic Claude API for high-quality proposals.
    Falls back to a template-based generator for offline / demo use.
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
                pass

    def propose(self, analysis_result: dict) -> dict:
        """
        Generate a single improvement proposal from one analyzed failure.

        Returns a full proposal dict including a generated proposal_id.
        """
        if self._client:
            raw = self._propose_with_llm(analysis_result)
        else:
            raw = self._propose_template(analysis_result)

        # Enrich with metadata
        raw["proposal_id"] = f"PROP-{uuid.uuid4().hex[:6].upper()}"
        raw["created_at"] = datetime.datetime.utcnow().isoformat() + "Z"
        raw["status"] = "pending"
        raw["source_event_ids"] = [analysis_result.get("event_id", "unknown")]
        raw["root_cause"] = analysis_result.get("analysis", {}).get("root_cause", "unknown")
        return raw

    def propose_from_batch(self, analyzed_events: list[dict]) -> list[dict]:
        """
        Synthesize proposals from a batch of analyzed failures.

        Groups by root_cause and generates one proposal per category
        (addressing the pattern rather than individual events).
        """
        # Group by root cause
        by_root_cause: dict[str, list[dict]] = {}
        for ev in analyzed_events:
            rc = ev.get("analysis", {}).get("root_cause", "unknown")
            by_root_cause.setdefault(rc, []).append(ev)

        proposals = []
        for root_cause, events in by_root_cause.items():
            # Use the highest-severity event as the representative
            rep = sorted(
                events,
                key=lambda e: {"critical": 4, "high": 3, "medium": 2, "low": 1}.get(e.get("severity", "low"), 0),
                reverse=True,
            )[0]

            # Inject count context
            rep_with_count = dict(rep)
            rep_with_count.setdefault("analysis", {})
            rep_with_count["analysis"]["occurrence_count"] = len(events)

            proposal = self.propose(rep_with_count)
            proposal["source_event_ids"] = [e.get("event_id", "?") for e in events]
            proposals.append(proposal)

        return proposals

    def _propose_with_llm(self, analysis_result: dict) -> dict:
        ev = analysis_result
        analysis = ev.get("analysis", {})

        prompt = f"""Failure analysis summary:

Agent: {ev.get('agent_id', 'unknown')}
Task: {ev.get('task', '')}
Expected: {ev.get('expected_outcome', '')}
Actual: {ev.get('actual_outcome', '')}
Severity: {ev.get('severity', 'unknown')}
Root cause: {analysis.get('root_cause', 'unknown')} (confidence: {analysis.get('confidence', '?')})
Explanation: {analysis.get('explanation', '')}
Remediation hint: {analysis.get('remediation_hint', '')}
Occurrence count: {analysis.get('occurrence_count', 1)}

Generate a concrete behavioral improvement proposal that would prevent this class of failure."""

        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=768,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )
            text = response.content[0].text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text)
        except Exception as exc:
            result = self._propose_template(analysis_result)
            result["llm_error"] = str(exc)
            return result

    def _propose_template(self, analysis_result: dict) -> dict:
        """Template-based proposals for offline/demo mode."""
        analysis = analysis_result.get("analysis", {})
        root_cause = analysis.get("root_cause", "reasoning_error")
        agent_id = analysis_result.get("agent_id", "agent")

        templates = {
            "reasoning_error": {
                "proposed_rule": "Before executing any multi-step task, explicitly enumerate assumptions and verify each one before proceeding.",
                "rationale": "Reasoning errors often stem from unverified assumptions early in a task chain. Explicit enumeration forces the agent to surface and validate its logic before acting.",
                "affected_component": "SOUL",
                "confidence_score": 0.82,
                "implementation_hint": "Append to SOUL.md § Operating Philosophy: 'On complex tasks, list your top 3 assumptions before acting.'",
                "example_before": "Agent assumes config file exists and proceeds to read it, crashing when it doesn't.",
                "example_after": "Agent checks file existence first, handles missing file gracefully.",
            },
            "knowledge_gap": {
                "proposed_rule": "When encountering an unfamiliar domain, API, or technology, perform a targeted web search before attempting to use it.",
                "rationale": "Acting on stale or absent knowledge is preventable with a quick lookup. The cost of a search is always less than the cost of a failure.",
                "affected_component": "AGENTS",
                "confidence_score": 0.88,
                "implementation_hint": "Add to AGENTS.md: 'If confidence < 0.7 on domain knowledge, run web_search before proceeding.'",
                "example_before": "Agent attempts to use deprecated API endpoint from memory.",
                "example_after": "Agent searches for current API docs before making the call.",
            },
            "tool_failure": {
                "proposed_rule": "All external tool/API calls must implement retry logic with exponential backoff (max 3 retries) and graceful degradation on final failure.",
                "rationale": "Tool failures are often transient. Retry logic handles them silently; graceful degradation ensures the agent communicates clearly when it cannot proceed.",
                "affected_component": "TOOLS",
                "confidence_score": 0.91,
                "implementation_hint": "Wrap all tool calls in try/except with retry. On final failure, log the error and report to user rather than silently failing.",
                "example_before": "API call fails once, agent crashes the entire task.",
                "example_after": "Agent retries 3x with backoff, then reports 'Tool unavailable, here's what I can do instead.'",
            },
            "instruction_ambiguity": {
                "proposed_rule": "When task instructions contain ambiguous terms or could be interpreted multiple ways, ask one clarifying question before executing.",
                "rationale": "Ambiguity propagates through task execution. One upfront clarification question is vastly cheaper than a complete redo.",
                "affected_component": "SOUL",
                "confidence_score": 0.85,
                "implementation_hint": "Add to SOUL.md § Operating Philosophy: 'If instructions have >1 reasonable interpretation, surface the ambiguity before executing.'",
                "example_before": "'Write a summary' — agent writes 500 words when user wanted 3 bullets.",
                "example_after": "Agent asks 'How long? Bullet points or prose?' before writing.",
            },
            "context_loss": {
                "proposed_rule": "On tasks spanning more than 3 turns or 5 minutes, proactively write key state to SESSION-STATE.md before proceeding to the next step.",
                "rationale": "Context windows compact. Agents that externalize state to files are resilient to compaction; agents that rely on in-context memory are not.",
                "affected_component": "SOUL",
                "confidence_score": 0.93,
                "implementation_hint": "Append to SOUL.md § WAL Protocol flush thresholds. Trigger write at task step boundaries, not just context % thresholds.",
                "example_before": "Agent forgets what file it was editing mid-task after a long reasoning chain.",
                "example_after": "Agent writes 'currently editing: X, step 3/5' to state file at each step.",
            },
            "overconfidence": {
                "proposed_rule": "For any decision with irreversible consequences or confidence < 0.8, present the plan to the user for confirmation before executing.",
                "rationale": "Overconfidence failures are the most costly because they're often irreversible. A brief confirmation gate prevents catastrophic unforced errors.",
                "affected_component": "SOUL",
                "confidence_score": 0.89,
                "implementation_hint": "Add to SOUL.md § Hard Rules: 'Before irreversible actions (delete, send, publish, config change) where confidence < 0.8, confirm with user.'",
                "example_before": "Agent deletes files it 'thinks' are temporary without checking.",
                "example_after": "Agent lists files to be deleted and says 'Confirm?' before proceeding.",
            },
        }

        return templates.get(root_cause, templates["reasoning_error"])
