"""Financial evaluation node with comprehensive compliance checking using LLM reasoning and rule-based validation."""

from typing import Dict, Any, Optional
import json
import re
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService
from services.evaluation.rules import FinancialRuleEngine, RuleSeverity
from services.knowledge import PolicyKnowledgeBase
from services.evaluation.financial_compliance import FinancialComplianceChecker
from services.evaluation.utils import (
    extract_financial_sections,
    extract_budget_from_section_9,
    extract_equipment_costs,
    build_financial_context,
)


def _build_explanation_from_compliance_report(llm_raw: str, compliance_report: Dict[str, Any], budget_total: float) -> str:
    """Build explanation from LLM analysis and compliance checks."""
    violations = compliance_report.get("violations", [])
    compliance_score = compliance_report.get("compliance_score", 0.5)
    financial_data = compliance_report.get("financial_data", {})
    
    explanation_parts = []
    
    # Extract meaningful explanation from LLM raw response
    if llm_raw and len(llm_raw) > 100:
        # Try to extract JSON and get reasoning from it
        import json
        import re
        
        # Try to find JSON in the response
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', llm_raw, re.DOTALL)
        if not json_match:
            json_match = re.search(r'(\{.*\})', llm_raw, re.DOTALL)
        
        if json_match:
            try:
                llm_data = json.loads(json_match.group(1))
                # Extract reasoning from various fields
                reasoning_parts = []
                
                # Get reasoning from capital expenditure
                cap_exp = llm_data.get("capital_expenditure", {})
                land_building = cap_exp.get("land_building", {})
                if land_building.get("reasoning"):
                    reasoning_parts.append(f"Land & Building: {land_building.get('reasoning', '')[:200]}")
                
                equipment = cap_exp.get("equipment", {})
                if equipment.get("reasoning"):
                    reasoning_parts.append(f"Equipment: {equipment.get('reasoning', '')[:200]}")
                
                # Get reasoning from revenue expenditure
                rev_exp = llm_data.get("revenue_expenditure", {})
                travel = rev_exp.get("travel", {})
                if travel.get("reasoning"):
                    reasoning_parts.append(f"Travel/TA: {travel.get('reasoning', '')[:200]}")
                
                contingency = rev_exp.get("contingency", {})
                if contingency.get("reasoning"):
                    reasoning_parts.append(f"Contingency: {contingency.get('reasoning', '')[:200]}")
                
                if reasoning_parts:
                    explanation_parts.append("\n".join(reasoning_parts))
                    
            except json.JSONDecodeError:
                pass
        
        # If we couldn't extract structured data, use first part of raw response
        if not explanation_parts and llm_raw:
            # Remove JSON markers and get text
            clean_text = re.sub(r'```json\s*', '', llm_raw)
            clean_text = re.sub(r'```\s*', '', clean_text)
            explanation_parts.append(clean_text[:1000] + "..." if len(clean_text) > 1000 else clean_text)
    
    # Add financial summary
    if budget_total > 0:
        explanation_parts.append(f"\n\nBudget Summary: Total budget requested is ₹{budget_total:,.0f} lakhs.")
        
        # Add breakdown if available
        capital_total = financial_data.get("capital_expenditure", {}).get("capital_total", {}).get("amount", 0)
        revenue_total = financial_data.get("revenue_expenditure", {}).get("revenue_total", {}).get("amount", 0)
        
        if capital_total > 0 or revenue_total > 0:
            explanation_parts.append(f"Capital Expenditure: ₹{capital_total:,.0f} lakhs. Revenue Expenditure: ₹{revenue_total:,.0f} lakhs.")
    
    # Add compliance summary
    if violations:
        explanation_parts.append(f"\n\nCompliance Issues Found: {len(violations)}")
        for i, violation in enumerate(violations[:5], 1):
            rule = violation.get('rule', 'N/A')
            severity = violation.get('severity', 'medium')
            value = violation.get('value', '')
            max_allowed = violation.get('max_allowed', '')
            
            issue_text = f"{i}. {rule} (Severity: {severity})"
            if value is not None and value != '':
                issue_text += f" - Current: {value}"
            if max_allowed is not None and max_allowed != '':
                issue_text += f", Max Allowed: {max_allowed}"
            
            explanation_parts.append(issue_text)
    else:
        explanation_parts.append("\n\nNo compliance violations found. Proposal appears to be compliant with financial guidelines.")
    
    # Add overall assessment
    if compliance_score >= 0.9:
        assessment = "The financial proposal demonstrates strong compliance with S&T-FIRST guidelines."
    elif compliance_score >= 0.7:
        assessment = "The financial proposal is generally compliant with minor issues that need attention."
    elif compliance_score >= 0.5:
        assessment = "The financial proposal has compliance issues that require review and clarification."
    else:
        assessment = "The financial proposal has significant compliance issues that need to be addressed."
    
    explanation_parts.append(f"\n\nOverall Assessment: {assessment} Compliance Score: {compliance_score:.2%}.")
    
    if explanation_parts:
        return "\n".join(explanation_parts)
    else:
        return f"Financial compliance analysis completed. Budget total: ₹{budget_total:,.0f} lakhs. Compliance score: {compliance_score:.2%}."


