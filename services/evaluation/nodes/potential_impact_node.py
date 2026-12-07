"""Potential Impact evaluation node - S&T-FIRST criteria."""

from typing import Dict, Any, List
import json
import re
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService


# Sections relevant for potential impact evaluation
IMPACT_RELEVANT_SECTIONS = ["1", "4", "7"]


def _extract_sections_from_parser_output(parser_output: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Extract relevant sections from parser output."""
    sections = {}
    if not parser_output or "sections" not in parser_output:
        return sections
    
    for section in parser_output["sections"]:
        section_id = section.get("section_id", "")
        if section_id in IMPACT_RELEVANT_SECTIONS:
            sections[section_id] = {
                "section_id": section_id,
                "title": section.get("title", ""),
                "text": section.get("text", ""),
            }
    
    return sections


def _build_section_context(sections: Dict[str, Dict[str, Any]]) -> str:
    """Build context string from relevant sections."""
    context_parts = []
    
    # Section 1: Project Title
    if "1" in sections:
        sec1 = sections["1"]
        context_parts.append(f"Section 1 - {sec1['title']}:\n{sec1['text']}")
    
    # Section 4: Definition of the issue
    if "4" in sections:
        sec4 = sections["4"]
        context_parts.append(f"Section 4 - {sec4['title']}:\n{sec4['text']}")
    
    # Section 7: Benefits to Industry
    if "7" in sections:
        sec7 = sections["7"]
        context_parts.append(f"Section 7 - {sec7['title']}:\n{sec7['text']}")
    
    return "\n\n".join(context_parts)


def _validate_score(score: Any, default: float = 0.0) -> float:
    """Validate and normalize score to 0.0-1.0 range."""
    try:
        score_float = float(score)
        return max(0.0, min(1.0, score_float))
    except (ValueError, TypeError):
        return default


def potential_impact_node(state: EvaluationState) -> EvaluationState:
    """Potential Impact analysis node - S&T-FIRST criteria (15% weightage).
    
    Evaluates:
    - Environmental sustainability
    - Market size
    - Customer demographic
    - Technology's effect on these
    
    Uses sections 1, 4, and 7 from the parsed document.
    """
    try:
        llm_service = VertexAIService()
        llm = llm_service.get_llm()
        
        proposal_text = state.get("proposal_text", "")
        parser_output = state.get("parser_output", {})
        
        # Extract relevant sections (1, 4, 7)
        sections = _extract_sections_from_parser_output(parser_output)
        section_context = _build_section_context(sections)
        
        # Build comprehensive prompt
        prompt = f"""Evaluate the potential impact of this proposal based on S&T-FIRST criteria.

Use the following sections from the proposal document to assess potential impact:

{section_context}

Evaluate according to S&T-FIRST Potential Impact criteria:
1. Environmental sustainability - How does this technology contribute to environmental goals?
2. Market size - What is the potential market size for this technology?
3. Customer demographic - Who are the target customers/users?
4. Technology's effect - What impact will this technology have on:
   - Environmental sustainability
   - Market dynamics
   - Customer needs and demographics

Return a JSON object with the following structure:
{{
    "score": <float 0.0-1.0>,  // Overall potential impact score
    "subscores": {{
        "environmental_sustainability_score": <float 0.0-1.0>,
        "market_size_score": <float 0.0-1.0>,
        "customer_demographic_relevance_score": <float 0.0-1.0>,
        "technology_effect_score": <float 0.0-1.0>
    }},
    "analysis": {{
        "impact_summary": "<string>",
        "environmental_benefit_assessment": "<string>",
        "market_opportunity_assessment": "<string>",
        "customer_demographic_analysis": "<string>",
        "sectoral_effect_analysis": "<string>",
        "policy_alignment_notes": "<string>",
        "long_term_value_creation": "<string>",
        "risk_of_low_impact": "<string>"
    }},
    "impact_metrics": {{
        "estimated_market_size_in_crores": <number or null>,
        "target_user_population": "<string>",
        "sectoral_benefit_index": <float 0.0-1.0>,
        "environmental_gain_indicator": <float 0.0-1.0>,
        "carbon_reduction_estimate_tonnes": <number or null>,
        "operational_efficiency_gain_percent": <number or null>,
        "economic_savings_estimate_crores": <number or null>,
        "adoption_readiness_score": <float 0.0-1.0>
    }},
    "evidence": {{
        "market_data_sources": [<list of strings>],
        "user_demographic_references": [<list of strings>],
        "environmental_assessment_docs": [<list of strings>],
        "industry_reports": [<list of strings>],
        "validation_sources": [<list of strings>]
    }},
    "flags": {{
        "environmental_benefit_proven": <boolean>,
        "market_size_validated": <boolean>,
        "user_segment_clearly_defined": <boolean>,
        "technology_effect_realistic": <boolean>,
        "scalable_impact_potential": <boolean>,
        "alignment_with_national_priorities": <boolean>
    }},
    "risk_assessment": {{
        "impact_risk_score": <float 0.0-1.0>,
        "adoption_risk_score": <float 0.0-1.0>,
        "market_uncertainty_risk_score": <float 0.0-1.0>,
        "environmental_impact_uncertainty_score": <float 0.0-1.0>,
        "overall_impact_risk_score": <float 0.0-1.0>
    }},
    "section_completeness": {{
        "impact_section_present": <float 0.0-1.0>,
        "market_analysis_present": <float 0.0-1.0>,
        "environmental_assessment_present": <float 0.0-1.0>,
        "sectoral_benefit_discussion_present": <float 0.0-1.0>
    }},
    "strengths": [<list of strings>],
    "weaknesses": [<list of strings>],
    "explanation": "<string>"
}}"""

        response = llm.invoke(prompt)
        content = response.content if hasattr(response, "content") else str(response)
        
        # Extract JSON from response (handle markdown code blocks)
        cleaned_content = content.strip()
        if cleaned_content.startswith("```json"):
            cleaned_content = cleaned_content[7:]  # Remove ```json
        if cleaned_content.startswith("```"):
            cleaned_content = cleaned_content[3:]  # Remove ```
        if cleaned_content.endswith("```"):
            cleaned_content = cleaned_content[:-3]  # Remove trailing ```
        cleaned_content = cleaned_content.strip()
        
        json_match = re.search(r'\{.*\}', cleaned_content, re.DOTALL)
        if json_match:
            try:
                result = json.loads(json_match.group())
            except json.JSONDecodeError:
                print(f"WARNING: Failed to parse JSON from LLM response, using fallback")
                result = {}
        else:
            print(f"WARNING: No JSON found in LLM response, using fallback")
            result = {}
        
        # Extract and validate scores
        impact_score = _validate_score(result.get("score", 0.0))
        subscores = result.get("subscores", {})
        subscores = {
            "environmental_sustainability_score": _validate_score(subscores.get("environmental_sustainability_score", 0.0)),
            "market_size_score": _validate_score(subscores.get("market_size_score", 0.0)),
            "customer_demographic_relevance_score": _validate_score(subscores.get("customer_demographic_relevance_score", 0.0)),
            "technology_effect_score": _validate_score(subscores.get("technology_effect_score", 0.0)),
        }
        
        # Extract analysis
        analysis = result.get("analysis", {})
        analysis = {
            "impact_summary": analysis.get("impact_summary", ""),
            "environmental_benefit_assessment": analysis.get("environmental_benefit_assessment", ""),
            "market_opportunity_assessment": analysis.get("market_opportunity_assessment", ""),
            "customer_demographic_analysis": analysis.get("customer_demographic_analysis", ""),
            "sectoral_effect_analysis": analysis.get("sectoral_effect_analysis", ""),
            "policy_alignment_notes": analysis.get("policy_alignment_notes", ""),
            "long_term_value_creation": analysis.get("long_term_value_creation", ""),
            "risk_of_low_impact": analysis.get("risk_of_low_impact", ""),
        }
        
        # Extract impact metrics
        impact_metrics = result.get("impact_metrics", {})
        impact_metrics = {
            "estimated_market_size_in_crores": impact_metrics.get("estimated_market_size_in_crores"),
            "target_user_population": impact_metrics.get("target_user_population", ""),
            "sectoral_benefit_index": _validate_score(impact_metrics.get("sectoral_benefit_index", 0.0)),
            "environmental_gain_indicator": _validate_score(impact_metrics.get("environmental_gain_indicator", 0.0)),
            "carbon_reduction_estimate_tonnes": impact_metrics.get("carbon_reduction_estimate_tonnes"),
            "operational_efficiency_gain_percent": impact_metrics.get("operational_efficiency_gain_percent"),
            "economic_savings_estimate_crores": impact_metrics.get("economic_savings_estimate_crores"),
            "adoption_readiness_score": _validate_score(impact_metrics.get("adoption_readiness_score", 0.0)),
        }
        
        # Extract evidence
        evidence = result.get("evidence", {})
        evidence = {
            "market_data_sources": evidence.get("market_data_sources", []),
            "user_demographic_references": evidence.get("user_demographic_references", []),
            "environmental_assessment_docs": evidence.get("environmental_assessment_docs", []),
            "industry_reports": evidence.get("industry_reports", []),
            "validation_sources": evidence.get("validation_sources", []),
        }
        
        # Extract flags
        flags = result.get("flags", {})
        flags = {
            "environmental_benefit_proven": flags.get("environmental_benefit_proven", False),
            "market_size_validated": flags.get("market_size_validated", False),
            "user_segment_clearly_defined": flags.get("user_segment_clearly_defined", False),
            "technology_effect_realistic": flags.get("technology_effect_realistic", False),
            "scalable_impact_potential": flags.get("scalable_impact_potential", False),
            "alignment_with_national_priorities": flags.get("alignment_with_national_priorities", False),
        }
        
        # Extract risk assessment
        risk_assessment = result.get("risk_assessment", {})
        risk_assessment = {
            "impact_risk_score": _validate_score(risk_assessment.get("impact_risk_score", 0.0)),
            "adoption_risk_score": _validate_score(risk_assessment.get("adoption_risk_score", 0.0)),
            "market_uncertainty_risk_score": _validate_score(risk_assessment.get("market_uncertainty_risk_score", 0.0)),
            "environmental_impact_uncertainty_score": _validate_score(risk_assessment.get("environmental_impact_uncertainty_score", 0.0)),
            "overall_impact_risk_score": _validate_score(risk_assessment.get("overall_impact_risk_score", 0.0)),
        }
        
        # Extract section completeness
        section_completeness = result.get("section_completeness", {})
        section_completeness = {
            "impact_section_present": _validate_score(section_completeness.get("impact_section_present", 0.0)),
            "market_analysis_present": _validate_score(section_completeness.get("market_analysis_present", 0.0)),
            "environmental_assessment_present": _validate_score(section_completeness.get("environmental_assessment_present", 0.0)),
            "sectoral_benefit_discussion_present": _validate_score(section_completeness.get("sectoral_benefit_discussion_present", 0.0)),
        }
        
        # Build decision data
        decision_data = {
            "sections_used": list(sections.keys()),
            "section_1_found": "1" in sections,
            "section_4_found": "4" in sections,
            "section_7_found": "7" in sections,
        }
        
        # Build weights (equal weights for all criteria)
        weights = {
            "environmental_sustainability_score": 0.25,
            "market_size_score": 0.25,
            "customer_demographic_relevance_score": 0.25,
            "technology_effect_score": 0.25,
        }
        
        # Build guideline mapping
        guideline_mapping = {
            "environmental_sustainability": "environmental_sustainability_score",
            "market_size": "market_size_score",
            "customer_demographics": "customer_demographic_relevance_score",
            "technology_effect_on_market_users_environment": "technology_effect_score",
        }
        
        state["potential_impact_result"] = {
            "score": impact_score,
            "subscores": subscores,
            "weights": weights,
            "guideline_mapping": guideline_mapping,
            "analysis": analysis,
            "impact_metrics": impact_metrics,
            "evidence": evidence,
            "flags": flags,
            "risk_assessment": risk_assessment,
            "section_completeness": section_completeness,
            "strengths": result.get("strengths", []),
            "weaknesses": result.get("weaknesses", []),
            "explanation": result.get("explanation", "Potential impact analysis completed."),
            "confidence": 0.85,
            "decision_data": decision_data,
            "llm_raw_response": content,
        }
        
    except Exception as e:
        print(f"ERROR in potential_impact_node: {e}")
        import traceback
        traceback.print_exc()
        
        state["potential_impact_result"] = {
            "score": 0.0,
            "subscores": {
                "environmental_sustainability_score": 0.0,
                "market_size_score": 0.0,
                "customer_demographic_relevance_score": 0.0,
                "technology_effect_score": 0.0,
            },
            "weights": {
                "environmental_sustainability_score": 0.25,
                "market_size_score": 0.25,
                "customer_demographic_relevance_score": 0.25,
                "technology_effect_score": 0.25,
            },
            "guideline_mapping": {
                "environmental_sustainability": "environmental_sustainability_score",
                "market_size": "market_size_score",
                "customer_demographics": "customer_demographic_relevance_score",
                "technology_effect_on_market_users_environment": "technology_effect_score",
            },
            "analysis": {
                "impact_summary": "",
                "environmental_benefit_assessment": "",
                "market_opportunity_assessment": "",
                "customer_demographic_analysis": "",
                "sectoral_effect_analysis": "",
                "policy_alignment_notes": "",
                "long_term_value_creation": "",
                "risk_of_low_impact": "",
            },
            "impact_metrics": {
                "estimated_market_size_in_crores": None,
                "target_user_population": "",
                "sectoral_benefit_index": 0.0,
                "environmental_gain_indicator": 0.0,
                "carbon_reduction_estimate_tonnes": None,
                "operational_efficiency_gain_percent": None,
                "economic_savings_estimate_crores": None,
                "adoption_readiness_score": 0.0,
            },
            "evidence": {
                "market_data_sources": [],
                "user_demographic_references": [],
                "environmental_assessment_docs": [],
                "industry_reports": [],
                "validation_sources": [],
            },
            "flags": {
                "environmental_benefit_proven": False,
                "market_size_validated": False,
                "user_segment_clearly_defined": False,
                "technology_effect_realistic": False,
                "scalable_impact_potential": False,
                "alignment_with_national_priorities": False,
            },
            "risk_assessment": {
                "impact_risk_score": 0.0,
                "adoption_risk_score": 0.0,
                "market_uncertainty_risk_score": 0.0,
                "environmental_impact_uncertainty_score": 0.0,
                "overall_impact_risk_score": 0.0,
            },
            "section_completeness": {
                "impact_section_present": 0.0,
                "market_analysis_present": 0.0,
                "environmental_assessment_present": 0.0,
                "sectoral_benefit_discussion_present": 0.0,
            },
            "strengths": [],
            "weaknesses": [],
            "explanation": f"Error during potential impact analysis: {str(e)}",
            "confidence": 0.0,
        }
    
    return state

