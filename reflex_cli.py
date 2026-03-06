#!/usr/bin/env python3
"""
reflex_cli.py — REFLEX command-line interface.

Usage:
  reflex log --agent veya --task "X" --expected "Y" --actual "Z" --severity high
  reflex analyze --days 7
  reflex propose
  reflex review
  reflex apply --id PROP-001
  reflex status
"""

import json
import os
import sys
from pathlib import Path

import click

# ─── Default paths ────────────────────────────────────────────────────────────

DEFAULT_LOG_FILE       = str(Path.home() / ".reflex" / "failures.jsonl")
DEFAULT_PROPOSALS_FILE = str(Path.home() / ".reflex" / "proposals.json")
DEFAULT_BASE_DIR       = os.environ.get("REFLEX_BASE_DIR", str(Path.home() / ".openclaw" / "workspace"))


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _get_logger(log_file):
    from reflex.logger import FailureLogger
    return FailureLogger(log_file=log_file)


def _get_analyzer():
    from reflex.analyzer import RootCauseAnalyzer
    return RootCauseAnalyzer()


def _get_proposer():
    from reflex.proposer import ImprovementProposer
    return ImprovementProposer()


def _get_approver(proposals_file):
    from reflex.approver import ProposalApprover
    return ProposalApprover(proposals_file=proposals_file)


def _get_patcher(base_dir, dry_run=False):
    from reflex.patcher import Patcher
    return Patcher(base_dir=base_dir, dry_run=dry_run)


def _severity_color(severity: str) -> str:
    return {"critical": "red", "high": "yellow", "medium": "cyan", "low": "white"}.get(severity, "white")


def _status_color(status: str) -> str:
    return {"pending": "yellow", "approved": "green", "rejected": "red", "applied": "bright_green"}.get(status, "white")


# ─── CLI root ─────────────────────────────────────────────────────────────────

@click.group()
@click.version_option("0.1.0", prog_name="reflex")
def cli():
    """
    REFLEX — Reflexive Self-Improvement System for AI Agents.

    Log failures → analyze root causes → propose improvements → apply approved changes.
    """
    pass


# ─── reflex log ───────────────────────────────────────────────────────────────

@cli.command("log")
@click.option("--agent",    "-a", required=True,  help="Agent identifier (e.g. veya)")
@click.option("--task",     "-t", required=True,  help="Task description")
@click.option("--expected", "-e", required=True,  help="Expected outcome")
@click.option("--actual",   "-z", required=True,  help="Actual outcome (what went wrong)")
@click.option("--severity", "-s", required=True,
              type=click.Choice(["low", "medium", "high", "critical"]),
              help="Failure severity")
@click.option("--context",  "-c", default="{}",   help="Extra context as JSON string")
@click.option("--log-file", default=DEFAULT_LOG_FILE, help="Path to failures.jsonl")
def log_failure(agent, task, expected, actual, severity, context, log_file):
    """Log a failure event to the REFLEX failure store."""
    try:
        ctx = json.loads(context)
    except json.JSONDecodeError:
        click.secho(f"Error: --context must be valid JSON. Got: {context!r}", fg="red")
        sys.exit(1)

    logger = _get_logger(log_file)
    event = logger.log(
        agent_id=agent,
        task=task,
        expected_outcome=expected,
        actual_outcome=actual,
        severity=severity,
        context=ctx,
    )

    color = _severity_color(severity)
    click.echo("")
    click.secho(f"  ✓ Failure logged", fg="green", bold=True)
    click.secho(f"  ID:       {event['event_id']}", fg="white")
    click.secho(f"  Agent:    {agent}", fg="white")
    click.secho(f"  Severity: ", fg="white", nl=False)
    click.secho(severity.upper(), fg=color, bold=True)
    click.secho(f"  Task:     {task}", fg="white")
    click.secho(f"  File:     {log_file}", fg="bright_black")
    click.echo("")


# ─── reflex analyze ───────────────────────────────────────────────────────────

