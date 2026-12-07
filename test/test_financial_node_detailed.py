"""Detailed test for financial node with full output inspection."""

import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.evaluation.nodes.financial_node import financial_node
from services.evaluation.state import EvaluationState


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


def test_financial_node_detailed():
    """Test financial node and show detailed output."""
    print("=" * 60)
    print("DETAILED FINANCIAL NODE TEST")
    print("=" * 60)
    
    # Load parser output
    parser_output = load_parser_output()
    if not parser_output:
        return
    
    # Build evaluation state exactly as it would be in the API
    state: EvaluationState = {
        "proposal_id": "test-proposal-123",
        "proposal_text": "Test proposal text for financial analysis.",
        "parser_output": parser_output,
        "metadata": {
            "user_id": "test_user",
        },
        "financial_result": {},
    }
    
    print("\n[1] Running financial_node...")
    result_state = financial_node(state)
    
    financial_result = result_state.get("financial_result", {})
    
    print("\n" + "=" * 60)
    print("FINANCIAL RESULT DETAILED INSPECTION")
    print("=" * 60)
    
    print(f"\n[2] Keys in financial_result: {list(financial_result.keys())}")
    
    print(f"\n[3] Score fields:")
    print(f"  - financial_score: {financial_result.get('financial_score')}")
    print(f"  - compliance_score: {financial_result.get('compliance_score')}")
    print(f"  - score: {financial_result.get('score')}")
    
    print(f"\n[4] Budget fields:")
    print(f"  - budget_total: {financial_result.get('budget_total')}")
    
    print(f"\n[5] Budget breakdown:")
    budget_breakdown = financial_result.get("budget_breakdown", {})
    for key, value in budget_breakdown.items():
        if value:
            print(f"  - {key}: {value}")
    
    print(f"\n[6] Sections processed:")
    sections_processed = financial_result.get("sections_processed", {})
    print(f"  - Type: {type(sections_processed)}")
    print(f"  - Keys: {list(sections_processed.keys()) if isinstance(sections_processed, dict) else 'Not a dict'}")
    if isinstance(sections_processed, dict):
        sections_found = sections_processed.get("sections_found", [])
        print(f"  - Sections found: {sections_found}")
        section_details = sections_processed.get("section_details", {})
        if section_details:
            print(f"  - Section details keys: {list(section_details.keys())}")
    
    print(f"\n[7] Violations:")
    violations = financial_result.get("rule_violations", [])
    print(f"  - Count: {len(violations)}")
    if violations:
        for v in violations[:3]:
            print(f"    - {v.get('rule_name', 'N/A')}: {v.get('severity', 'N/A')}")
    
    print(f"\n[8] Explanation:")
    explanation = financial_result.get("explanation", "")
    print(f"  - Length: {len(explanation)} chars")
    print(f"  - First 200 chars: {explanation[:200]}...")
    
    print(f"\n[9] Decision data:")
    decision_data = financial_result.get("decision_data", {})
    print(f"  - Keys: {list(decision_data.keys()) if decision_data else 'None'}")
    
    print(f"\n[10] Full financial_result JSON (first 5000 chars):")
    result_json = json.dumps(financial_result, indent=2, default=str)
    print(result_json[:5000])
    if len(result_json) > 5000:
        print(f"... (truncated, total length: {len(result_json)} chars)")
    
    # Save full result to file for inspection
    output_file = Path(__file__).parent.parent / "outputs" / "test_financial_result_output.json"
    output_file.parent.mkdir(exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(financial_result, f, indent=2, default=str)
    print(f"\n[11] Full result saved to: {output_file}")
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Score: {financial_result.get('financial_score', 0) * 100:.1f}%")
    print(f"Budget Total: Rs.{financial_result.get('budget_total', 0):,.0f} lakhs")
    print(f"Compliance Status: {financial_result.get('compliance_status', 'N/A')}")
    print(f"Violations: {len(violations)}")
    print(f"Sections Found: {len(sections_processed.get('sections_found', []) if sections_processed else [])}")
    print("=" * 60)


if __name__ == "__main__":
    test_financial_node_detailed()

