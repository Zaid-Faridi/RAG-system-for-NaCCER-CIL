"""Report generation and explanation."""

from typing import Dict, Any
from models.evaluation_result import EvaluationReport, ModuleScore


def generate_report(
    proposal_id: str,
    module_results: Dict[str, Dict[str, Any]],
    final_score: float,
    recommendation: str,
) -> EvaluationReport:
    """Generate evaluation report.
    
    Args:
        proposal_id: Proposal ID
        module_results: Results from all evaluation modules
        final_score: Final aggregated score
        recommendation: Final recommendation
        
    Returns:
        EvaluationReport object
    """
    # Convert module results to ModuleScore objects
    module_scores = {}
    for module_name, result in module_results.items():
        # Extract score from various possible keys
        score = result.get("score") or result.get("novelty_score") or \
               result.get("feasibility_score") or result.get("financial_score") or \
               result.get("compliance_score") or result.get("risk_score", 0.0)
        
        module_scores[module_name] = ModuleScore(
            module_name=module_name,
            score=score,
            explanation=result.get("explanation", ""),
            details=result,
            confidence=result.get("confidence", 0.0),
        )
    
    # Extract key findings
    key_findings = []
    similar_proposals = []
    red_flags = []
    recommendations = []
    
    # From novelty
    if "novelty" in module_results:
        novelty = module_results["novelty"]
        if novelty.get("is_duplicate", False):
            key_findings.append("Proposal shows high similarity to existing proposals")
        similar_proposals = novelty.get("similar_doc_ids", [])
    
    # From technical
    if "technical" in module_results:
        technical = module_results["technical"]
        if technical.get("weaknesses"):
            key_findings.extend([f"Technical: {w}" for w in technical["weaknesses"][:3]])
    
    # From financial
    if "financial" in module_results:
        financial = module_results["financial"]
        red_flags.extend(financial.get("red_flags", []))
        if financial.get("budget_total", 0) == 0:
            red_flags.append("No budget information provided")
    
    # From compliance
    if "compliance" in module_results:
        compliance = module_results["compliance"]
        if compliance.get("violations"):
            red_flags.extend(compliance["violations"])
    
    # From risk
    if "risk" in module_results:
        risk = module_results["risk"]
        high_risks = [
            r for r in risk.get("identified_risks", [])
            if r.get("severity") == "high"
        ]
        if high_risks:
            key_findings.append(f"{len(high_risks)} high-risk items identified")
        recommendations.extend(risk.get("mitigation_suggestions", [])[:3])
    
    # Generate summary
    novelty_score = module_scores.get('novelty', ModuleScore('novelty', 0, '', {})).score
    technical_score = module_scores.get('technical', ModuleScore('technical', 0, '', {})).score
    financial_score = module_scores.get('financial', ModuleScore('financial', 0, '', {})).score
    compliance_score = module_scores.get('compliance', ModuleScore('compliance', 0, '', {})).score
    risk_score = module_scores.get('risk', ModuleScore('risk', 0, '', {})).score
    
    summary = f"""This proposal received a final score of {final_score:.2f} ({final_score*100:.0f}%).

Key highlights:
- Novelty: {novelty_score:.2f}
- Technical Feasibility: {technical_score:.2f}
- Financial: {financial_score:.2f}
- Compliance: {compliance_score:.2f}
- Risk: {risk_score:.2f}

Recommendation: {recommendation.upper()}"""

    return EvaluationReport(
        proposal_id=proposal_id,
        final_score=final_score,
        recommendation=recommendation,
        module_scores=module_scores,
        summary=summary,
        key_findings=key_findings[:10],
        similar_proposals=similar_proposals[:5],
        red_flags=red_flags[:10],
        recommendations=recommendations[:5],
    )

