"""Test technical node with document from MongoDB."""

import sys
import json
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.database.mongodb_client import MongoDBClient
from services.evaluation.nodes.technical_node import technical_node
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
    print(f"[OK] Total images: {parser_output.get('metadata', {}).get('total_images', 0)}")
    
    # Check for section 8.3 and its images
    section_83 = None
    for section in parser_output.get("sections", []):
        if section.get("section_id") == "8.3":
            section_83 = section
            break
    
    if section_83:
        print(f"[OK] Found Section 8.3: {section_83.get('title', 'N/A')}")
        print(f"[OK] Section 8.3 images: {len(section_83.get('images', []))}")
        print(f"[OK] Section 8.3 text length: {len(section_83.get('text', ''))} chars")
    else:
        print(f"[WARNING] Section 8.3 not found!")
    
    return parser_output


def test_technical_node():
    """Test technical node evaluation."""
    print("=" * 60)
    print("TECHNICAL NODE TEST")
    print("=" * 60)
    
    # Document ID from MongoDB
    doc_id = "9798782c-8fe8-48f5-9188-51c6ca6f11eb"
    
    print(f"\n[1] Using document ID: {doc_id}")
    
    # Step 1: Retrieve document from MongoDB
    print(f"\n[2] Retrieving document from MongoDB...")
    parser_output = get_document_from_mongodb(doc_id)
    
    if not parser_output:
        print("ERROR: Failed to retrieve document or parser output from MongoDB")
        return
    
    # Step 2: Check relevant sections
    print(f"\n[3] Checking relevant sections...")
    relevant_sections = ["1", "4", "8", "8.1", "8.2", "8.3"]
    found_sections = {}
    
    for section in parser_output.get("sections", []):
        section_id = section.get("section_id", "")
        if section_id in relevant_sections:
            found_sections[section_id] = {
                "title": section.get("title", ""),
                "text_length": len(section.get("text", "")),
                "has_images": len(section.get("images", [])) > 0,
                "image_count": len(section.get("images", [])),
            }
    
    print(f"\n  Found sections:")
    for sec_id in relevant_sections:
        if sec_id in found_sections:
            sec_info = found_sections[sec_id]
            print(f"    ✓ Section {sec_id}: {sec_info['title']}")
            print(f"      Text: {sec_info['text_length']} chars, Images: {sec_info['image_count']}")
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
        "technical_result": {},
    }
    
    # Step 4: Run technical node
    print(f"\n[5] Running technical node evaluation...")
    print(f"     This will analyze sections 1, 4, 8, 8.1, 8.2, and 8.3")
    print(f"     Including images from section 8.3 (Bar/PERT Chart)")
    
    try:
        result_state = technical_node(state)
        technical_result = result_state.get("technical_result", {})
    except Exception as e:
        print(f"ERROR: Technical node failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Step 5: Display results
    print(f"\n{'='*60}")
    print("TECHNICAL FEASIBILITY ANALYSIS RESULTS")
    print(f"{'='*60}")
    
    print(f"\n[6] Overall Score:")
    feasibility_score = technical_result.get("feasibility_score", 0)
    print(f"  - Feasibility Score: {feasibility_score:.2%}")
    print(f"  - Confidence: {technical_result.get('confidence', 0):.2%}")
    
    print(f"\n[7] Section Analysis:")
    decision_data = technical_result.get("decision_data", {})
    sections_used = decision_data.get("sections_used", [])
    print(f"  - Sections Used: {', '.join(sections_used) if sections_used else 'None'}")
    print(f"  - Has Section 8.3 Images: {decision_data.get('has_section_83_images', False)}")
    print(f"  - Image Count: {decision_data.get('image_count', 0)}")
    
    print(f"\n[8] Technical Claims Assessment:")
    claims = technical_result.get("technical_claims_assessment", "")
    if claims:
        print(f"  {claims[:500]}{'...' if len(claims) > 500 else ''}")
    else:
        print(f"  [No assessment provided]")
    
    print(f"\n[9] Methodology Validation:")
    methodology = technical_result.get("methodology_validation", "")
    if methodology:
        print(f"  {methodology[:500]}{'...' if len(methodology) > 500 else ''}")
    else:
        print(f"  [No validation provided]")
    
    print(f"\n[10] Technology Roadmap:")
    roadmap = technical_result.get("technology_roadmap", "")
    if roadmap:
        print(f"  {roadmap[:500]}{'...' if len(roadmap) > 500 else ''}")
    else:
        print(f"  [No roadmap assessment provided]")
    
    print(f"\n[11] Resource Requirements:")
    resources = technical_result.get("resource_requirements", {})
    if resources:
        for key, value in resources.items():
            print(f"  - {key}: {value}")
    else:
        print(f"  [No resource requirements provided]")
    
    print(f"\n[12] Timeline Assessment:")
    timeline_assessment = technical_result.get("timeline_assessment", "")
    timeline_details = technical_result.get("timeline_details", "")
    print(f"  - Assessment: {timeline_assessment}")
    if timeline_details:
        print(f"  - Details: {timeline_details[:500]}{'...' if len(timeline_details) > 500 else ''}")
    
    print(f"\n[13] Strengths:")
    strengths = technical_result.get("strengths", [])
    if strengths:
        for i, strength in enumerate(strengths, 1):
            print(f"  {i}. {strength}")
    else:
        print(f"  [No strengths listed]")
    
    print(f"\n[14] Weaknesses:")
    weaknesses = technical_result.get("weaknesses", [])
    if weaknesses:
        for i, weakness in enumerate(weaknesses, 1):
            print(f"  {i}. {weakness}")
    else:
        print(f"  [No weaknesses listed]")
    
    print(f"\n[15] Explanation:")
    explanation = technical_result.get("explanation", "")
    if explanation:
        print(f"  {explanation}")
    else:
        print(f"  [No explanation provided]")
    
    # Step 6: Save full result to file
    output_file = Path("test_technical_node_result.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(technical_result, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n[16] Full result saved to: {output_file}")
    
    # Step 7: Summary
    print(f"\n{'='*60}")
    print("TEST SUMMARY")
    print(f"{'='*60}")
    print(f"✓ Document retrieved from MongoDB successfully")
    print(f"✓ Found {len(found_sections)}/{len(relevant_sections)} relevant sections")
    print(f"✓ Technical node executed successfully")
    print(f"✓ Feasibility score: {feasibility_score:.2%}")
    print(f"✓ Results saved to: {output_file}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    test_technical_node()

