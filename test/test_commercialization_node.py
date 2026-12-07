"""Test commercialization node with document from MongoDB."""

import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.database.mongodb_client import MongoDBClient
from services.evaluation.nodes.commercialization_node import commercialization_node
from services.evaluation.state import EvaluationState


def get_document_from_mongodb(doc_id: str):
    """Retrieve document from MongoDB by doc_id."""
    print(f"\n{'='*60}")
    print(f"Retrieving document from MongoDB: {doc_id}")
    print(f"{'='*60}")
    
    # Get MongoDB client
    mongo_client = MongoDBClient()
    proposal = mongo_client.get_proposal_complete(doc_id)
    
    if not proposal:
        print(f"ERROR: Document not found in MongoDB with doc_id: {doc_id}")
        return None
    
    print(f"[OK] Document retrieved from MongoDB")
    print(f"[OK] Document ID: {proposal.get('doc_id', 'N/A')}")
    
    # Get parser output
    parser_output = proposal.get("parser_output")
    if not parser_output:
        # Try alternative location
        parser_output = proposal.get("parser_output_data")
    
    if not parser_output:
        # Try getting from parser_outputs collection directly
        print(f"[INFO] Trying to get parser_output from parser_outputs collection...")
        parser_data = mongo_client.get_parser_output(doc_id)
        if parser_data:
            parser_output = parser_data.get("parser_output")
    
    if not parser_output:
        print(f"[ERROR] No parser_output found in document or parser_outputs collection")
        return None
    
    print(f"[OK] Parser output found")
    print(f"[OK] Total sections: {parser_output.get('metadata', {}).get('total_sections', 0)}")
    
    # Check for relevant sections (1, 4, 7, 6, 8, 8.1, 8.2, 18)
    relevant_sections = ["1", "4", "7", "6", "8", "8.1", "8.2", "18"]
    for section in parser_output.get("sections", []):
        section_id = section.get("section_id", "")
        # Normalize section ID
        normalized_id = section_id.replace(".0", "")
        if normalized_id in relevant_sections:
            print(f"[OK] Found Section {normalized_id}: {section.get('title', 'N/A')}")
            print(f"[OK] Section {normalized_id} text length: {len(section.get('text', ''))} chars")
    
    return parser_output