@cli.command("analyze")
@click.option("--days",     "-d", default=7, help="Analyze failures from last N days")
@click.option("--log-file", default=DEFAULT_LOG_FILE, help="Path to failures.jsonl")
@click.option("--output",   "-o", default=None, help="Save analysis JSON to file")
def analyze(days, log_file, output):
    """Analyze recent failures and classify root causes."""
    logger = _get_logger(log_file)
    events = logger.read_since(days=days)

    if not events:
        click.secho(f"\n  No failures found in the last {days} days.\n", fg="yellow")
        return

    click.echo("")
    click.secho(f"  Analyzing {len(events)} failure(s) from the last {days} days...", fg="cyan")
    click.echo("")

    analyzer = _get_analyzer()
    results = analyzer.analyze_batch(events)
    stats = analyzer.summary_stats(results)

    # Print table
    click.secho(f"  {'EVENT ID':<20} {'SEVERITY':<10} {'ROOT CAUSE':<25} {'CONF':>6}", bold=True)
    click.secho(f"  {'─'*20} {'─'*10} {'─'*25} {'─'*6}")
    for r in results:
        a = r.get("analysis", {})
        rc = a.get("root_cause", "unknown")
        conf = f"{a.get('confidence', 0):.0%}"
        sev_color = _severity_color(r.get("severity", "low"))
        click.secho(f"  {r.get('event_id','?'):<20} ", nl=False)
        click.secho(f"{r.get('severity','?'):<10}", fg=sev_color, nl=False)
        click.secho(f" {rc:<25} {conf:>6}")

    click.echo("")
    click.secho("  Root Cause Distribution:", bold=True)
    for rc, info in stats["distribution"].items():
        bar = "█" * int(info["pct"] / 5)
        click.secho(f"  {rc:<30} {bar:<20} {info['count']} ({info['pct']}%)")

    click.echo("")

    if output:
        with open(output, "w") as fh:
            json.dump(results, fh, indent=2)
        click.secho(f"  Analysis saved to: {output}\n", fg="bright_black")

    # Store analysis results for `propose` command
    analysis_cache = str(Path.home() / ".reflex" / "last_analysis.json")
    Path(analysis_cache).parent.mkdir(parents=True, exist_ok=True)
    with open(analysis_cache, "w") as fh:
        json.dump(results, fh, indent=2)
    click.secho(f"  Run `reflex propose` to generate improvement proposals.\n", fg="bright_black")


# ─── reflex propose ───────────────────────────────────────────────────────────

@cli.command("propose")
@click.option("--from-file", default=None, help="Analysis JSON file (default: last analysis)")
@click.option("--proposals-file", default=DEFAULT_PROPOSALS_FILE)
def propose(from_file, proposals_file):
    """Generate behavioral improvement proposals from the latest analysis."""
    analysis_cache = from_file or str(Path.home() / ".reflex" / "last_analysis.json")

    if not os.path.exists(analysis_cache):
        click.secho("\n  No analysis found. Run `reflex analyze` first.\n", fg="yellow")
        sys.exit(1)

    with open(analysis_cache) as fh:
        analyzed_events = json.load(fh)

    proposer = _get_proposer()
    click.echo("")
    click.secho(f"  Generating proposals from {len(analyzed_events)} analyzed failure(s)...", fg="cyan")
    proposals = proposer.propose_from_batch(analyzed_events)

    approver = _get_approver(proposals_file)
    added = approver.add_many(proposals)

    click.echo("")
    click.secho(f"  Generated {len(proposals)} proposal(s), {added} new:", bold=True)
    click.echo("")
    for p in proposals:
        click.secho(f"  [{p['proposal_id']}] ", fg="yellow", bold=True, nl=False)
        click.secho(f"{p['root_cause']} → {p['affected_component']}", fg="white")
        click.secho(f"  Rule: {p['proposed_rule'][:90]}{'…' if len(p['proposed_rule']) > 90 else ''}", fg="bright_black")
        click.secho(f"  Confidence: {p.get('confidence_score', '?')}", fg="bright_black")
        click.echo("")

    click.secho(f"  Run `reflex review` to review proposals, then `reflex apply --id PROP-XXX` to apply.\n", fg="bright_black")


# ─── reflex review ────────────────────────────────────────────────────────────

@cli.command("review")
@click.option("--status", default="pending", type=click.Choice(["pending", "approved", "rejected", "applied", "all"]))
@click.option("--proposals-file", default=DEFAULT_PROPOSALS_FILE)
def review(status, proposals_file):
    """Show improvement proposals and their status."""
    approver = _get_approver(proposals_file)

    if status == "all":
        proposals = approver.list_all()
    elif status == "pending":
        proposals = approver.list_pending()
    elif status == "approved":
        proposals = approver.list_approved()
    else:
        proposals = [p for p in approver.list_all() if p.get("status") == status]

    if not proposals:
        click.secho(f"\n  No {status} proposals found.\n", fg="yellow")
        return

    click.echo("")
    click.secho(f"  {'─'*70}", fg="bright_black")

    for p in proposals:
        status_color = _status_color(p.get("status", "pending"))
        click.secho(f"  ID:         ", nl=False, bold=True)
        click.secho(f"{p['proposal_id']}", fg="yellow")
        click.secho(f"  Status:     ", nl=False, bold=True)
        click.secho(f"{p.get('status','?').upper()}", fg=status_color, bold=True)
        click.secho(f"  Component:  {p.get('affected_component', '?')}", bold=True)
        click.secho(f"  Root cause: {p.get('root_cause', '?')}")
        click.secho(f"  Confidence: {p.get('confidence_score', '?')}")
        click.echo("")
        click.secho(f"  PROPOSED RULE:", bold=True)
        click.secho(f"  {p.get('proposed_rule', '')}")
        click.echo("")
        click.secho(f"  RATIONALE:", bold=True)
        click.secho(f"  {p.get('rationale', '')}", fg="bright_black")
        if p.get("implementation_hint"):
            click.echo("")
            click.secho(f"  IMPLEMENTATION HINT:", bold=True)
            click.secho(f"  {p['implementation_hint']}", fg="bright_black")
        click.secho(f"  {'─'*70}", fg="bright_black")
        click.echo("")


