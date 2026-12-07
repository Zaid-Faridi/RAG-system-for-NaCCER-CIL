"""Score aggregation logic."""

from typing import Dict, Any
from config.thresholds import WEIGHTS


def aggregate_scores(module_results: Dict[str, Dict[str, Any]]) -> float:
    """Aggregate module scores into final score.
    
    Args:
        module_results: Dictionary of module results with scores
        
    Returns:
        Final aggregated score (0.0-1.0)
    """
    total_score = 0.0
    total_weight = 0.0
    
    for module_name, weight in WEIGHTS.items():
        if module_name in module_results:
            result = module_results[module_name]
            # Try different score keys for S&T-FIRST nodes
            score = result.get("score") or \
                   result.get("novelty_score") or \
                   result.get("feasibility_score") or \
                   result.get("impact_score") or \
                   result.get("commercialization_score") or \
                   result.get("team_score") or \
                   result.get("financial_score") or \
                   result.get("compliance_score") or \
                   result.get("risk_score", 0.0)
            
            # For risk, invert the score (lower risk = higher score)
            if module_name == "risk":
                score = 1.0 - score
            
            total_score += weight * score
            total_weight += weight
    
    # Normalize by total weight
    if total_weight > 0:
        final_score = total_score / total_weight
    else:
        final_score = 0.0
    
    return round(final_score, 3)

