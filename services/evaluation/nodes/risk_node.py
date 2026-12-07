"""Risk evaluation node."""

from typing import Dict, Any
import json
import re
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService


def risk_node(state: EvaluationState) -> EvaluationState:
    """Risk/impact assessment node."""
    try:
        llm_service = VertexAIService()
        llm = llm_service.get_llm()
        
        proposal_text = state["proposal_text"]
        
        prompt = f"""Assess risks and  for this proposal.

Proposal:
{proposal_text[:3000]}

Identify:
1. Technical risks
2. Financial risks
3. Timeline risks
4. Regulatory risks
5. Impact assessment (high/medium/low)
6. Mitigation suggestions

Return a JSON object with:
- risk_score: float (0.0-1.0, higher = more risky)
- identified_risks: list of dicts with type, severity, description
- mitigation_suggestions: list of strings
- explanation: string"""

        response = llm.invoke(prompt)
        content = response.content if hasattr(response, "content") else str(response)
        
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
        else:
            result = {
                "risk_score": 0.4,
                "identified_risks": [],
                "mitigation_suggestions": [],
                "explanation": content[:200],
            }
        
        state["risk_result"] = {
            "risk_score": result.get("risk_score", 0.4),
            "identified_risks": result.get("identified_risks", []),
            "mitigation_suggestions": result.get("mitigation_suggestions", []),
            "explanation": result.get("explanation", "Risk assessment completed."),
            "confidence": 0.8,
            "score": result.get("risk_score", 0.4),  # For scoring service
        }
        
    except Exception as e:
        state["risk_result"] = {
            "risk_score": 0.5,
            "identified_risks": [],
            "mitigation_suggestions": [],
            "explanation": f"Error during risk assessment: {str(e)}",
            "confidence": 0.0,
            "score": 0.5,
        }
    
    return state

