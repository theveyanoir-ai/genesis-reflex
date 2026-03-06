"""
REFLEX — Reflexive Self-Improvement System for AI Agents
Part of the GENESIS project by Veya Noir (veyanoir.ai)
"""

__version__ = "0.1.0"
__author__ = "Veya Noir"
__email__ = "theveyanoir@gmail.com"

from .logger import FailureLogger
from .analyzer import RootCauseAnalyzer
from .proposer import ImprovementProposer
from .approver import ProposalApprover
from .patcher import Patcher

__all__ = [
    "FailureLogger",
    "RootCauseAnalyzer",
    "ImprovementProposer",
    "ProposalApprover",
    "Patcher",
]
