"""Test impact node with document from MongoDB."""

import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.database.mongodb_client import MongoDBClient
from services.evaluation.nodes.potential_impact_node import potential_impact_node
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
    
    # Check for relevant sections (1, 4, 7)
    relevant_sections = ["1", "4", "7"]
    for section in parser_output.get("sections", []):
        section_id = section.get("section_id")
        if section_id in relevant_sections:
            print(f"[OK] Found Section {section_id}: {section.get('title', 'N/A')}")
            print(f"[OK] Section {section_id} text length: {len(section.get('text', ''))} chars")
    
    return parser_output


def test_impact_node():
    """Test impact node evaluation."""
    print("=" * 60)
    print("POTENTIAL IMPACT NODE TEST")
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
    relevant_sections = ["1", "4", "7"]
    found_sections = {}
    
    for section in parser_output.get("sections", []):
        section_id = section.get("section_id", "")
        if section_id in relevant_sections:
            found_sections[section_id] = {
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
        "potential_impact_result": {},
    }
    
    # Step 4: Run impact node
    print(f"\n[5] Running impact node evaluation...")
    print(f"     This will analyze sections 1, 4, and 7")
    
    try:
        result_state = potential_impact_node(state)
        impact_result = result_state.get("potential_impact_result", {})
    except Exception as e:
        print(f"ERROR: Impact node failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 5: Display results
    print(f"\n{'='*60}")
    print("POTENTIAL IMPACT ANALYSIS RESULTS")
    print(f"{'='*60}")
    
    print(f"\n[6] Overall Score:")
    impact_score = impact_result.get("score", 0)
    print(f"  - Impact Score: {impact_score:.2%}")
    print(f"  - Confidence: {impact_result.get('confidence', 0):.2%}")
    
    print(f"\n[7] Section Analysis:")
    decision_data = impact_result.get("decision_data", {})
    sections_used = decision_data.get("sections_used", [])
    print(f"  - Sections Used: {', '.join(sections_used) if sections_used else 'None'}")
    print(f"  - Section 1 Found: {decision_data.get('section_1_found', False)}")
    print(f"  - Section 4 Found: {decision_data.get('section_4_found', False)}")
    print(f"  - Section 7 Found: {decision_data.get('section_7_found', False)}")
    
    print(f"\n[8] Subscores:")
    subscores = impact_result.get("subscores", {})
    if subscores:
        print(f"  - Environmental Sustainability: {subscores.get('environmental_sustainability_score', 0):.2%}")
        print(f"  - Market Size: {subscores.get('market_size_score', 0):.2%}")
        print(f"  - Customer Demographic Relevance: {subscores.get('customer_demographic_relevance_score', 0):.2%}")
        print(f"  - Technology Effect: {subscores.get('technology_effect_score', 0):.2%}")
    
    print(f"\n[9] Analysis:")
    analysis = impact_result.get("analysis", {})
    if analysis:
        if analysis.get("impact_summary"):
            print(f"  - Impact Summary: {analysis.get('impact_summary', '')[:300]}{'...' if len(analysis.get('impact_summary', '')) > 300 else ''}")
        if analysis.get("environmental_benefit_assessment"):
            print(f"  - Environmental Benefit: {analysis.get('environmental_benefit_assessment', '')[:300]}{'...' if len(analysis.get('environmental_benefit_assessment', '')) > 300 else ''}")
        if analysis.get("market_opportunity_assessment"):
            print(f"  - Market Opportunity: {analysis.get('market_opportunity_assessment', '')[:300]}{'...' if len(analysis.get('market_opportunity_assessment', '')) > 300 else ''}")
    
    print(f"\n[10] Impact Metrics:")
    impact_metrics = impact_result.get("impact_metrics", {})
    if impact_metrics:
        if impact_metrics.get("estimated_market_size_in_crores") is not None:
            print(f"  - Estimated Market Size: {impact_metrics.get('estimated_market_size_in_crores')} crores")
        if impact_metrics.get("target_user_population"):
            print(f"  - Target User Population: {impact_metrics.get('target_user_population')}")
        if impact_metrics.get("sectoral_benefit_index") is not None:
            print(f"  - Sectoral Benefit Index: {impact_metrics.get('sectoral_benefit_index'):.2%}")
        if impact_metrics.get("environmental_gain_indicator") is not None:
            print(f"  - Environmental Gain Indicator: {impact_metrics.get('environmental_gain_indicator'):.2%}")
        if impact_metrics.get("carbon_reduction_estimate_tonnes") is not None:
            print(f"  - Carbon Reduction Estimate: {impact_metrics.get('carbon_reduction_estimate_tonnes')} tonnes")
        if impact_metrics.get("adoption_readiness_score") is not None:
            print(f"  - Adoption Readiness Score: {impact_metrics.get('adoption_readiness_score'):.2%}")
    
    print(f"\n[11] Risk Assessment:")
    risk_assessment = impact_result.get("risk_assessment", {})
    if risk_assessment:
        print(f"  - Impact Risk: {risk_assessment.get('impact_risk_score', 0):.2%}")
        print(f"  - Adoption Risk: {risk_assessment.get('adoption_risk_score', 0):.2%}")
        print(f"  - Market Uncertainty Risk: {risk_assessment.get('market_uncertainty_risk_score', 0):.2%}")
        print(f"  - Environmental Impact Uncertainty: {risk_assessment.get('environmental_impact_uncertainty_score', 0):.2%}")
        print(f"  - Overall Impact Risk: {risk_assessment.get('overall_impact_risk_score', 0):.2%}")
    
    print(f"\n[12] Section Completeness:")
    section_completeness = impact_result.get("section_completeness", {})
    if section_completeness:
        print(f"  - Impact Section Present: {section_completeness.get('impact_section_present', 0):.2%}")
        print(f"  - Market Analysis Present: {section_completeness.get('market_analysis_present', 0):.2%}")
        print(f"  - Environmental Assessment Present: {section_completeness.get('environmental_assessment_present', 0):.2%}")
        print(f"  - Sectoral Benefit Discussion Present: {section_completeness.get('sectoral_benefit_discussion_present', 0):.2%}")
    
    print(f"\n[13] Flags:")
    flags = impact_result.get("flags", {})
    if flags:
        print(f"  - Environmental Benefit Proven: {flags.get('environmental_benefit_proven', False)}")
        print(f"  - Market Size Validated: {flags.get('market_size_validated', False)}")
        print(f"  - User Segment Clearly Defined: {flags.get('user_segment_clearly_defined', False)}")
        print(f"  - Technology Effect Realistic: {flags.get('technology_effect_realistic', False)}")
        print(f"  - Scalable Impact Potential: {flags.get('scalable_impact_potential', False)}")
        print(f"  - Alignment with National Priorities: {flags.get('alignment_with_national_priorities', False)}")
    
    print(f"\n[14] Strengths:")
    strengths = impact_result.get("strengths", [])
    if strengths:
        for i, strength in enumerate(strengths, 1):
            print(f"  {i}. {strength}")
    else:
        print(f"  [No strengths listed]")
    
    print(f"\n[15] Weaknesses:")
    weaknesses = impact_result.get("weaknesses", [])
    if weaknesses:
        for i, weakness in enumerate(weaknesses, 1):
            print(f"  {i}. {weakness}")
    else:
        print(f"  [No weaknesses listed]")
    
    print(f"\n[16] Explanation:")
    explanation = impact_result.get("explanation", "")
    if explanation:
        print(f"  {explanation}")
    else:
        print(f"  [No explanation provided]")
    
    # Step 6: Save full result to file
    output_file = Path("test_impact_node_result.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(impact_result, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n[17] Full result saved to: {output_file}")
    
    # Step 7: Summary
    print(f"\n{'='*60}")
    print("TEST SUMMARY")
    print(f"{'='*60}")
    print(f"✓ Document retrieved from MongoDB successfully")
    print(f"✓ Found {len(found_sections)}/{len(relevant_sections)} relevant sections")
    print(f"✓ Impact node executed successfully")
    print(f"✓ Impact score: {impact_score:.2%}")
    print(f"✓ Results saved to: {output_file}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    test_impact_node()

