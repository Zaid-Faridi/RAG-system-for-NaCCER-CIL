"""Test the full API flow to see what structure is returned to frontend."""

import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.evaluation.nodes.financial_node import financial_node
from services.evaluation.state import EvaluationState
from services.scoring.explainer import generate_report
from services.scoring.aggregator import aggregate_scores
from services.scoring.decision_engine import make_decision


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


def test_api_flow():
    """Test the full API flow to see what frontend receives."""
    print("=" * 60)
    print("TESTING FULL API FLOW")
    print("=" * 60)
    
    # Load parser output
    parser_output = load_parser_output()
    if not parser_output:
        return
    
    # Step 1: Run financial node
    print("\n[1] Running financial_node...")
    state: EvaluationState = {
        "proposal_id": "test-proposal-123",
        "proposal_text": "Test proposal text for financial analysis.",
        "parser_output": parser_output,
        "metadata": {
            "user_id": "test_user",
        },
        "financial_result": {},
    }
    
    result_state = financial_node(state)
    financial_result = result_state.get("financial_result", {})
    
    print(f"  - financial_result keys: {list(financial_result.keys())}")
    print(f"  - financial_score: {financial_result.get('financial_score')}")
    print(f"  - score: {financial_result.get('score')}")
    print(f"  - budget_total: {financial_result.get('budget_total')}")
    
    # Step 2: Simulate what evaluation route does - create module_results
    print("\n[2] Creating module_results (as in evaluation route)...")
    module_results = {
        "financial": financial_result,
    }
    
    print(f"  - module_results['financial'] keys: {list(module_results['financial'].keys())}")
    
    # Step 3: Generate report (as in evaluation route)
    print("\n[3] Generating report (as in evaluation route)...")
    final_score = aggregate_scores(module_results)
    recommendation = make_decision(final_score, module_results)
    
    report = generate_report(
        proposal_id="test-proposal-123",
        module_results=module_results,
        final_score=final_score,
        recommendation=recommendation,
    )
    
    # Step 4: Convert to dict (as returned by API)
    print("\n[4] Converting report to dict (as returned by API)...")
    report_dict = report.to_dict()
    
    print(f"  - report_dict keys: {list(report_dict.keys())}")
    print(f"  - module_scores keys: {list(report_dict.get('module_scores', {}).keys())}")
    
    financial_module = report_dict.get('module_scores', {}).get('financial', {})
    print(f"\n[5] Financial module structure (what frontend receives):")
    print(f"  - financial module keys: {list(financial_module.keys())}")
    print(f"  - financial.score: {financial_module.get('score')}")
    print(f"  - financial.details keys: {list(financial_module.get('details', {}).keys())}")
    print(f"  - financial.details.financial_score: {financial_module.get('details', {}).get('financial_score')}")
    print(f"  - financial.details.budget_total: {financial_module.get('details', {}).get('budget_total')}")
    print(f"  - financial.details.score: {financial_module.get('details', {}).get('score')}")
    
    # Step 5: Show what frontend code sees after merging
    print(f"\n[6] Simulating frontend merge logic:")
    financial = financial_module
    if financial.get('details'):
        financial_merged = { **financial, **financial['details'] }
        print(f"  - After merge - financial.score: {financial_merged.get('score')}")
        print(f"  - After merge - financial.financial_score: {financial_merged.get('financial_score')}")
        print(f"  - After merge - financial.budget_total: {financial_merged.get('budget_total')}")
    else:
        print(f"  - No details to merge!")
    
    # Step 6: Save full structure to file
    output_file = Path("test_api_response_structure.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(report_dict, f, indent=2, default=str)
    print(f"\n[7] Full API response saved to: {output_file}")
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"financial_result.financial_score: {financial_result.get('financial_score')}")
    print(f"financial_result.score: {financial_result.get('score')}")
    print(f"financial_result.budget_total: {financial_result.get('budget_total')}")
    print(f"\nmodule_scores.financial.score: {financial_module.get('score')}")
    print(f"module_scores.financial.details.score: {financial_module.get('details', {}).get('score')}")
    print(f"module_scores.financial.details.budget_total: {financial_module.get('details', {}).get('budget_total')}")
    print("=" * 60)


if __name__ == "__main__":
    test_api_flow()

