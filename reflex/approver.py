"""
approver.py — Proposal review and approval interface for REFLEX.

Manages the lifecycle of improvement proposals:
  pending → approved / rejected

Proposals are stored as JSON in a configurable file.
The CLI reads/writes through this module; the approval file
can also be edited manually or by an upstream orchestrator.
"""

import json
import os
import datetime
from pathlib import Path


def _default_proposals_path() -> str:
    path = Path.home() / ".reflex" / "proposals.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


class ProposalApprover:
    """
    Manages improvement proposal state.

    Proposals are keyed by proposal_id and stored as a JSON dict.
    Possible statuses: pending, approved, rejected, applied.
    """

    def __init__(self, proposals_file: str | None = None):
        self.proposals_file = proposals_file or _default_proposals_path()
        os.makedirs(os.path.dirname(self.proposals_file), exist_ok=True)

    # ─── Internal I/O ────────────────────────────────────────────────────────

    def _load(self) -> dict:
        if not os.path.exists(self.proposals_file):
            return {}
        with open(self.proposals_file, "r", encoding="utf-8") as fh:
            try:
                return json.load(fh)
            except json.JSONDecodeError:
                return {}

    def _save(self, data: dict) -> None:
        with open(self.proposals_file, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    # ─── CRUD ────────────────────────────────────────────────────────────────

    def add(self, proposal: dict) -> bool:
        """
        Add a new proposal. Returns False if proposal_id already exists.
        """
        data = self._load()
        pid = proposal.get("proposal_id")
        if not pid:
            raise ValueError("Proposal must have a proposal_id")
        if pid in data:
            return False
        data[pid] = proposal
        self._save(data)
        return True

    def add_many(self, proposals: list[dict]) -> int:
        """Bulk-add proposals. Returns count of newly added."""
        data = self._load()
        added = 0
        for p in proposals:
            pid = p.get("proposal_id")
            if pid and pid not in data:
                data[pid] = p
                added += 1
        self._save(data)
        return added

    def get(self, proposal_id: str) -> dict | None:
        return self._load().get(proposal_id)

    def list_all(self) -> list[dict]:
        return list(self._load().values())

    def list_pending(self) -> list[dict]:
        return [p for p in self.list_all() if p.get("status") == "pending"]

    def list_approved(self) -> list[dict]:
        return [p for p in self.list_all() if p.get("status") == "approved"]

    # ─── State transitions ────────────────────────────────────────────────────

    def approve(self, proposal_id: str) -> bool:
        data = self._load()
        if proposal_id not in data:
            return False
        if data[proposal_id].get("status") not in ("pending",):
            return False
        data[proposal_id]["status"] = "approved"
        data[proposal_id]["approved_at"] = datetime.datetime.utcnow().isoformat() + "Z"
        self._save(data)
        return True

    def reject(self, proposal_id: str, reason: str = "") -> bool:
        data = self._load()
        if proposal_id not in data:
            return False
        if data[proposal_id].get("status") not in ("pending",):
            return False
        data[proposal_id]["status"] = "rejected"
        data[proposal_id]["rejected_at"] = datetime.datetime.utcnow().isoformat() + "Z"
        if reason:
            data[proposal_id]["rejection_reason"] = reason
        self._save(data)
        return True

    def mark_applied(self, proposal_id: str) -> bool:
        data = self._load()
        if proposal_id not in data:
            return False
        data[proposal_id]["status"] = "applied"
        data[proposal_id]["applied_at"] = datetime.datetime.utcnow().isoformat() + "Z"
        self._save(data)
        return True

    def delete(self, proposal_id: str) -> bool:
        data = self._load()
        if proposal_id not in data:
            return False
        del data[proposal_id]
        self._save(data)
        return True