def _build_budget_assessment(financial_data: Dict[str, Any], budget_total: float) -> str:
    """Build budget assessment from financial data."""
    if budget_total > 0:
        return f"Budget assessment based on extracted financial data. Total budget: {budget_total:,.0f} lakhs. Budget breakdown analyzed for reasonableness and alignment with project scope."
    else:
        return "Budget assessment based on financial sections analysis. Budget totals extracted from compliance checks."


def _build_recommendations(violations: list, warnings: list) -> list:
    """Build recommendations from violations and warnings."""
    recommendations = []
    
    for violation in violations[:5]:
        rule = violation.get('rule', '')
        if rule:
            recommendations.append(f"Address: {rule}")
    
    for warning in warnings[:3]:
        rule = warning.get('rule', '')
        if rule:
            recommendations.append(f"Review: {rule}")
    
    if not recommendations:
        recommendations.append("Financial proposal appears compliant with guidelines.")
    
    return recommendations


def _ensure_dict_with_score(
    data: Dict[str, Any],
    default_score: float,
    default_assessment: str = "",
    default_is_appropriate: Optional[bool] = None,
    default_risks: Optional[list] = None,
) -> Dict[str, Any]:
    """Ensure a dictionary has a valid score and all required fields."""
    if not isinstance(data, dict):
        data = {}
    
    # Ensure score is a valid number
    score = data.get("score")
    if score is None or not isinstance(score, (int, float)):
        data["score"] = default_score
    else:
        data["score"] = max(0.0, min(1.0, float(score)))  # Clamp between 0 and 1
    
    # Ensure assessment exists
    if not data.get("assessment"):
        data["assessment"] = default_assessment
    
    # Set optional fields if provided
    if default_is_appropriate is not None and "is_appropriate" not in data:
        data["is_appropriate"] = default_is_appropriate
    
    if default_risks is not None and "risks" not in data:
        data["risks"] = default_risks
    
    return data


