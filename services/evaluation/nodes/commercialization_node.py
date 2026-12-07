"""Commercialization Strategy evaluation node - S&T-FIRST criteria (40% weightage)."""

from typing import Dict, Any, List, Optional
import json
import re
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService


# Sections relevant for commercialization evaluation
COMMERCIALIZATION_RELEVANT_SECTIONS = ["1", "4", "7", "6", "8", "8.1", "8.2", "18"]


def _extract_sections_from_parser_output(parser_output: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Extract relevant sections from parser output."""
    sections = {}
    if not parser_output or "sections" not in parser_output:
        return sections
    
    for section in parser_output["sections"]:
        section_id = section.get("section_id", "")
        # Normalize section IDs (remove .0 suffix if present)
        normalized_id = section_id.replace(".0", "")
        if normalized_id in COMMERCIALIZATION_RELEVANT_SECTIONS:
            sections[normalized_id] = {
                "section_id": normalized_id,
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
    
    # Section 6: Justification
    if "6" in sections:
        sec6 = sections["6"]
        context_parts.append(f"Section 6 - {sec6['title']}:\n{sec6['text']}")
    
    # Section 7: Benefits to Industry
    if "7" in sections:
        sec7 = sections["7"]
        context_parts.append(f"Section 7 - {sec7['title']}:\n{sec7['text']}")
    
    # Section 8: Work Plan
    if "8" in sections:
        sec8 = sections["8"]
        context_parts.append(f"Section 8 - {sec8['title']}:\n{sec8['text']}")
    
    # Section 8.1: Methodology
    if "8.1" in sections:
        sec81 = sections["8.1"]
        context_parts.append(f"Section 8.1 - {sec81['title']}:\n{sec81['text']}")
    
    # Section 8.2: Organization of work elements
    if "8.2" in sections:
        sec82 = sections["8.2"]
        context_parts.append(f"Section 8.2 - {sec82['title']}:\n{sec82['text']}")
    
    # Section 18: Commercialization/Utilization Plan
    if "18" in sections:
        sec18 = sections["18"]
        context_parts.append(f"Section 18 - {sec18['title']}:\n{sec18['text']}")
    
    return "\n\n".join(context_parts)


def _validate_score(score: Any, default: float = 0.0) -> float:
    """Validate and normalize score to 0.0-1.0 range."""
    try:
        score_float = float(score)
        return max(0.0, min(1.0, score_float))
    except (ValueError, TypeError):
        return default


def extract_key_phrase(text: str, *keywords: str) -> Optional[str]:
    """Extract a phrase containing one of the keywords."""
    if not text:
        return None
    
    for keyword in keywords:
        pattern = rf'\b{re.escape(keyword)}\b.*?(?:\.|$)'
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0).strip()[:200]
    return None


def extract_list_items(text: str, *keywords: str) -> List[str]:
    """Extract list items that mention keywords."""
    items = []
    if not text:
        return items
    
    lines = text.split('\n')
    for line in lines:
        line_lower = line.lower()
        if any(kw.lower() in line_lower for kw in keywords):
            # Clean up list item markers
            cleaned = re.sub(r'^[-•*]\s*', '', line.strip())
            cleaned = re.sub(r'^\d+[.)]\s*', '', cleaned)
            if cleaned and len(cleaned) > 10:
                items.append(cleaned[:200])
    
    return items[:5]  # Limit to 5 items


def infer_commercialization_from_sections(relevant_sections: Dict[str, str]) -> Dict[str, Any]:
    """Pre-analyze sections to extract commercialization indicators."""
    indicators = {
        "product_service": [],
        "customers": [],
        "value_props": [],
        "milestones": [],
    }
    
    # Extract from benefits section
    benefits = relevant_sections.get("benefits", "")
    if benefits:
        # Find customers/beneficiaries
        customer_patterns = [
            r"(?:CIL|CMPDI|steel plants?|washeries?|coal companies?)",
            r"(?:enabling|helping|allowing)\s+([A-Z][a-z]+\s+[a-z]+)",
        ]
        for pattern in customer_patterns:
            matches = re.findall(pattern, benefits, re.IGNORECASE)
            indicators["customers"].extend([m for m in matches if isinstance(m, str) and len(m) > 2])
        
        # Find value propositions
        value_patterns = [
            r"reduce[sd]?\s+(?:dependence|dependencies|imports?|costs?)",
            r"improve[sd]?\s+(?:classification|pricing|utilization|quality)",
            r"better\s+(?:classification|pricing|quality)",
            r"enhance[sd]?\s+(?:utilization|efficiency)",
        ]
        for pattern in value_patterns:
            matches = re.findall(pattern, benefits, re.IGNORECASE)
            if matches:
                indicators["value_props"].extend([pattern.replace(r"\w+", "value").replace(r"\s+", " ")])
    
    # Extract from objectives
    objectives = relevant_sections.get("objectives", "")
    if objectives:
        # Find deliverables/products
        product_patterns = [
            r"(?:ACQI|index|model|framework|tool|system|software)",
            r"develop[sd]?\s+([A-Z][a-z]+(?:\s+[A-Z]?[a-z]+)*)",
        ]
        for pattern in product_patterns:
            matches = re.findall(pattern, objectives, re.IGNORECASE)
            indicators["product_service"].extend([m for m in matches if isinstance(m, str) and len(m) > 3])
    
    # Extract from work elements
    work_elements = relevant_sections.get("work_elements", "")
    if work_elements:
        # Find milestones
        milestone_patterns = [
            r"WP\d+",
            r"(?:validation|training|guidelines|manuals)",
        ]
        for pattern in milestone_patterns:
            matches = re.findall(pattern, work_elements, re.IGNORECASE)
            indicators["milestones"].extend(matches)
    
    return indicators


def commercialization_node(state: EvaluationState) -> EvaluationState:
    """Commercialization Strategy analysis node - S&T-FIRST criteria (40% weightage).
    
    Evaluates:
    - Utilization of technology to create a product/service
    - Positioning & value addition for intended customers
    - Plan/Roadmap for go-to-market
    - Techno-commercial aspects
    - Upscale potential
    
    Uses sections 1, 4, 7, 6, 8, 8.1, 8.2, and 18 from the parsed document.
    """
    try:
        llm_service = VertexAIService()
        llm = llm_service.get_llm()
        
        proposal_text = state.get("proposal_text", "")
        parser_output = state.get("parser_output", {})
        
        # Extract relevant sections (1, 4, 7, 6, 8, 8.1, 8.2, 18)
        sections = _extract_sections_from_parser_output(parser_output)
        section_context = _build_section_context(sections)
        
        # Build comprehensive prompt
        prompt = f"""Evaluate the commercialization strategy of this proposal based on S&T-FIRST criteria.

Use the following sections from the proposal document to assess commercialization:

{section_context}

Evaluate according to S&T-FIRST Commercialization criteria:
1. Utilization as product/service - How will this technology be converted into a product or service?
2. Positioning and value addition - How is the product positioned in the market and what value does it add?
3. Go-to-market strategy - What is the plan to reach customers and achieve market adoption?
4. Techno-commercial assessment - How does the technical approach translate to commercial viability?
5. Upscale potential - How scalable is this solution across markets, sectors, or geographies?
6. Market positioning - How does this compare to existing solutions and competitors?

Return a JSON object with the following structure:
{{
    "score": <float 0.0-1.0>,  // Overall commercialization score
    "subscores": {{
        "productization_feasibility_score": <float 0.0-1.0>,
        "market_positioning_score": <float 0.0-1.0>,
        "value_addition_score": <float 0.0-1.0>,
        "go_to_market_score": <float 0.0-1.0>,
        "techno_commercial_viability_score": <float 0.0-1.0>,
        "scalability_score": <float 0.0-1.0>
    }},
    "analysis": {{
        "commercial_plan_summary": "<string>",
        "productization_pathway": "<string>",
        "target_customers": "<string>",
        "unique_value_proposition": "<string>",
        "pricing_strategy": "<string>",
        "expected_unit_economics": "<string>",
        "distribution_and_delivery_model": "<string>",
        "manufacturing_or_production_plan": "<string>",
        "partnership_strategy": "<string>",
        "competitive_landscape_analysis": "<string>",
        "barriers_to_adoption": "<string>",
        "customer_acquisition_strategy": "<string>",
        "regulatory_clearance_notes": "<string>",
        "risk_of_market_failure": "<string>"
    }},
    "commercial_metrics": {{
        "expected_price_per_unit": <number or null>,
        "estimated_cost_to_build": <number or null>,
        "gross_margin_percent": <number or null>,
        "payback_period_months": <number or null>,
        "market_penetration_target_percent": <number or null>,
        "breakeven_units": <number or null>,
        "year_1_revenue_estimate_crores": <number or null>,
        "year_3_revenue_estimate_crores": <number or null>,
        "cost_of_customer_acquisition_inr": <number or null>,
        "lifecycle_cost_reduction_percent_for_user": <number or null>
    }},
    "market_analysis": {{
        "tam_total_addressable_market_crores": <number or null>,
        "sam_serviceable_available_market_crores": <number or null>,
        "som_serviceable_obtainable_market_crores": <number or null>,
        "competitor_list": [<list of strings>],
        "competitor_comparison": "<string>",
        "differentiation_score": <float 0.0-1.0>,
        "industry_trends": "<string>",
        "regulation_impact": "<string>",
        "procurement_readiness_in_sector": "<string>"
    }},
    "scalability_analysis": {{
        "technical_scalability_score": <float 0.0-1.0>,
        "manufacturing_scalability_score": <float 0.0-1.0>,
        "deployment_scalability_score": <float 0.0-1.0>,
        "economic_scalability_score": <float 0.0-1.0>,
        "scaling_constraints": "<string>",
        "multi_sector_applicability": "<string>",
        "geographical_scalability": "<string>"
    }},
    "evidence": {{
        "market_studies": [<list of strings>],
        "competitive_intelligence_sources": [<list of strings>],
        "user_interviews": [<list of strings>],
        "pilot_demonstration_results": [<list of strings>],
        "pricing_validation_data": [<list of strings>],
        "techno_economic_assessment_reports": [<list of strings>]
    }},
    "flags": {{
        "productization_path_clear": <boolean>,
        "pricing_model_defined": <boolean>,
        "market_positioning_clear": <boolean>,
        "value_addition_proven": <boolean>,
        "gtm_strategy_defined": <boolean>,
        "viability_verified": <boolean>,
        "scaling_feasible": <boolean>,
        "risk_of_failure_identified": <boolean>
    }},
    "risk_assessment": {{
        "market_risk_score": <float 0.0-1.0>,
        "demand_risk_score": <float 0.0-1.0>,
        "pricing_risk_score": <float 0.0-1.0>,
        "go_to_market_risk_score": <float 0.0-1.0>,
        "scaling_risk_score": <float 0.0-1.0>,
        "overall_commercial_risk_score": <float 0.0-1.0>
    }},
    "section_completeness": {{
        "commercial_section_present": <float 0.0-1.0>,
        "market_analysis_present": <float 0.0-1.0>,
        "pricing_section_present": <float 0.0-1.0>,
        "competitive_landscape_present": <float 0.0-1.0>,
        "scalability_section_present": <float 0.0-1.0>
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
        commercialization_score = _validate_score(result.get("score", 0.0))
        subscores = result.get("subscores", {})
        subscores = {
            "productization_feasibility_score": _validate_score(subscores.get("productization_feasibility_score", 0.0)),
            "market_positioning_score": _validate_score(subscores.get("market_positioning_score", 0.0)),
            "value_addition_score": _validate_score(subscores.get("value_addition_score", 0.0)),
            "go_to_market_score": _validate_score(subscores.get("go_to_market_score", 0.0)),
            "techno_commercial_viability_score": _validate_score(subscores.get("techno_commercial_viability_score", 0.0)),
            "scalability_score": _validate_score(subscores.get("scalability_score", 0.0)),
        }
        
        # Extract analysis
        analysis = result.get("analysis", {})
        analysis = {
            "commercial_plan_summary": analysis.get("commercial_plan_summary", ""),
            "productization_pathway": analysis.get("productization_pathway", ""),
            "target_customers": analysis.get("target_customers", ""),
            "unique_value_proposition": analysis.get("unique_value_proposition", ""),
            "pricing_strategy": analysis.get("pricing_strategy", ""),
            "expected_unit_economics": analysis.get("expected_unit_economics", ""),
            "distribution_and_delivery_model": analysis.get("distribution_and_delivery_model", ""),
            "manufacturing_or_production_plan": analysis.get("manufacturing_or_production_plan", ""),
            "partnership_strategy": analysis.get("partnership_strategy", ""),
            "competitive_landscape_analysis": analysis.get("competitive_landscape_analysis", ""),
            "barriers_to_adoption": analysis.get("barriers_to_adoption", ""),
            "customer_acquisition_strategy": analysis.get("customer_acquisition_strategy", ""),
            "regulatory_clearance_notes": analysis.get("regulatory_clearance_notes", ""),
            "risk_of_market_failure": analysis.get("risk_of_market_failure", ""),
        }
        
        # Extract commercial metrics
        commercial_metrics = result.get("commercial_metrics", {})
        commercial_metrics = {
            "expected_price_per_unit": commercial_metrics.get("expected_price_per_unit"),
            "estimated_cost_to_build": commercial_metrics.get("estimated_cost_to_build"),
            "gross_margin_percent": commercial_metrics.get("gross_margin_percent"),
            "payback_period_months": commercial_metrics.get("payback_period_months"),
            "market_penetration_target_percent": commercial_metrics.get("market_penetration_target_percent"),
            "breakeven_units": commercial_metrics.get("breakeven_units"),
            "year_1_revenue_estimate_crores": commercial_metrics.get("year_1_revenue_estimate_crores"),
            "year_3_revenue_estimate_crores": commercial_metrics.get("year_3_revenue_estimate_crores"),
            "cost_of_customer_acquisition_inr": commercial_metrics.get("cost_of_customer_acquisition_inr"),
            "lifecycle_cost_reduction_percent_for_user": commercial_metrics.get("lifecycle_cost_reduction_percent_for_user"),
        }
        
        # Extract market analysis
        market_analysis = result.get("market_analysis", {})
        market_analysis = {
            "tam_total_addressable_market_crores": market_analysis.get("tam_total_addressable_market_crores"),
            "sam_serviceable_available_market_crores": market_analysis.get("sam_serviceable_available_market_crores"),
            "som_serviceable_obtainable_market_crores": market_analysis.get("som_serviceable_obtainable_market_crores"),
            "competitor_list": market_analysis.get("competitor_list", []),
            "competitor_comparison": market_analysis.get("competitor_comparison", ""),
            "differentiation_score": _validate_score(market_analysis.get("differentiation_score", 0.0)),
            "industry_trends": market_analysis.get("industry_trends", ""),
            "regulation_impact": market_analysis.get("regulation_impact", ""),
            "procurement_readiness_in_sector": market_analysis.get("procurement_readiness_in_sector", ""),
        }
        
        # Extract scalability analysis
        scalability_analysis = result.get("scalability_analysis", {})
        scalability_analysis = {
            "technical_scalability_score": _validate_score(scalability_analysis.get("technical_scalability_score", 0.0)),
            "manufacturing_scalability_score": _validate_score(scalability_analysis.get("manufacturing_scalability_score", 0.0)),
            "deployment_scalability_score": _validate_score(scalability_analysis.get("deployment_scalability_score", 0.0)),
            "economic_scalability_score": _validate_score(scalability_analysis.get("economic_scalability_score", 0.0)),
            "scaling_constraints": scalability_analysis.get("scaling_constraints", ""),
            "multi_sector_applicability": scalability_analysis.get("multi_sector_applicability", ""),
            "geographical_scalability": scalability_analysis.get("geographical_scalability", ""),
        }
        
        # Extract evidence
        evidence = result.get("evidence", {})
        evidence = {
            "market_studies": evidence.get("market_studies", []),
            "competitive_intelligence_sources": evidence.get("competitive_intelligence_sources", []),
            "user_interviews": evidence.get("user_interviews", []),
            "pilot_demonstration_results": evidence.get("pilot_demonstration_results", []),
            "pricing_validation_data": evidence.get("pricing_validation_data", []),
            "techno_economic_assessment_reports": evidence.get("techno_economic_assessment_reports", []),
        }
        
        # Extract flags
        flags = result.get("flags", {})
        flags = {
            "productization_path_clear": flags.get("productization_path_clear", False),
            "pricing_model_defined": flags.get("pricing_model_defined", False),
            "market_positioning_clear": flags.get("market_positioning_clear", False),
            "value_addition_proven": flags.get("value_addition_proven", False),
            "gtm_strategy_defined": flags.get("gtm_strategy_defined", False),
            "viability_verified": flags.get("viability_verified", False),
            "scaling_feasible": flags.get("scaling_feasible", False),
            "risk_of_failure_identified": flags.get("risk_of_failure_identified", False),
        }
        
        # Extract risk assessment
        risk_assessment = result.get("risk_assessment", {})
        risk_assessment = {
            "market_risk_score": _validate_score(risk_assessment.get("market_risk_score", 0.0)),
            "demand_risk_score": _validate_score(risk_assessment.get("demand_risk_score", 0.0)),
            "pricing_risk_score": _validate_score(risk_assessment.get("pricing_risk_score", 0.0)),
            "go_to_market_risk_score": _validate_score(risk_assessment.get("go_to_market_risk_score", 0.0)),
            "scaling_risk_score": _validate_score(risk_assessment.get("scaling_risk_score", 0.0)),
            "overall_commercial_risk_score": _validate_score(risk_assessment.get("overall_commercial_risk_score", 0.0)),
        }
        
        # Extract section completeness
        section_completeness = result.get("section_completeness", {})
        section_completeness = {
            "commercial_section_present": _validate_score(section_completeness.get("commercial_section_present", 0.0)),
            "market_analysis_present": _validate_score(section_completeness.get("market_analysis_present", 0.0)),
            "pricing_section_present": _validate_score(section_completeness.get("pricing_section_present", 0.0)),
            "competitive_landscape_present": _validate_score(section_completeness.get("competitive_landscape_present", 0.0)),
            "scalability_section_present": _validate_score(section_completeness.get("scalability_section_present", 0.0)),
        }
        
        # Build decision data
        decision_data = {
            "sections_used": list(sections.keys()),
            "section_1_found": "1" in sections,
            "section_4_found": "4" in sections,
            "section_6_found": "6" in sections,
            "section_7_found": "7" in sections,
            "section_8_found": "8" in sections,
            "section_8_1_found": "8.1" in sections,
            "section_8_2_found": "8.2" in sections,
            "section_18_found": "18" in sections,
        }
        
        # Build weights (equal weights for all criteria - 1/6 each)
        weights = {
            "productization_feasibility_score": 0.1667,
            "market_positioning_score": 0.1667,
            "value_addition_score": 0.1667,
            "go_to_market_score": 0.1667,
            "techno_commercial_viability_score": 0.1667,
            "scalability_score": 0.1667,
        }
        
        # Build guideline mapping
        guideline_mapping = {
            "utilization_as_product_service": "productization_feasibility_score",
            "positioning_and_value_addition": "value_addition_score",
            "go_to_market_strategy": "go_to_market_score",
            "techno_commercial_assessment": "techno_commercial_viability_score",
            "upscale_potential": "scalability_score",
            "market_positioning": "market_positioning_score",
        }
        
        state["commercialization_result"] = {
            "score": commercialization_score,
            "subscores": subscores,
            "weights": weights,
            "guideline_mapping": guideline_mapping,
            "analysis": analysis,
            "commercial_metrics": commercial_metrics,
            "market_analysis": market_analysis,
            "scalability_analysis": scalability_analysis,
            "evidence": evidence,
            "flags": flags,
            "risk_assessment": risk_assessment,
            "section_completeness": section_completeness,
            "strengths": result.get("strengths", []),
            "weaknesses": result.get("weaknesses", []),
            "explanation": result.get("explanation", "Commercialization strategy analysis completed."),
            "confidence": 0.85,
            "decision_data": decision_data,
            "llm_raw_response": content,
        }
        
    except Exception as e:
        print(f"ERROR in commercialization_node: {e}")
        import traceback
        traceback.print_exc()
        
        state["commercialization_result"] = {
            "score": 0.0,
            "subscores": {
                "productization_feasibility_score": 0.0,
                "market_positioning_score": 0.0,
                "value_addition_score": 0.0,
                "go_to_market_score": 0.0,
                "techno_commercial_viability_score": 0.0,
                "scalability_score": 0.0,
            },
            "weights": {
                "productization_feasibility_score": 0.1667,
                "market_positioning_score": 0.1667,
                "value_addition_score": 0.1667,
                "go_to_market_score": 0.1667,
                "techno_commercial_viability_score": 0.1667,
                "scalability_score": 0.1667,
            },
            "guideline_mapping": {
                "utilization_as_product_service": "productization_feasibility_score",
                "positioning_and_value_addition": "value_addition_score",
                "go_to_market_strategy": "go_to_market_score",
                "techno_commercial_assessment": "techno_commercial_viability_score",
                "upscale_potential": "scalability_score",
                "market_positioning": "market_positioning_score",
            },
            "analysis": {
                "commercial_plan_summary": "",
                "productization_pathway": "",
                "target_customers": "",
                "unique_value_proposition": "",
                "pricing_strategy": "",
                "expected_unit_economics": "",
                "distribution_and_delivery_model": "",
                "manufacturing_or_production_plan": "",
                "partnership_strategy": "",
                "competitive_landscape_analysis": "",
                "barriers_to_adoption": "",
                "customer_acquisition_strategy": "",
                "regulatory_clearance_notes": "",
                "risk_of_market_failure": "",
            },
            "commercial_metrics": {
                "expected_price_per_unit": None,
                "estimated_cost_to_build": None,
                "gross_margin_percent": None,
                "payback_period_months": None,
                "market_penetration_target_percent": None,
                "breakeven_units": None,
                "year_1_revenue_estimate_crores": None,
                "year_3_revenue_estimate_crores": None,
                "cost_of_customer_acquisition_inr": None,
                "lifecycle_cost_reduction_percent_for_user": None,
            },
            "market_analysis": {
                "tam_total_addressable_market_crores": None,
                "sam_serviceable_available_market_crores": None,
                "som_serviceable_obtainable_market_crores": None,
                "competitor_list": [],
                "competitor_comparison": "",
                "differentiation_score": 0.0,
                "industry_trends": "",
                "regulation_impact": "",
                "procurement_readiness_in_sector": "",
            },
            "scalability_analysis": {
                "technical_scalability_score": 0.0,
                "manufacturing_scalability_score": 0.0,
                "deployment_scalability_score": 0.0,
                "economic_scalability_score": 0.0,
                "scaling_constraints": "",
                "multi_sector_applicability": "",
                "geographical_scalability": "",
            },
            "evidence": {
                "market_studies": [],
                "competitive_intelligence_sources": [],
                "user_interviews": [],
                "pilot_demonstration_results": [],
                "pricing_validation_data": [],
                "techno_economic_assessment_reports": [],
            },
            "flags": {
                "productization_path_clear": False,
                "pricing_model_defined": False,
                "market_positioning_clear": False,
                "value_addition_proven": False,
                "gtm_strategy_defined": False,
                "viability_verified": False,
                "scaling_feasible": False,
                "risk_of_failure_identified": False,
            },
            "risk_assessment": {
                "market_risk_score": 0.0,
                "demand_risk_score": 0.0,
                "pricing_risk_score": 0.0,
                "go_to_market_risk_score": 0.0,
                "scaling_risk_score": 0.0,
                "overall_commercial_risk_score": 0.0,
            },
            "section_completeness": {
                "commercial_section_present": 0.0,
                "market_analysis_present": 0.0,
                "pricing_section_present": 0.0,
                "competitive_landscape_present": 0.0,
                "scalability_section_present": 0.0,
            },
            "strengths": [],
            "weaknesses": [],
            "explanation": f"Error during commercialization analysis: {str(e)}",
            "confidence": 0.0,
        }
    
    return state

