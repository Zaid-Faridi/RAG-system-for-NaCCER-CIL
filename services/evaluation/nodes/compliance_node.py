"""Compliance evaluation node."""

from typing import Dict, Any
import json
import re
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService


def compliance_node(state: EvaluationState) -> EvaluationState:
    """Compliance check node (MoC/CIL rules)."""
    try:
        llm_service = VertexAIService()
        llm = llm_service.get_llm()
        
        proposal_text = state["proposal_text"]
        
        prompt = f"""Check compliance with MoC/CIL rules and guidelines for this proposal.

Proposal:
{proposal_text[:3000]}

Check:
1. Compliance with MoC regulations
2. Compliance with CIL guidelines
3. Required sections present
4. Any violations or missing elements

Return a JSON object with:
- compliance_score: float (0.0-1.0)
- violations: list of strings
- missing_elements: list of strings
- explanation: string"""

        response = llm.invoke(prompt)
        content = response.content if hasattr(response, "content") else str(response)
        
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
        else:
            result = {
                "compliance_score": 0.8,
                "violations": [],
                "missing_elements": [],
                "explanation": content[:200],
            }
        
        state["compliance_result"] = {
            "compliance_score": result.get("compliance_score", 0.8),
            "violations": result.get("violations", []),
            "missing_elements": result.get("missing_elements", []),
            "explanation": result.get("explanation", "Compliance check completed."),
            "confidence": 0.85,
            "score": result.get("compliance_score", 0.8),  # For scoring service
        }
        
    except Exception as e:
        state["compliance_result"] = {
            "compliance_score": 0.5,
            "violations": [],
            "missing_elements": [],
            "explanation": f"Error during compliance check: {str(e)}",
            "confidence": 0.0,
            "score": 0.5,
        }
    
    return state