def financial_node(state: EvaluationState) -> EvaluationState:
    """Financial compliance node with LLM reasoning and rule-based validation."""
    try:
        proposal_text = state.get("proposal_text", "")
        
        # Step 1: Get parser output
        parser_output = state.get("parser_output", {})
        
        # Try to retrieve from Qdrant if not in state
        if not parser_output:
            try:
                from services.vectorstore import QdrantManager
                proposal_id = state.get("proposal_id", "")
                if proposal_id:
                    qdrant_manager = QdrantManager(collection_name="proposals")
                    parser_data = qdrant_manager.get_document_metadata(proposal_id)
                    if parser_data and parser_data.get("parser_output"):
                        parser_output = parser_data["parser_output"]
                        print(f"DEBUG financial_node: [OK] Retrieved parser_output from Qdrant")
            except Exception as e:
                print(f"WARNING: Could not retrieve parser_output from Qdrant: {e}")
        
        if not parser_output:
            # Fallback to old method
            print(f"DEBUG financial_node: [WARNING] No parser_output available, using fallback method")
            return _financial_node_fallback(state)
        
        # Step 2: Run comprehensive compliance check
        print(f"DEBUG financial_node: Running comprehensive financial compliance check...")
        compliance_checker = FinancialComplianceChecker()
        compliance_report = compliance_checker.check_compliance(parser_output)
        
        # Step 3: Extract results and build response
        financial_data = compliance_report.get("financial_data", {})
        llm_analysis = compliance_report.get("llm_analysis", {})
        compliance_checks = compliance_report.get("compliance_checks", {})
        violations = compliance_report.get("violations", [])
        warnings = compliance_report.get("warnings", [])
        compliance_score = compliance_report.get("compliance_score", 0.5)
        sections_processed = compliance_report.get("sections_processed", {})
        
        # Calculate budget total from financial data
        capital_exp = financial_data.get("capital_expenditure", {})
        revenue_exp = financial_data.get("revenue_expenditure", {})
        
        capital_total = capital_exp.get("capital_total", {}).get("amount", 0)
        revenue_total = revenue_exp.get("revenue_total", {}).get("amount", 0)
        contingency = revenue_exp.get("contingency", {}).get("amount", 0)
        overheads = revenue_exp.get("overheads", {}).get("amount", 0)
        taxes = revenue_exp.get("taxes", {}).get("amount", 0)
        
        budget_total = capital_total + revenue_total + contingency + overheads + taxes
        grand_total_data = financial_data.get("grand_total", {})
        if grand_total_data.get("amount", 0) > budget_total:
            budget_total = grand_total_data.get("amount", 0)
        
        # Build budget breakdown
        budget_breakdown = {
            "land_building": capital_exp.get("land_building", {}).get("amount", 0),
            "equipment": capital_exp.get("equipment", {}).get("amount", 0),
            "capital_total": capital_total,
            "salaries": revenue_exp.get("salaries", {}).get("amount", 0),
            "consumables": revenue_exp.get("consumables", {}).get("amount", 0),
            "travel": revenue_exp.get("travel", {}).get("amount", 0),
            "workshops": revenue_exp.get("workshops", {}).get("amount", 0),
            "revenue_total": revenue_total,
            "contingency": contingency,
            "overheads": overheads,
            "taxes": taxes,
        }
        
        # Determine financial compatibility status
        if compliance_score >= 0.9 and not violations:
            compatibility_status = "compatible"
        elif compliance_score >= 0.7:
            compatibility_status = "moderately compatible"
        elif compliance_score >= 0.5:
            compatibility_status = "needs review"
        else:
            compatibility_status = "incompatible"
        
        # Build explanation
        llm_raw = llm_analysis.get("llm_raw_response", "")
        explanation = _build_explanation_from_compliance_report(llm_raw, compliance_report, budget_total)
        
        # Build decision data
        decision_data = {
            "financial_data": financial_data,
            "compliance_checks": compliance_checks,
            "violations": violations,
            "warnings": warnings,
            "sections_processed": sections_processed,
        }
        
        # Build sections processing summary with detailed info
        sections_processing_summary = {
            "sections_found": list(sections_processed.keys()) if sections_processed else [],
            "sections_missing": [],
            "section_details": sections_processed,
        }
        
        # Determine missing sections
        expected_sections = ["section_9", "section_10", "section_11", "section_12", "section_13", "section_14", "section_15"]
        found_sections = set(sections_processed.keys()) if sections_processed else set()
        sections_processing_summary["sections_missing"] = [s for s in expected_sections if s not in found_sections]
        
        # Build final result
        state["financial_result"] = {
            "financial_score": compliance_score,
            "financial_compatibility": compatibility_status,
            "compliance_score": compliance_score,
            "budget_total": budget_total,
            "budget_breakdown": budget_breakdown,
            "sections_processed": sections_processing_summary,
            "compliance_checks": {
                "violations_count": len(violations),
                "warnings_count": len(warnings),
                "status": "compliant" if not violations else "non-compliant",
            },
            "rule_violations": [
                {
                    "rule_name": v.get("rule", "N/A"),
                    "severity": v.get("severity", "medium"),
                    "message": v.get("rule", "N/A"),
                    "section": v.get("citation", []),
                }
                for v in violations
            ],
            "red_flags": [f"{v.get('rule', 'N/A')}" for v in violations],
            "budget_assessment": _build_budget_assessment(financial_data, budget_total),
            "budget_reasonableness": {
                "score": compliance_score,
                "assessment": f"Budget reasonableness assessed based on compliance checks. Compliance score: {compliance_score:.2%}.",
                "is_appropriate": compliance_score >= 0.7,
            },
            "financial_feasibility": {
                "score": compliance_score,
                "assessment": f"Financial feasibility assessed based on compliance checks and LLM analysis.",
                "risks": [v.get("rule", "") for v in violations[:5]],
            },
            "compliance_status": "compliant" if compliance_score >= 0.9 and not violations else ("needs review" if compliance_score >= 0.7 else "non-compliant"),
            "recommendations": _build_recommendations(violations, warnings),
            "explanation": explanation,
            "confidence": 0.9 if not violations else 0.7,
            "score": compliance_score,
            "decision_data": decision_data,
            "llm_raw_response": llm_raw,
        }
        
        print(f"DEBUG financial_node: [OK] Compliance check complete - score: {compliance_score:.2%}, violations: {len(violations)}, budget_total: {budget_total}")
        
    except Exception as e:
        print(f"ERROR in financial_node: {e}")
        import traceback
        traceback.print_exc()
        # Fallback to old method on error
        return _financial_node_fallback(state)
    
    return state


