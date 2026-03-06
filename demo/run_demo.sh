#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
#  REFLEX Demo — End-to-end walkthrough
#  Run from the project root: bash demo/run_demo.sh
# ─────────────────────────────────────────────────────────────────────────────

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

# Use local temp dirs so the demo doesn't pollute ~/.reflex
DEMO_DIR="$SCRIPT_DIR/output"
mkdir -p "$DEMO_DIR"

LOG_FILE="$DEMO_DIR/failures.jsonl"
PROPOSALS_FILE="$DEMO_DIR/proposals.json"

# Seed with sample data
cp "$SCRIPT_DIR/sample_failures.jsonl" "$LOG_FILE"
cp "$SCRIPT_DIR/sample_proposals.json" "$PROPOSALS_FILE"

RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
BOLD='\033[1m'
RESET='\033[0m'

banner() {
  echo ""
  echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}"
  echo -e "${BOLD}  $1${RESET}"
  echo -e "${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}"
  echo ""
}

step() {
  echo -e "${YELLOW}▶ $1${RESET}"
}

pause() {
  echo ""
  read -p "  Press ENTER to continue..." || true
  echo ""
}

# ─── Intro ────────────────────────────────────────────────────────────────────
clear
banner "REFLEX — Reflexive Self-Improvement Demo"
echo -e "  ${BOLD}What you're about to see:${RESET}"
echo "  1. Log a new failure event"
echo "  2. Analyze recent failures (last 30 days)"
echo "  3. Generate improvement proposals"
echo "  4. Review pending proposals"
echo "  5. Apply an approved proposal (dry run)"
echo ""
echo -e "  Using demo data from: ${CYAN}$SCRIPT_DIR${RESET}"
pause

# ─── Step 1: Log a new failure ────────────────────────────────────────────────
banner "STEP 1 — Log a Failure"
step "Logging a new failure event for agent 'veya-noir'..."
echo ""

python3 reflex_cli.py log \
  --agent veya-noir \
  --task "Retrieve Jason's calendar for next week" \
  --expected "Structured list of all events with times and locations" \
  --actual "Google Calendar API returned 401 Unauthorized — OAuth token expired, no refresh attempted" \
  --severity high \
  --context '{"tool": "gog", "error": "401 Unauthorized", "token_age_days": 92}' \
  --log-file "$LOG_FILE"

pause

# ─── Step 2: Analyze ─────────────────────────────────────────────────────────
banner "STEP 2 — Analyze Failures"
step "Analyzing failures from the last 30 days..."
echo ""

python3 reflex_cli.py analyze \
  --days 30 \
  --log-file "$LOG_FILE" \
  --output "$DEMO_DIR/last_analysis.json"

pause

# ─── Step 3: Propose ─────────────────────────────────────────────────────────
banner "STEP 3 — Generate Improvement Proposals"
step "Generating proposals from analysis..."
echo ""

python3 reflex_cli.py propose \
  --from-file "$DEMO_DIR/last_analysis.json" \
  --proposals-file "$PROPOSALS_FILE"

pause

# ─── Step 4: Review ──────────────────────────────────────────────────────────
banner "STEP 4 — Review Proposals"
step "Showing all pending proposals..."
echo ""

python3 reflex_cli.py review \
  --status pending \
  --proposals-file "$PROPOSALS_FILE"

pause

# ─── Step 5: Apply (dry run) ─────────────────────────────────────────────────
banner "STEP 5 — Apply an Approved Proposal (DRY RUN)"
step "Applying PROP-3A9F1C (tool_failure → TOOLS) in dry-run mode..."
echo ""

python3 reflex_cli.py apply \
  --id PROP-3A9F1C \
  --proposals-file "$PROPOSALS_FILE" \
  --base-dir "$DEMO_DIR" \
  --dry-run

# ─── Step 6: Status ──────────────────────────────────────────────────────────
banner "STEP 6 — System Status"
python3 reflex_cli.py status \
  --log-file "$LOG_FILE" \
  --proposals-file "$PROPOSALS_FILE"

# ─── Done ────────────────────────────────────────────────────────────────────
banner "Demo Complete"
echo -e "  ${GREEN}✓ REFLEX is working end-to-end.${RESET}"
echo ""
echo "  Next steps:"
echo "  • Set ANTHROPIC_API_KEY for LLM-powered analysis and proposals"
echo "  • Set REFLEX_BASE_DIR to your agent workspace directory"
echo "  • Run 'reflex log' every time your agent encounters a failure"
echo "  • Run 'reflex analyze && reflex propose' weekly"
echo "  • Review + apply approved proposals to ship self-improvements"
echo ""
echo -e "  ${CYAN}Output files: $DEMO_DIR${RESET}"
echo ""