def test_commercialization_node():
    """Test commercialization node evaluation."""
    print("=" * 60)
    print("COMMERCIALIZATION NODE TEST")
    print("=" * 60)
    
    # Document ID from MongoDB
    doc_id = "3576ac33-0b89-4f32-8e57-4e7463eac69c"
    
    print(f"\n[1] Using document ID: {doc_id}")
    
    # Step 1: Retrieve document from MongoDB
    print(f"\n[2] Retrieving document from MongoDB...")
    parser_output = get_document_from_mongodb(doc_id)
    
    if not parser_output:
        print("ERROR: Failed to retrieve document or parser output from MongoDB")
        return
    
    # Step 2: Check relevant sections
    print(f"\n[3] Checking relevant sections...")
    relevant_sections = ["1", "4", "7", "6", "8", "8.1", "8.2", "18"]
    found_sections = {}
    
    for section in parser_output.get("sections", []):
        section_id = section.get("section_id", "")
        # Normalize section ID
        normalized_id = section_id.replace(".0", "")
        if normalized_id in relevant_sections:
            found_sections[normalized_id] = {
                "title": section.get("title", ""),
                "text_length": len(section.get("text", "")),
            }
    
    print(f"\n  Found sections:")
    for sec_id in relevant_sections:
        if sec_id in found_sections:
            sec_info = found_sections[sec_id]
            print(f"    ✓ Section {sec_id}: {sec_info['title']}")
            print(f"      Text: {sec_info['text_length']} chars")
        else:
            print(f"    ✗ Section {sec_id}: NOT FOUND")
    
    # Step 3: Create evaluation state
    print(f"\n[4] Creating evaluation state...")
    
    state: EvaluationState = {
        "proposal_id": doc_id,
        "proposal_text": "Test proposal",  # Fallback text
        "parser_output": parser_output,
        "metadata": {
            "doc_id": doc_id,
            "user_id": "test_user",
        },
        "commercialization_result": {},
    }
    
    # Step 4: Run commercialization node
    print(f"\n[5] Running commercialization node evaluation...")
    print(f"     This will analyze sections 1, 4, 7, 6, 8, 8.1, 8.2, and 18")
    
    try:
        result_state = commercialization_node(state)
        commercialization_result = result_state.get("commercialization_result", {})
    except Exception as e:
        print(f"ERROR: Commercialization node failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 5: Display results
    print(f"\n{'='*60}")
    print("COMMERCIALIZATION ANALYSIS RESULTS")
    print(f"{'='*60}")
    
    print(f"\n[6] Overall Score:")
    commercialization_score = commercialization_result.get("score", 0)
    print(f"  - Commercialization Score: {commercialization_score:.2%}")
    print(f"  - Confidence: {commercialization_result.get('confidence', 0):.2%}")
    
    print(f"\n[7] Section Analysis:")
    decision_data = commercialization_result.get("decision_data", {})
    sections_used = decision_data.get("sections_used", [])
    print(f"  - Sections Used: {', '.join(sections_used) if sections_used else 'None'}")
    print(f"  - Section 1 Found: {decision_data.get('section_1_found', False)}")
    print(f"  - Section 4 Found: {decision_data.get('section_4_found', False)}")
    print(f"  - Section 6 Found: {decision_data.get('section_6_found', False)}")
    print(f"  - Section 7 Found: {decision_data.get('section_7_found', False)}")
    print(f"  - Section 8 Found: {decision_data.get('section_8_found', False)}")
    print(f"  - Section 8.1 Found: {decision_data.get('section_8_1_found', False)}")
    print(f"  - Section 8.2 Found: {decision_data.get('section_8_2_found', False)}")
    print(f"  - Section 18 Found: {decision_data.get('section_18_found', False)}")
    
    print(f"\n[8] Subscores:")
    subscores = commercialization_result.get("subscores", {})
    if subscores:
        print(f"  - Productization Feasibility: {subscores.get('productization_feasibility_score', 0):.2%}")
        print(f"  - Market Positioning: {subscores.get('market_positioning_score', 0):.2%}")
        print(f"  - Value Addition: {subscores.get('value_addition_score', 0):.2%}")
        print(f"  - Go-to-Market: {subscores.get('go_to_market_score', 0):.2%}")
        print(f"  - Techno-Commercial Viability: {subscores.get('techno_commercial_viability_score', 0):.2%}")
        print(f"  - Scalability: {subscores.get('scalability_score', 0):.2%}")
    
    print(f"\n[9] Analysis:")
    analysis = commercialization_result.get("analysis", {})
    if analysis:
        if analysis.get("commercial_plan_summary"):
            print(f"  - Commercial Plan Summary: {analysis.get('commercial_plan_summary', '')[:300]}{'...' if len(analysis.get('commercial_plan_summary', '')) > 300 else ''}")
        if analysis.get("productization_pathway"):
            print(f"  - Productization Pathway: {analysis.get('productization_pathway', '')[:300]}{'...' if len(analysis.get('productization_pathway', '')) > 300 else ''}")
        if analysis.get("target_customers"):
            print(f"  - Target Customers: {analysis.get('target_customers', '')[:300]}{'...' if len(analysis.get('target_customers', '')) > 300 else ''}")
        if analysis.get("unique_value_proposition"):
            print(f"  - Unique Value Proposition: {analysis.get('unique_value_proposition', '')[:300]}{'...' if len(analysis.get('unique_value_proposition', '')) > 300 else ''}")
    
    print(f"\n[10] Commercial Metrics:")
    commercial_metrics = commercialization_result.get("commercial_metrics", {})
    if commercial_metrics:
        if commercial_metrics.get("expected_price_per_unit") is not None:
            print(f"  - Expected Price per Unit: {commercial_metrics.get('expected_price_per_unit')}")
        if commercial_metrics.get("estimated_cost_to_build") is not None:
            print(f"  - Estimated Cost to Build: {commercial_metrics.get('estimated_cost_to_build')}")
        if commercial_metrics.get("gross_margin_percent") is not None:
            print(f"  - Gross Margin: {commercial_metrics.get('gross_margin_percent')}%")
        if commercial_metrics.get("year_1_revenue_estimate_crores") is not None:
            print(f"  - Year 1 Revenue Estimate: {commercial_metrics.get('year_1_revenue_estimate_crores')} crores")
        if commercial_metrics.get("year_3_revenue_estimate_crores") is not None:
            print(f"  - Year 3 Revenue Estimate: {commercial_metrics.get('year_3_revenue_estimate_crores')} crores")
    
    print(f"\n[11] Market Analysis:")
    market_analysis = commercialization_result.get("market_analysis", {})
    if market_analysis:
        if market_analysis.get("tam_total_addressable_market_crores") is not None:
            print(f"  - TAM (Total Addressable Market): {market_analysis.get('tam_total_addressable_market_crores')} crores")
        if market_analysis.get("sam_serviceable_available_market_crores") is not None:
            print(f"  - SAM (Serviceable Available Market): {market_analysis.get('sam_serviceable_available_market_crores')} crores")
        if market_analysis.get("som_serviceable_obtainable_market_crores") is not None:
            print(f"  - SOM (Serviceable Obtainable Market): {market_analysis.get('som_serviceable_obtainable_market_crores')} crores")
        if market_analysis.get("competitor_list"):
            print(f"  - Competitors: {', '.join(market_analysis.get('competitor_list', [])[:5])}")
        if market_analysis.get("differentiation_score") is not None:
            print(f"  - Differentiation Score: {market_analysis.get('differentiation_score'):.2%}")
    
    print(f"\n[12] Scalability Analysis:")
    scalability_analysis = commercialization_result.get("scalability_analysis", {})
    if scalability_analysis:
        if scalability_analysis.get("technical_scalability_score") is not None:
            print(f"  - Technical Scalability: {scalability_analysis.get('technical_scalability_score'):.2%}")
        if scalability_analysis.get("manufacturing_scalability_score") is not None:
            print(f"  - Manufacturing Scalability: {scalability_analysis.get('manufacturing_scalability_score'):.2%}")
        if scalability_analysis.get("deployment_scalability_score") is not None:
            print(f"  - Deployment Scalability: {scalability_analysis.get('deployment_scalability_score'):.2%}")
        if scalability_analysis.get("economic_scalability_score") is not None:
            print(f"  - Economic Scalability: {scalability_analysis.get('economic_scalability_score'):.2%}")
    
    print(f"\n[13] Risk Assessment:")
    risk_assessment = commercialization_result.get("risk_assessment", {})
    if risk_assessment:
        print(f"  - Market Risk: {risk_assessment.get('market_risk_score', 0):.2%}")
        print(f"  - Demand Risk: {risk_assessment.get('demand_risk_score', 0):.2%}")
        print(f"  - Pricing Risk: {risk_assessment.get('pricing_risk_score', 0):.2%}")
        print(f"  - Go-to-Market Risk: {risk_assessment.get('go_to_market_risk_score', 0):.2%}")
        print(f"  - Scaling Risk: {risk_assessment.get('scaling_risk_score', 0):.2%}")
        print(f"  - Overall Commercial Risk: {risk_assessment.get('overall_commercial_risk_score', 0):.2%}")
    
    print(f"\n[14] Section Completeness:")
    section_completeness = commercialization_result.get("section_completeness", {})
    if section_completeness:
        print(f"  - Commercial Section Present: {section_completeness.get('commercial_section_present', 0):.2%}")
        print(f"  - Market Analysis Present: {section_completeness.get('market_analysis_present', 0):.2%}")
        print(f"  - Pricing Section Present: {section_completeness.get('pricing_section_present', 0):.2%}")
        print(f"  - Competitive Landscape Present: {section_completeness.get('competitive_landscape_present', 0):.2%}")
        print(f"  - Scalability Section Present: {section_completeness.get('scalability_section_present', 0):.2%}")
    
    print(f"\n[15] Flags:")
    flags = commercialization_result.get("flags", {})
    if flags:
        print(f"  - Productization Path Clear: {flags.get('productization_path_clear', False)}")
        print(f"  - Pricing Model Defined: {flags.get('pricing_model_defined', False)}")
        print(f"  - Market Positioning Clear: {flags.get('market_positioning_clear', False)}")
        print(f"  - Value Addition Proven: {flags.get('value_addition_proven', False)}")
        print(f"  - GTM Strategy Defined: {flags.get('gtm_strategy_defined', False)}")
        print(f"  - Viability Verified: {flags.get('viability_verified', False)}")
        print(f"  - Scaling Feasible: {flags.get('scaling_feasible', False)}")
    
    print(f"\n[16] Strengths:")
    strengths = commercialization_result.get("strengths", [])
    if strengths:
        for i, strength in enumerate(strengths, 1):
            print(f"  {i}. {strength}")
    else:
        print(f"  [No strengths listed]")
    
    print(f"\n[17] Weaknesses:")
    weaknesses = commercialization_result.get("weaknesses", [])
    if weaknesses:
        for i, weakness in enumerate(weaknesses, 1):
            print(f"  {i}. {weakness}")
    else:
        print(f"  [No weaknesses listed]")
    
    print(f"\n[18] Explanation:")
    explanation = commercialization_result.get("explanation", "")
    if explanation:
        print(f"  {explanation}")
    else:
        print(f"  [No explanation provided]")
    
    # Step 6: Save full result to file
    output_file = Path("test_commercialization_node_result.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(commercialization_result, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n[19] Full result saved to: {output_file}")
    
    # Step 7: Summary
    print(f"\n{'='*60}")
    print("TEST SUMMARY")
    print(f"{'='*60}")
    print(f"✓ Document retrieved from MongoDB successfully")
    print(f"✓ Found {len(found_sections)}/{len(relevant_sections)} relevant sections")
    print(f"✓ Commercialization node executed successfully")
    print(f"✓ Commercialization score: {commercialization_score:.2%}")
    print(f"✓ Results saved to: {output_file}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    test_commercialization_node()