# ─── reflex apply ─────────────────────────────────────────────────────────────

@cli.command("apply")
@click.option("--id",            "proposal_id", required=True, help="Proposal ID to apply (e.g. PROP-001)")
@click.option("--base-dir",      default=DEFAULT_BASE_DIR,     help="Directory containing config files")
@click.option("--proposals-file", default=DEFAULT_PROPOSALS_FILE)
@click.option("--dry-run",       is_flag=True, default=False,  help="Show changes without writing")
def apply_proposal(proposal_id, base_dir, proposals_file, dry_run):
    """Apply an approved proposal to the target config file."""
    approver = _get_approver(proposals_file)
    proposal = approver.get(proposal_id)

    if not proposal:
        click.secho(f"\n  Error: Proposal {proposal_id!r} not found.\n", fg="red")
        sys.exit(1)

    if proposal.get("status") == "applied":
        click.secho(f"\n  Proposal {proposal_id} has already been applied.\n", fg="yellow")
        return

    if proposal.get("status") == "rejected":
        click.secho(f"\n  Error: Proposal {proposal_id} was rejected and cannot be applied.\n", fg="red")
        sys.exit(1)

    if proposal.get("status") == "pending":
        if not dry_run:
            click.secho(f"\n  ⚠ Proposal {proposal_id} is still pending. Approve it first with:", fg="yellow")
            click.secho(f"  (Edit {proposals_file} and set status to 'approved', or use --dry-run to preview.)\n")
            sys.exit(1)

    patcher = _get_patcher(base_dir=base_dir, dry_run=dry_run)
    result = patcher.apply(proposal)

    click.echo("")
    if result["success"]:
        if dry_run:
            click.secho(f"  [DRY RUN] {proposal_id}", fg="cyan", bold=True)
            click.secho(f"  {result['message']}\n", fg="cyan")
        else:
            click.secho(f"  ✓ Applied {proposal_id}", fg="green", bold=True)
            click.secho(f"  File:   {result.get('file_path','?')}")
            click.secho(f"  Backup: {result.get('backup_path','?')}", fg="bright_black")
            click.echo("")
            click.secho(f"  Rule applied:", bold=True)
            click.secho(f"  {result.get('rule_applied','')}", fg="white")
            approver.mark_applied(proposal_id)
    else:
        click.secho(f"  ✗ Failed to apply {proposal_id}: {result['message']}", fg="red")
        sys.exit(1)
    click.echo("")


# ─── reflex status ────────────────────────────────────────────────────────────

@cli.command("status")
@click.option("--log-file",       default=DEFAULT_LOG_FILE)
@click.option("--proposals-file", default=DEFAULT_PROPOSALS_FILE)
def status(log_file, proposals_file):
    """Show REFLEX system status summary."""
    logger = _get_logger(log_file)
    approver = _get_approver(proposals_file)

    all_events = logger.read_all()
    recent_7d = logger.read_since(7)
    all_proposals = approver.list_all()
    pending = approver.list_pending()
    approved = approver.list_approved()
    applied = [p for p in all_proposals if p.get("status") == "applied"]

    click.echo("")
    click.secho("  ╔══════════════════════════════════════╗", fg="cyan")
    click.secho("  ║       REFLEX SYSTEM STATUS           ║", fg="cyan", bold=True)
    click.secho("  ╚══════════════════════════════════════╝", fg="cyan")
    click.echo("")
    click.secho(f"  Failure Log:  {log_file}", fg="bright_black")
    click.secho(f"  Proposals:    {proposals_file}", fg="bright_black")
    click.echo("")
    click.secho(f"  {'Total failures logged:':<30} {len(all_events)}")
    click.secho(f"  {'Failures (last 7 days):':<30} {len(recent_7d)}")
    click.echo("")
    click.secho(f"  {'Proposals pending:':<30} ", nl=False)
    click.secho(f"{len(pending)}", fg="yellow" if pending else "white")
    click.secho(f"  {'Proposals approved:':<30} ", nl=False)
    click.secho(f"{len(approved)}", fg="green" if approved else "white")
    click.secho(f"  {'Proposals applied:':<30} ", nl=False)
    click.secho(f"{len(applied)}", fg="bright_green" if applied else "white")
    click.echo("")


# ─── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()
