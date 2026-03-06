"""
patcher.py — Applies approved improvement proposals to target config files.

Supports three target components:
  SOUL   → SOUL.md (persona + hard rules file)
  AGENTS → AGENTS.md (agent behavior spec)
  TOOLS  → TOOLS.md (tool/integration notes)

Each patch appends the proposed rule under a dedicated REFLEX section
in the target file, creating a traceable change history.
"""

import os
import re
import shutil
import datetime


COMPONENT_FILE_MAP = {
    "SOUL":   "SOUL.md",
    "AGENTS": "AGENTS.md",
    "TOOLS":  "TOOLS.md",
}

REFLEX_SECTION_HEADER = "## REFLEX Applied Rules"
RULE_TEMPLATE = "- **[{proposal_id}]** _{timestamp}_: {proposed_rule}"


class Patcher:
    """
    Applies approved proposals to the agent's config files.

    Rules are appended under a `## REFLEX Applied Rules` section so they
    are traceable and easily reviewable. Original files are backed up before
    modification.
    """

    def __init__(self, base_dir: str | None = None, dry_run: bool = False):
        """
        Args:
            base_dir: Directory where SOUL.md / AGENTS.md / TOOLS.md live.
                      Defaults to ~/openclaw/workspace or CWD.
            dry_run:  If True, show what would be patched without writing.
        """
        self.base_dir = base_dir or os.environ.get("REFLEX_BASE_DIR") or os.getcwd()
        self.dry_run = dry_run

    def apply(self, proposal: dict) -> dict:
        """
        Apply a single approved proposal to the appropriate config file.

        Returns a result dict with: success, file_path, backup_path, message.
        """
        component = proposal.get("affected_component", "SOUL").upper()
        if component not in COMPONENT_FILE_MAP:
            return {
                "success": False,
                "message": f"Unknown component: {component!r}. Must be SOUL, AGENTS, or TOOLS.",
            }

        filename = COMPONENT_FILE_MAP[component]
        file_path = os.path.join(self.base_dir, filename)

        if not os.path.exists(file_path):
            return {
                "success": False,
                "file_path": file_path,
                "message": f"Target file not found: {file_path}",
            }

        proposal_id = proposal.get("proposal_id", "PROP-???")
        proposed_rule = proposal.get("proposed_rule", "").strip()
        implementation_hint = proposal.get("implementation_hint", "")
        timestamp = datetime.datetime.utcnow().strftime("%Y-%m-%d")

        rule_entry = RULE_TEMPLATE.format(
            proposal_id=proposal_id,
            timestamp=timestamp,
            proposed_rule=proposed_rule,
        )
        if implementation_hint:
            rule_entry += f"\n  - _Hint: {implementation_hint}_"

        if self.dry_run:
            return {
                "success": True,
                "dry_run": True,
                "file_path": file_path,
                "message": f"[DRY RUN] Would append to {filename}:\n\n{rule_entry}",
            }

        # Backup original
        backup_path = file_path + f".reflex-bak-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        shutil.copy2(file_path, backup_path)

        # Read existing content
        with open(file_path, "r", encoding="utf-8") as fh:
            content = fh.read()

        # Check if REFLEX section exists; if not, create it
        if REFLEX_SECTION_HEADER in content:
            # Append after the section header (before next ## header or EOF)
            new_entry = f"\n{rule_entry}"
            # Find the section and append after it
            idx = content.index(REFLEX_SECTION_HEADER) + len(REFLEX_SECTION_HEADER)
            # Find next section or EOF
            next_section = re.search(r"\n##\s", content[idx:])
            if next_section:
                insert_at = idx + next_section.start()
                content = content[:insert_at] + "\n" + rule_entry + content[insert_at:]
            else:
                content = content.rstrip() + "\n" + new_entry + "\n"
        else:
            # Append new section at end of file
            content = content.rstrip() + f"\n\n{REFLEX_SECTION_HEADER}\n\n{rule_entry}\n"

        with open(file_path, "w", encoding="utf-8") as fh:
            fh.write(content)

        return {
            "success": True,
            "file_path": file_path,
            "backup_path": backup_path,
            "rule_applied": rule_entry,
            "message": f"Successfully applied {proposal_id} to {filename}",
        }

    def apply_many(self, proposals: list[dict]) -> list[dict]:
        """Apply a list of proposals. Returns list of result dicts."""
        return [self.apply(p) for p in proposals]