def _financial_node_fallback(state: EvaluationState) -> EvaluationState:
    """Fallback to original financial node implementation if new system fails."""
    # This is the original implementation - keeping as fallback
    budget_data = {}
    financial_context = ""
    sections_processed = {}  # Track which sections were found and processed
    
    if "parser_output" in state and state["parser_output"]:
        parser_output = state["parser_output"]
        print(f"DEBUG financial_node: [OK] Found parser output, extracting financial sections")
        print(f"DEBUG financial_node: Parser output type: {type(parser_output)}")
        print(f"DEBUG financial_node: Parser output keys: {list(parser_output.keys()) if isinstance(parser_output, dict) else 'Not a dict'}")
        
        # Check if parser_output has sections
        if isinstance(parser_output, dict):
            if "sections" in parser_output:
                print(f"DEBUG financial_node: Found 'sections' key with {len(parser_output.get('sections', []))} sections")
            else:
                print(f"DEBUG financial_node: No 'sections' key found. Available keys: {list(parser_output.keys())[:10]}")
        
        # Extract financial sections
        financial_sections = extract_financial_sections(parser_output)
        print(f"DEBUG financial_node: Extracted financial sections: {list(financial_sections.keys())}")
        sections_found = [k for k, v in financial_sections.items() if v is not None]
        print(f"DEBUG financial_node: Sections found: {sections_found}")
        
        if not sections_found:
            print(f"DEBUG financial_node: [WARNING] No financial sections extracted from parser_output!")
            print(f"DEBUG financial_node: Parser output sample (first 500 chars): {str(parser_output)[:500]}")
        
        # Track section processing
        section_9 = financial_sections.get("section_9")
        if section_9:
            sections_processed["section_9"] = {
                "found": True,
                "title": section_9.get("title", "Section 9"),
                "has_tables": len(section_9.get("tables", [])) > 0,
                "has_text": len(section_9.get("text", "")) > 0,
            }
            budget_data = extract_budget_from_section_9(section_9)
            sections_processed["section_9"]["budget_extracted"] = budget_data.get("budget_total", 0) > 0
            sections_processed["section_9"]["budget_total"] = budget_data.get("budget_total", 0)
            print(f"DEBUG financial_node: Extracted budget_total: {budget_data.get('budget_total', 0)}")
        else:
            sections_processed["section_9"] = {"found": False}
        
        # Extract equipment costs from section 13
        section_13 = financial_sections.get("section_13")
        equipment_data = {}
        if section_13:
            sections_processed["section_13"] = {
                "found": True,
                "title": section_13.get("title", "Section 13"),
                "has_tables": len(section_13.get("tables", [])) > 0,
                "has_text": len(section_13.get("text", "")) > 0,
            }
            equipment_data = extract_equipment_costs(section_13)
            sections_processed["section_13"]["equipment_total"] = equipment_data.get("total", 0)
            sections_processed["section_13"]["equipment_items_count"] = len(equipment_data.get("items", []))
            # Add equipment cost to budget breakdown
            if equipment_data.get("total", 0) > 0:
                budget_data.setdefault("budget_breakdown", {})["equipment"] = equipment_data["total"]
        else:
            sections_processed["section_13"] = {"found": False}
        
        # Track other sections
        section_10 = financial_sections.get("section_10")
        sections_processed["section_10"] = {
            "found": section_10 is not None,
            "title": section_10.get("title", "Section 10") if section_10 else None,
            "has_text": len(section_10.get("text", "")) > 0 if section_10 else False,
        }
        
        section_11 = financial_sections.get("section_11")
        sections_processed["section_11"] = {
            "found": section_11 is not None,
            "title": section_11.get("title", "Section 11") if section_11 else None,
            "has_text": len(section_11.get("text", "")) > 0 if section_11 else False,
        }
        
        section_12 = financial_sections.get("section_12")
        sections_processed["section_12"] = {
            "found": section_12 is not None,
            "title": section_12.get("title", "Section 12") if section_12 else None,
            "has_text": len(section_12.get("text", "")) > 0 if section_12 else False,
        }
        
        section_14 = financial_sections.get("section_14")
        sections_processed["section_14"] = {
            "found": section_14 is not None,
            "title": section_14.get("title", "Section 14") if section_14 else None,
            "has_text": len(section_14.get("text", "")) > 0 if section_14 else False,
        }
        
        section_15 = financial_sections.get("section_15")
        consumables_total = 0
        if section_15:
            sections_processed["section_15"] = {
                "found": True,
                "title": section_15.get("title", "Section 15"),
                "has_tables": len(section_15.get("tables", [])) > 0,
                "has_text": len(section_15.get("text", "")) > 0,
            }
            # Extract consumables total from section 15
            text = section_15.get("text", "")
            # Look for "Total Consumables" pattern
            match = re.search(r'Total Consumables[^\d]*(\d+\.?\d*)', text, re.IGNORECASE)
            if match:
                consumables_total = float(match.group(1))
            sections_processed["section_15"]["consumables_total"] = consumables_total
            # Add consumables to budget breakdown
            if consumables_total > 0:
                budget_data.setdefault("budget_breakdown", {})["consumables"] = consumables_total
        else:
            sections_processed["section_15"] = {"found": False}
        
        # Build comprehensive financial context
        financial_context = build_financial_context(financial_sections)
        print(f"DEBUG financial_node: Built financial context ({len(financial_context)} chars)")
        print(f"DEBUG financial_node: Sections processed: {sections_processed}")
    else:
        print(f"DEBUG financial_node: [WARNING] No parser_output in state. State keys: {list(state.keys())}")
        financial_sections = {}
        # Initialize empty sections_processed for all expected sections
        for section_id in ["section_9", "section_10", "section_11", "section_12", "section_13", "section_14", "section_15"]:
            sections_processed[section_id] = {"found": False}
        financial_context = ""
    
    # Priority 2: Fallback to extracted_sections if parser output not available
    if not budget_data.get("budget_total") and "extracted_sections" in state and state["extracted_sections"]:
        sections = state["extracted_sections"]
        budget_data = {
            "budget_total": sections.get("budget_total", 0),
            "budget_breakdown": sections.get("budget_breakdown", {}),
        }
    
    # Priority 3: Extract from proposal text using LLM if still no data
    if not budget_data.get("budget_total"):
        print(f"DEBUG financial_node: No budget data from sections, trying LLM extraction")
        # Use LLM to extract budget information
        llm_service = VertexAIService()
        llm = llm_service.get_llm()
        proposal_text = state.get("proposal_text", "")
        
        extract_prompt = f"""Extract financial information from this proposal.

Proposal:
{proposal_text[:3000]}

Extract and return a JSON object with:
- budget_total: float (total budget requested)
- budget_breakdown: dict with keys: equipment, manpower, overhead, travel, consumables, other

Return only valid JSON."""
        
        try:
            extract_response = llm.invoke(extract_prompt)
            extract_content = extract_response.content if hasattr(extract_response, "content") else str(extract_response)
            json_match = re.search(r'\{.*\}', extract_content, re.DOTALL)
            if json_match:
                extracted = json.loads(json_match.group())
                budget_data = {
                    "budget_total": extracted.get("budget_total", 0),
                    "budget_breakdown": extracted.get("budget_breakdown", {}),
                }
        except Exception as e:
            print(f"Error extracting budget: {e}")
    
    # Run rule engine validation
    rule_engine = FinancialRuleEngine()
    violations = rule_engine.validate(budget_data)
    
    # Get policy compliance context
    policy_kb = PolicyKnowledgeBase()
    compliance_query = "financial guidelines budget overhead equipment manpower S&T compliance"
    policy_context = policy_kb.get_compliance_context(compliance_query, sources=["S&T", "MoC", "CIL"])
    
    # Categorize violations
    errors = rule_engine.get_violations_by_severity(violations, RuleSeverity.ERROR)
    warnings = rule_engine.get_violations_by_severity(violations, RuleSeverity.WARNING)
    info = rule_engine.get_violations_by_severity(violations, RuleSeverity.INFO)
    
    # Calculate financial score based on violations
    # Start with 1.0, deduct for violations
    financial_score = 1.0
    if errors:
        financial_score -= len(errors) * 0.2  # -0.2 per error
    if warnings:
        financial_score -= len(warnings) * 0.1  # -0.1 per warning
    
    financial_score = max(0.0, min(1.0, financial_score))  # Clamp between 0 and 1
    
    # Build red flags list
    red_flags = []
    for violation in errors + warnings:
        red_flags.append(f"{violation.rule_name}: {violation.message}")
    
    # Enhanced LLM analysis with policy context
    budget_total = budget_data.get('budget_total', 0) or 0
    budget_breakdown = budget_data.get('budget_breakdown', {}) or {}
    
    # Build comprehensive financial sections data for LLM - include full section texts
    financial_sections_data = ""
    if financial_sections:
            financial_sections_data = "\n\n=== FINANCIAL SECTIONS FROM PARSER OUTPUT (JSON) ===\n\n"
            
            for section_key in ["section_9", "section_10", "section_11", "section_12", "section_13", "section_14", "section_15"]:
                section = financial_sections.get(section_key)
                if section:
                    section_id = section_key.replace("section_", "Section ")
                    title = section.get("title", "")
                    text = section.get("text", "")
                    tables = section.get("tables", [])
                    
                    financial_sections_data += f"\n--- {section_id.upper()}: {title} ---\n"
                    financial_sections_data += f"Text Content:\n{text}\n"
                    
                    if tables:
                        financial_sections_data += f"\nTables ({len(tables)} table(s)):\n"
                        for i, table in enumerate(tables, 1):
                            table_data = table.get("data", [])
                            if table_data:
                                financial_sections_data += f"\nTable {i}:\n"
                                # Include table data as formatted text
                                for row in table_data[:10]:  # Limit to first 10 rows
                                    financial_sections_data += " | ".join(str(cell) for cell in row) + "\n"
                                if len(table_data) > 10:
                                    financial_sections_data += f"... ({len(table_data) - 10} more rows)\n"
                    financial_sections_data += "\n"
    
    # Build sections summary for display
    sections_summary = ""
    if sections_processed:
        found_sections = [f"Section {sid.replace('section_', '')}" for sid, data in sections_processed.items() if data.get("found")]
        sections_summary = f"""
Sections Processed: {', '.join(found_sections) if found_sections else 'None found'}
- Section 9 (Budget): {'✓ Found' if sections_processed.get('section_9', {}).get('found') else '✗ Not found'} - Budget Total: {sections_processed.get('section_9', {}).get('budget_total', 0):,.0f} lakhs
- Section 10 (Phasing): {'✓ Found' if sections_processed.get('section_10', {}).get('found') else '✗ Not found'}
- Section 11 (Land & Building): {'✓ Found' if sections_processed.get('section_11', {}).get('found') else '✗ Not found'}
- Section 12 (Land & Building Justification): {'✓ Found' if sections_processed.get('section_12', {}).get('found') else '✗ Not found'}
- Section 13 (Equipment): {'✓ Found' if sections_processed.get('section_13', {}).get('found') else '✗ Not found'} - Equipment Total: {sections_processed.get('section_13', {}).get('equipment_total', 0):,.0f} lakhs
- Section 14 (Equipment Justification): {'✓ Found' if sections_processed.get('section_14', {}).get('found') else '✗ Not found'}
- Section 15 (Consumables): {'✓ Found' if sections_processed.get('section_15', {}).get('found') else '✗ Not found'} - Consumables Total: {sections_processed.get('section_15', {}).get('consumables_total', 0):,.0f} lakhs
"""
    
    llm_service = VertexAIService()
    llm = llm_service.get_llm()
    proposal_text = state.get("proposal_text", "")
    
    analysis_prompt = f"""Analyze the financial aspects and COMPATIBILITY of this proposal considering S&T/MoC/CIL guidelines.

CRITICAL: You MUST analyze the financial sections provided below from the parser output JSON. These sections contain the actual financial data from the proposal document. Extract ALL financial information directly from these sections.

Proposal Context:
{proposal_text[:1000] if not financial_sections_data else proposal_text[:500]}

=== FINANCIAL SECTIONS FROM PARSER OUTPUT (USE THESE FOR ANALYSIS) ===
{financial_sections_data if financial_sections_data else "No financial sections found in parser output."}

=== SECTIONS SUMMARY ===
{sections_summary}

=== EXTRACTED BUDGET INFORMATION ===
Total: {budget_total:,.0f} (Rs. in lakhs)
Breakdown: {json.dumps(budget_breakdown, indent=2)}

Note: If budget_total is 0, you MUST extract budget information directly from Section 9 text and tables. Look for "Total", "Grand Total", amounts in lakhs, etc.

=== POLICY GUIDELINES ===
{policy_context[:1000] if policy_context else "No policy guidelines available"}

=== RULE VIOLATIONS ===
{chr(10).join([f"- {v.severity.value.upper()}: {v.message}" for v in violations]) if violations else "None"}

INSTRUCTIONS: Provide a comprehensive financial COMPATIBILITY analysis based on:

1. Section 9 - Extract budget breakdown from tables/text. If no explicit total, calculate from subsections (9.1-9.12). Look for amounts in lakhs.
2. Section 10 - Analyze phasing of fund requirements across years.
3. Section 11 - Review land & building outlay (if any).
4. Section 12 - Review justification for land & building requirements.
5. Section 13 - Extract equipment costs from tables/text. Sum all equipment items.
6. Section 14 - Review equipment justification.
7. Section 15 - Extract consumables costs from tables/text. Look for "Total Consumables".

For EACH section, extract:
- Budget amounts (in lakhs)
- Breakdown by category
- Any financial commitments or outlays

Then assess:
8. Overall financial feasibility and compatibility with S&T-FIRST guidelines
9. Budget reasonableness - is the budget appropriate for the scope?
10. Compliance with financial guidelines (overhead limits, equipment norms, etc.)
11. Risk assessment - any financial risks?
12. Recommendations for improvement

Return a JSON object with:
- financial_score: float (0.0-1.0) - overall financial compatibility score
- financial_compatibility: string (compatible/moderately compatible/incompatible/needs review)
- budget_assessment: string (2-3 sentences about budget reasonableness)
- compliance_status: string (compliant/non-compliant/needs clarification)
- budget_reasonableness: dict with:
    - score: float (0.0-1.0)
    - assessment: string
    - is_appropriate: boolean
- financial_feasibility: dict with:
    - score: float (0.0-1.0)
    - assessment: string
    - risks: list of strings
- recommendations: list of strings
- explanation: string (detailed explanation of financial compatibility)"""

    response = llm.invoke(analysis_prompt)
    content = response.content if hasattr(response, "content") else str(response)
    
    json_match = re.search(r'\{.*\}', content, re.DOTALL)
    if json_match:
        try:
            llm_result = json.loads(json_match.group())
        except json.JSONDecodeError:
            llm_result = {}
    else:
        llm_result = {}
        
        # If JSON parsing failed, try to extract information from raw text
        if not llm_result and content:
            # Try to extract score from text
            score_match = re.search(r'financial[_\s]score["\s:]*(\d+\.?\d*)', content, re.IGNORECASE)
            if score_match:
                llm_result["financial_score"] = float(score_match.group(1))
            
            # Try to extract compatibility status
            compat_match = re.search(r'financial[_\s]compatibility["\s:]*["\']?([^"\']+)["\']?', content, re.IGNORECASE)
            if compat_match:
                llm_result["financial_compatibility"] = compat_match.group(1).strip()
            
            # Use the raw content as explanation
            llm_result["explanation"] = content[:500]
        
        # Ensure all required fields exist with proper defaults
        # If LLM didn't provide data, infer from sections and budget data
        financial_score_value = llm_result.get("financial_score")
        if financial_score_value is None or not isinstance(financial_score_value, (int, float)):
            # Infer score based on available data
            if budget_total > 0:
                llm_result["financial_score"] = 0.7  # Default moderate score if budget exists
            elif financial_context:
                llm_result["financial_score"] = 0.6  # Lower score if only context available
            else:
                llm_result["financial_score"] = 0.5  # Lowest score if no data
        else:
            # Ensure it's a valid number between 0 and 1
            llm_result["financial_score"] = max(0.0, min(1.0, float(financial_score_value)))
        
        if not llm_result.get("financial_compatibility"):
            # Infer compatibility from available sections
            sections_found_count = sum(1 for sid, data in sections_processed.items() if data.get("found"))
            if sections_found_count >= 5:
                llm_result["financial_compatibility"] = "moderately compatible"
            elif sections_found_count >= 3:
                llm_result["financial_compatibility"] = "needs review"
            else:
                llm_result["financial_compatibility"] = "needs review"
        
        if not llm_result.get("budget_reasonableness"):
            llm_result["budget_reasonableness"] = {
                "score": 0.7 if budget_total > 0 else 0.5,
                "assessment": f"Budget analysis based on {'extracted budget data' if budget_total > 0 else 'available financial sections'}. Total budget: {budget_total:,.0f} lakhs." if budget_total > 0 else "Budget reasonableness to be assessed from financial sections provided.",
                "is_appropriate": True if budget_total > 0 else None,
            }
        else:
            # Ensure budget_reasonableness has all required fields
            if not isinstance(llm_result["budget_reasonableness"], dict):
                llm_result["budget_reasonableness"] = {}
            llm_result["budget_reasonableness"].setdefault("score", 0.7)
            llm_result["budget_reasonableness"].setdefault("assessment", "Budget reasonableness assessed from available data.")
            llm_result["budget_reasonableness"].setdefault("is_appropriate", True)
        
        if not llm_result.get("financial_feasibility"):
            llm_result["financial_feasibility"] = {
                "score": 0.7 if budget_total > 0 else 0.6,
                "assessment": f"Financial feasibility analysis based on {'budget data and ' if budget_total > 0 else ''}available financial sections (9-15).",
                "risks": [] if budget_total > 0 else ["Limited budget data available - analysis based on sections only"],
            }
        else:
            # Ensure financial_feasibility has all required fields
            if not isinstance(llm_result["financial_feasibility"], dict):
                llm_result["financial_feasibility"] = {}
            llm_result["financial_feasibility"].setdefault("score", 0.7)
            llm_result["financial_feasibility"].setdefault("assessment", "Financial feasibility assessed.")
            llm_result["financial_feasibility"].setdefault("risks", [])
        
        if not llm_result.get("compliance_status"):
            compliance_status = "compliant" if not errors else "non-compliant"
            if warnings:
                compliance_status = "needs clarification"
            llm_result["compliance_status"] = compliance_status
        
        # Ensure explanation is always set and meaningful
        explanation = llm_result.get("explanation", "").strip()
        sections_list = ", ".join([f"Section {sid.replace('section_', '')}" for sid, data in sections_processed.items() if data.get("found")])
        
        if not explanation or len(explanation) < 50:
            if sections_list:
                explanation = f"Financial analysis completed based on {sections_list}. {'Budget total: ' + str(budget_total) + ' lakhs. ' if budget_total > 0 else 'Analyzed financial sections to determine compatibility. '}Financial compatibility: {llm_result.get('financial_compatibility', 'needs review')}. Analysis considered budget breakdown, equipment costs, consumables, phasing, and compliance with S&T-FIRST guidelines."
            else:
                explanation = f"Financial analysis completed. Budget total: {budget_total:,.0f} lakhs. Financial compatibility: {llm_result.get('financial_compatibility', 'needs review')}. {'Analysis based on available financial sections.' if financial_context else 'Limited financial data available.'}"
        elif sections_list and sections_list not in explanation:
            # Enhance existing explanation with section info
            explanation = f"{explanation} Analysis based on {sections_list}."
        
        llm_result["explanation"] = explanation
        
        if not llm_result.get("budget_assessment"):
            if budget_total > 0:
                llm_result["budget_assessment"] = f"Budget assessment based on extracted budget data from Section 9. Total: {budget_total:,.0f} lakhs. Budget breakdown analyzed for reasonableness and alignment with project scope."
            else:
                sections_found = [sid.replace('section_', '') for sid, data in sections_processed.items() if data.get("found")]
                llm_result["budget_assessment"] = f"Budget assessment based on financial sections analysis. Sections analyzed: {', '.join(sections_found) if sections_found else 'None'}. Budget totals to be extracted from Section 9 tables/text."
        
        if not llm_result.get("recommendations"):
            llm_result["recommendations"] = []
        
        # Combine rule engine results with LLM analysis
        # Use LLM score if available, otherwise use rule-based score
        final_score = llm_result.get("financial_score") or financial_score
        # Ensure final_score is a valid number
        if final_score is None or not isinstance(final_score, (int, float)):
            final_score = 0.6  # Default score
        final_score = max(0.0, min(1.0, float(final_score)))  # Ensure it's between 0 and 1
        
        # Build sections processing summary
        sections_processing_summary = {
            "sections_found": [sid for sid, data in sections_processed.items() if data.get("found")],
            "sections_missing": [sid for sid, data in sections_processed.items() if not data.get("found")],
            "section_details": sections_processed,
        }
        
        # Build decision data
        decision_data_sections = {}
        for section_key in ["section_9", "section_10", "section_11", "section_12", "section_13", "section_14", "section_15"]:
            section_data = financial_sections.get(section_key)
            section_processed = sections_processed.get(section_key, {})
            if section_data or section_processed:
                decision_data_sections[section_key] = {
                    "found": section_processed.get("found", False),
                    "title": section_processed.get("title") or section_data.get("title") if section_data else None,
                    "text_preview": (section_data.get("text", "")[:300] + "...") if section_data and section_data.get("text") else None,
                }
        
        decision_data = {
            "sections_used": decision_data_sections,
            "budget_data_extracted": budget_data,
            "financial_context_preview": financial_context[:500] + "..." if len(financial_context) > 500 else financial_context,
            "financial_sections_data_preview": financial_sections_data[:1000] + "..." if len(financial_sections_data) > 1000 else financial_sections_data,
            "policy_context_preview": policy_context[:300] + "..." if policy_context and len(policy_context) > 300 else policy_context,
        }
        
        # Ensure budget_total is always a number
        budget_total_final = float(budget_data.get("budget_total", 0) or 0)
        
        # Ensure all scores are valid numbers
        budget_reasonableness_final = _ensure_dict_with_score(
            llm_result.get("budget_reasonableness", {}),
            default_score=0.7 if budget_total_final > 0 else 0.6,
            default_assessment=f"Budget reasonableness assessment based on {'extracted budget data' if budget_total_final > 0 else 'available financial sections'}. Total budget: {budget_total_final:,.0f} lakhs." if budget_total_final > 0 else "Budget reasonableness assessment based on available financial sections.",
            default_is_appropriate=True if budget_total_final > 0 else None,
        )
        
        financial_feasibility_final = _ensure_dict_with_score(
            llm_result.get("financial_feasibility", {}),
            default_score=0.7 if budget_total_final > 0 else 0.6,
            default_assessment=f"Financial feasibility analysis based on {'budget data and ' if budget_total_final > 0 else ''}available financial sections (9-15).",
            default_risks=[] if budget_total_final > 0 else ["Limited budget data available - analysis based on sections only"],
        )
        
        # Ensure explanation is always set
        explanation_final = llm_result.get("explanation", "").strip()
        if not explanation_final or len(explanation_final) < 50:
            sections_list = ", ".join([f"Section {sid.replace('section_', '')}" for sid, data in sections_processed.items() if data.get("found")])
            if sections_list:
                explanation_final = f"Financial analysis completed based on {sections_list}. {'Budget total: ' + str(budget_total_final) + ' lakhs. ' if budget_total_final > 0 else 'Analyzed financial sections to determine compatibility. '}Financial compatibility: {llm_result.get('financial_compatibility', 'needs review')}. Analysis considered budget breakdown, equipment costs, consumables, phasing, and compliance with S&T-FIRST guidelines."
            else:
                explanation_final = f"Financial analysis completed. Budget total: {budget_total_final:,.0f} lakhs. Financial compatibility: {llm_result.get('financial_compatibility', 'needs review')}. {'Analysis based on available financial sections.' if financial_context else 'Limited financial data available.'}"
        
        state["financial_result"] = {
            "financial_score": final_score,
            "financial_compatibility": llm_result.get("financial_compatibility", "needs review"),
            "budget_total": budget_total_final,
            "budget_breakdown": budget_data.get("budget_breakdown", {}),
            "sections_processed": sections_processing_summary,  # Show which sections were processed
            "red_flags": red_flags,
            "rule_violations": [
                {
                    "rule_name": v.rule_name,
                    "severity": v.severity.value,
                    "message": v.message,
                    "section": v.section,
                }
                for v in violations
            ],
            "compliance_checks": {
                "errors": len(errors),
                "warnings": len(warnings),
                "info": len(info),
                "status": "compliant" if not errors else "non-compliant",
            },
            "budget_assessment": llm_result.get("budget_assessment", "") or f"Budget assessment based on {'extracted data' if budget_total_final > 0 else 'financial sections'}.",
            "budget_reasonableness": budget_reasonableness_final,
            "financial_feasibility": financial_feasibility_final,
            "compliance_status": llm_result.get("compliance_status", "") or ("compliant" if not errors else "non-compliant"),
            "recommendations": llm_result.get("recommendations", []) or [],
            "explanation": explanation_final,
            "confidence": 0.85 if not violations else 0.7,
            "score": final_score,  # For scoring service
            "decision_data": decision_data,  # Data used for decision
            "llm_raw_response": content,  # Raw LLM response
        }
        
        print(f"DEBUG financial_node: Final result - financial_score: {final_score}, budget_total: {budget_total_final}, budget_reasonableness.score: {budget_reasonableness_final.get('score')}, financial_feasibility.score: {financial_feasibility_final.get('score')}")
    
    return state

