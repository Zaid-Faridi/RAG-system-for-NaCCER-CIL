"""Evaluation result models."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class ModuleScore:
    """Score from a single evaluation module."""
    module_name: str
    score: float  # 0.0-1.0
    explanation: str
    details: Dict[str, Any]  # Module-specific details
    confidence: Optional[float] = None


@dataclass
class EvaluationResult:
    """Result from a single evaluation module."""
    module_name: str
    score: float
    explanation: str
    details: Dict[str, Any]
    confidence: Optional[float] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            from datetime import datetime
            self.timestamp = datetime.utcnow()


@dataclass
class EvaluationReport:
    """Complete evaluation report with all module scores and final recommendation."""
    proposal_id: str
    final_score: float
    recommendation: str  # "approve", "review", "reject"
    module_scores: Dict[str, ModuleScore]
    summary: str
    key_findings: List[str]
    similar_proposals: List[str]  # List of doc_ids
    red_flags: List[str]
    recommendations: List[str]
    generated_at: datetime = None
    
    def __post_init__(self):
        if self.generated_at is None:
            from datetime import datetime
            self.generated_at = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary."""
        return {
            "proposal_id": self.proposal_id,
            "final_score": self.final_score,
            "recommendation": self.recommendation,
            "module_scores": {
                name: {
                    "score": score.score,
                    "explanation": score.explanation,
                    "details": score.details,
                    "confidence": score.confidence,
                }
                for name, score in self.module_scores.items()
            },
            "summary": self.summary,
            "key_findings": self.key_findings,
            "similar_proposals": self.similar_proposals,
            "red_flags": self.red_flags,
            "recommendations": self.recommendations,
            "generated_at": self.generated_at.isoformat(),
        }

