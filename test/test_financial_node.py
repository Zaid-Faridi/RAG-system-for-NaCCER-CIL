"""Test file for financial node - individual testing and refinement."""

import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.evaluation.nodes.financial_node import financial_node
from services.evaluation.financial_compliance import FinancialComplianceChecker
from services.evaluation.state import EvaluationState
from services.evaluation.utils.financial_extractor import extract_financial_sections


def load_parser_output():
    """Load parser output from test file."""
    parser_output_path = Path("test/document_parser/parser_output.json")
    if not parser_output_path.exists():
        print(f"ERROR: Parser output file not found at {parser_output_path}")
        return None
    
    with open(parser_output_path, 'r', encoding='utf-8') as f:
        parser_output = json.load(f)
    
    print(f"[OK] Loaded parser output with {len(parser_output.get('sections', []))} sections")
    return parser_output


def test_financial_sections_extraction(parser_output):
    """Test financial sections extraction."""
    print("\n" + "=" * 60)
    print("TEST 1: Financial Sections Extraction")
    print("=" * 60)
    
    financial_sections = extract_financial_sections(parser_output)
    
    print(f"\nFinancial sections found:")
    for key, section in financial_sections.items():
        if section:
            title = section.get("title", "N/A")
            # Clean title for Windows console
            title_clean = title.encode('ascii', 'ignore').decode('ascii') if title else "N/A"
            text_len = len(section.get("text", ""))
            tables_count = len(section.get("tables", []))
            print(f"  [OK] {key}: {title_clean[:50]}... ({text_len} chars, {tables_count} tables)")
        else:
            print(f"  [NOT FOUND] {key}: Not found")
    
    return financial_sections


def test_compliance_checker(parser_output):
    """Test the financial compliance checker."""
    print("\n" + "=" * 60)
    print("TEST 2: Financial Compliance Checker")
    print("=" * 60)
    
    try:
        compliance_checker = FinancialComplianceChecker()
        print("[OK] Compliance checker initialized")
        
        print("\nRunning compliance check...")
        compliance_report = compliance_checker.check_compliance(parser_output)
        
        print(f"\nCompliance Report:")
        print(f"  - Compliance Score: {compliance_report.get('compliance_score', 'N/A')}")
        print(f"  - Violations: {len(compliance_report.get('violations', []))}")
        print(f"  - Warnings: {len(compliance_report.get('warnings', []))}")
        
        financial_data = compliance_report.get("financial_data", {})
        print(f"\nFinancial Data Extracted:")
        print(f"  - Capital Expenditure: {bool(financial_data.get('capital_expenditure'))}")
        print(f"  - Revenue Expenditure: {bool(financial_data.get('revenue_expenditure'))}")
        print(f"  - Grand Total: {financial_data.get('grand_total', {}).get('amount', 'N/A')}")
        
        llm_analysis = compliance_report.get("llm_analysis", {})
        llm_raw = llm_analysis.get("llm_raw_response", "")
        print(f"\nLLM Analysis:")
        print(f"  - Raw response length: {len(llm_raw)} chars")
        if llm_raw:
            print(f"  - First 200 chars: {llm_raw[:200]}...")
        
        extracted_data = llm_analysis.get("extracted_data", {})
        print(f"\nExtracted Data:")
        if extracted_data:
            print(f"  - Keys: {list(extracted_data.keys())}")
        else:
            print(f"  - [ERROR] No data extracted!")
        
        sections_processed = compliance_report.get("sections_processed", {})
        print(f"\nSections Processed:")
        if sections_processed:
            print(f"  - Sections: {list(sections_processed.keys())}")
        else:
            print(f"  - [ERROR] No sections processed!")
        
        return compliance_report
        
    except Exception as e:
        print(f"[ERROR] ERROR in compliance checker: {e}")
        import traceback
        traceback.print_exc()
        return None


def test_financial_node(parser_output):
    """Test the full financial node."""
    print("\n" + "=" * 60)
    print("TEST 3: Full Financial Node")
    print("=" * 60)
    
    # Build evaluation state
    state: EvaluationState = {
        "proposal_id": "test-proposal-123",
        "proposal_text": "Test proposal text for financial analysis.",
        "parser_output": parser_output,
        "metadata": {
            "user_id": "test_user",
        },
        "financial_result": {},
    }
    
    print("[OK] State prepared with parser_output")
    
    try:
        print("\nRunning financial node...")
        result_state = financial_node(state)
        
        financial_result = result_state.get("financial_result", {})
        
        print(f"\nFinancial Result:")
        print(f"  - Financial Score: {financial_result.get('financial_score', 'N/A')}")
        print(f"  - Compliance Score: {financial_result.get('compliance_score', 'N/A')}")
        print(f"  - Financial Compatibility: {financial_result.get('financial_compatibility', 'N/A')}")
        print(f"  - Budget Total: Rs.{financial_result.get('budget_total', 0):,.0f} lakhs")
        print(f"  - Compliance Status: {financial_result.get('compliance_status', 'N/A')}")
        print(f"  - Violations Count: {len(financial_result.get('rule_violations', []))}")
        
        sections_processed = financial_result.get("sections_processed", {})
        print(f"\nSections Processed:")
        if sections_processed:
            sections_found = sections_processed.get("sections_found", [])
            print(f"  - Found: {sections_found}")
        else:
            print(f"  - [ERROR] No sections processed!")
        
        budget_breakdown = financial_result.get("budget_breakdown", {})
        print(f"\nBudget Breakdown:")
        if budget_breakdown:
            for key, value in budget_breakdown.items():
                if value and value > 0:
                    print(f"  - {key}: Rs.{value:,.0f} lakhs")
        else:
            print(f"  - [ERROR] No budget breakdown!")
        
        explanation = financial_result.get("explanation", "")
        print(f"\nExplanation (first 300 chars):")
        if explanation:
            print(f"  {explanation[:300]}...")
        else:
            print(f"  - [ERROR] No explanation!")
        
        decision_data = financial_result.get("decision_data", {})
        print(f"\nDecision Data:")
        if decision_data:
            print(f"  - Keys: {list(decision_data.keys())}")
        else:
            print(f"  - [ERROR] No decision data!")
        
        return result_state
        
    except Exception as e:
        print(f"[ERROR] ERROR in financial node: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """Main test function."""
    print("=" * 60)
    print("FINANCIAL NODE TESTING & REFINEMENT")
    print("=" * 60)
    
    # Load parser output
    parser_output = load_parser_output()
    if not parser_output:
        return
    
    # Test 1: Financial sections extraction
    financial_sections = test_financial_sections_extraction(parser_output)
    
    # Test 2: Compliance checker
    compliance_report = test_compliance_checker(parser_output)
    
    # Test 3: Full financial node
    result_state = test_financial_node(parser_output)
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    if compliance_report:
        compliance_score = compliance_report.get("compliance_score", 0)
        print(f"[OK] Compliance Checker: Score = {compliance_score:.2%}")
    else:
        print("[FAILED] Compliance Checker: FAILED")
    
    if result_state:
        financial_result = result_state.get("financial_result", {})
        score = financial_result.get("financial_score", 0)
        budget_total = financial_result.get("budget_total", 0)
        print(f"[OK] Financial Node: Score = {score:.2%}, Budget = Rs.{budget_total:,.0f} lakhs")
    else:
        print("[FAILED] Financial Node: FAILED")
    
    print("\n" + "=" * 60)
    print("TESTING COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()

