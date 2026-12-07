"""LangGraph state schema."""

from typing import TypedDict, List, Dict, Any


class EvaluationState(TypedDict, total=False):
    """State passed between LangGraph nodes."""
    proposal_id: str
    proposal_text: str
    proposal_chunks: List[Dict[str, Any]]
    metadata: Dict[str, Any]
    extracted_sections: Dict[str, Any]  # Structured sections (objectives, budget, etc.)
    parser_output: Dict[str, Any]  # Full parser output with sections, tables, images
    
    # Node outputs - S&T-FIRST Evaluation Criteria
    novelty_result: Dict[str, Any]
    technical_result: Dict[str, Any]
    potential_impact_result: Dict[str, Any]
    commercialization_result: Dict[str, Any]
    team_result: Dict[str, Any]
    
    # Legacy nodes (kept for backward compatibility, can be removed later)
    financial_result: Dict[str, Any]
    compliance_result: Dict[str, Any]
    risk_result: Dict[str, Any]
    
    # Aggregated
    final_score: float
    recommendation: str
    explanation: str

