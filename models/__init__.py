"""Data models for the proposal evaluation system."""

from .proposal import Proposal, ProposalMetadata
from .evaluation_result import EvaluationResult, ModuleScore, EvaluationReport
from .metadata import DocumentMetadata, ChunkMetadata

__all__ = [
    "Proposal",
    "ProposalMetadata",
    "EvaluationResult",
    "ModuleScore",
    "EvaluationReport",
    "DocumentMetadata",
    "ChunkMetadata",
]

