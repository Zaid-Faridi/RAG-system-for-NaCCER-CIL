"""Decision engine with business rules."""

from typing import Dict, Any
from config.thresholds import DECISION_THRESHOLDS, NOVELTY_THRESHOLD


def make_decision(
    final_score: float,
    module_results: Dict[str, Dict[str, Any]],
) -> str:
    """Make final recommendation based on scores and business rules.
    
    Args:
        final_score: Final aggregated score
        module_results: Results from all modules
        
    Returns:
        Recommendation: "approve", "review", or "reject"
    """
    # Rule 1: If novelty is too low, reject
    if "novelty" in module_results:
        novelty_score = module_results["novelty"].get("novelty_score", 1.0)
        if novelty_score < NOVELTY_THRESHOLD:
            return "reject"
    
    # Rule 2: If financial score is too low, review
    if "financial" in module_results:
        financial_score = module_results["financial"].get("financial_score", 1.0)
        if financial_score < 0.5:
            return "review"
    
    # Rule 3: If risk is too high, review
    if "risk" in module_results:
        risk_score = module_results["risk"].get("risk_score", 0.0)
        if risk_score > 0.7:
            return "review"
    
    # Rule 4: If final score is high, approve
    if final_score >= DECISION_THRESHOLDS["approve"]:
        return "approve"
    
    # Rule 5: If final score is very low, reject
    if final_score < DECISION_THRESHOLDS["reject"]:
        return "reject"
    
    # Default: review
    return "review"

