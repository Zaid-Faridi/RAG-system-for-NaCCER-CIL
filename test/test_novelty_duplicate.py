"""Test script to verify novelty node duplicate detection."""

import json
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.evaluation.nodes.novelty_node import novelty_node
from services.evaluation.state import EvaluationState
from services.database.mongodb_client import MongoDBClient


def get_document_from_mongodb(doc_id: str):
    """Get parser output from MongoDB."""
    mongo_client = MongoDBClient()
    proposal = mongo_client.get_proposal_complete(doc_id)
    if not proposal:
        # Fallback to parser_outputs collection if not found in proposals
        parser_output_doc = mongo_client.get_parser_output(doc_id)
        if parser_output_doc:
            print(f"[OK] Parser output retrieved from 'parser_outputs' collection for doc_id: {doc_id}")
            return parser_output_doc.get("parser_output")
        print(f"ERROR: Document not found in MongoDB with doc_id: {doc_id}")
        return None
    parser_output = proposal.get("parser_output")
    if not parser_output:
        parser_output = proposal.get("parser_output_data")  # Try alternative location
    return parser_output


def test_novelty_duplicate_detection():
    """Test novelty node with duplicate document."""
    print("=" * 60)
    print("NOVELTY DUPLICATE DETECTION TEST")
    print("=" * 60)
    
    # Get two doc_ids from user or use test values
    print("\n[1] Please provide two document IDs:")
    print("    - First document (original)")
    print("    - Second document (duplicate)")
    
    # For testing, you can hardcode doc_ids here
    # doc_id_1 = "your-first-doc-id"
    # doc_id_2 = "your-second-doc-id"
    
    # Or get from command line
    if len(sys.argv) >= 3:
        doc_id_1 = sys.argv[1]
        doc_id_2 = sys.argv[2]
    else:
        print("\nUsage: python test_novelty_duplicate.py <doc_id_1> <doc_id_2>")
        print("Or modify the script to hardcode doc_ids")
        return
    
    print(f"\n[2] Testing with:")
    print(f"    Original: {doc_id_1}")
    print(f"    Duplicate: {doc_id_2}")
    
    # Get parser outputs
    parser_output_1 = get_document_from_mongodb(doc_id_1)
    parser_output_2 = get_document_from_mongodb(doc_id_2)
    
    if not parser_output_1 or not parser_output_2:
        print("ERROR: Failed to retrieve documents from MongoDB")
        return
    
    # Get file hashes from MongoDB
    mongo_client = MongoDBClient()
    proposal_1 = mongo_client.get_proposal_complete(doc_id_1)
    proposal_2 = mongo_client.get_proposal_complete(doc_id_2)
    
    file_hash_1 = proposal_1.get("file_hash", "") if proposal_1 else ""
    file_hash_2 = proposal_2.get("file_hash", "") if proposal_2 else ""
    
    print(f"\n[3] File Hashes:")
    print(f"    Document 1: {file_hash_1[:16]}...")
    print(f"    Document 2: {file_hash_2[:16]}...")
    print(f"    Match: {'✅ YES (Exact Duplicate)' if file_hash_1 == file_hash_2 and file_hash_1 else '❌ NO'}")
    
    # Test novelty node on the second document (duplicate)
    print(f"\n[4] Running novelty node on duplicate document ({doc_id_2})...")
    
    state: EvaluationState = {
        "proposal_id": doc_id_2,
        "proposal_text": "Test proposal",
        "parser_output": parser_output_2,
        "metadata": {
            "doc_id": doc_id_2,
            "user_id": "test_user",
            "file_hash": file_hash_2,
            "exact_duplicate_doc_id": doc_id_1 if file_hash_1 == file_hash_2 else None,
        },
        "novelty_result": {},
    }
    
    try:
        result_state = novelty_node(state)
        novelty_result = result_state.get("novelty_result", {})
    except Exception as e:
        print(f"ERROR: Novelty node failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Display results
    print("\n" + "=" * 60)
    print("NOVELTY ANALYSIS RESULTS")
    print("=" * 60)
    
    print(f"\n[5] Novelty Score: {novelty_result.get('novelty_score', 0):.3f} ({novelty_result.get('novelty_score', 0)*100:.1f}%)")
    print(f"[6] Is Novel: {'✅ YES' if novelty_result.get('is_novel') else '❌ NO'}")
    print(f"[7] Is Duplicate: {'✅ YES' if novelty_result.get('is_duplicate') else '❌ NO'}")
    print(f"[8] Is Exact Duplicate: {'✅ YES' if novelty_result.get('is_exact_duplicate') else '❌ NO'}")
    print(f"[9] Max Similarity: {novelty_result.get('max_similarity', 0):.3f} ({novelty_result.get('max_similarity', 0)*100:.1f}%)")
    print(f"[10] Confidence: {novelty_result.get('confidence', 0):.3f} ({novelty_result.get('confidence', 0)*100:.1f}%)")
    
    # Database metrics
    db_metrics = novelty_result.get("database_metrics", {})
    if db_metrics:
        print(f"\n[11] Database Metrics:")
        print(f"     - Overall Similarity: {db_metrics.get('overall_similarity', 0):.3f} ({db_metrics.get('overall_similarity', 0)*100:.1f}%)")
        print(f"     - Max Similarity: {db_metrics.get('max_similarity', 0):.3f} ({db_metrics.get('max_similarity', 0)*100:.1f}%)")
        print(f"     - Similar Docs Found: {db_metrics.get('similar_docs_count', 0)}")
    
    # Similar documents
    similar_docs = novelty_result.get("similar_docs_details", [])
    if similar_docs:
        print(f"\n[12] Similar Documents Found: {len(similar_docs)}")
        for i, doc in enumerate(similar_docs[:5], 1):  # Show top 5
            print(f"     {i}. {doc.get('doc_id', 'Unknown')[:16]}... (Similarity: {doc.get('similarity', 0):.3f} = {doc.get('similarity', 0)*100:.1f}%)")
            if doc.get('doc_id') == doc_id_1:
                print(f"        ⭐ This is the original document!")
    
    # LLM Analysis
    decision_data = novelty_result.get("decision_data", {})
    llm_analysis = decision_data.get("llm_analysis", {})
    if llm_analysis:
        print(f"\n[13] LLM Analysis:")
        print(f"     - Novelty Score: {llm_analysis.get('novelty_score', 0):.3f}")
        print(f"     - Is Novel: {'✅ YES' if llm_analysis.get('is_novel') else '❌ NO'}")
        print(f"     - Is Duplicate: {'✅ YES' if llm_analysis.get('is_duplicate') else '❌ NO'}")
        print(f"     - Confidence: {llm_analysis.get('confidence', 0):.3f}")
    
    # Explanation
    explanation = novelty_result.get("explanation", "")
    if explanation:
        print(f"\n[14] Explanation:")
        print(f"     {explanation[:500]}...")
    
    # Check if duplicate was correctly detected
    print("\n" + "=" * 60)
    print("DUPLICATE DETECTION VERIFICATION")
    print("=" * 60)
    
    is_duplicate = novelty_result.get("is_duplicate", False)
    is_exact_duplicate = novelty_result.get("is_exact_duplicate", False)
    max_similarity = novelty_result.get("max_similarity", 0)
    
    if file_hash_1 == file_hash_2 and file_hash_1:
        # Same file hash - should be exact duplicate
        if is_exact_duplicate and is_duplicate:
            print("✅ PASS: Exact duplicate correctly detected (same file hash)")
        else:
            print("❌ FAIL: Exact duplicate NOT detected despite same file hash")
            print(f"   Expected: is_exact_duplicate=True, is_duplicate=True")
            print(f"   Got: is_exact_duplicate={is_exact_duplicate}, is_duplicate={is_duplicate}")
    elif max_similarity > 0.95:
        # Very high similarity - should be duplicate
        if is_duplicate:
            print(f"✅ PASS: Duplicate correctly detected (similarity {max_similarity:.2%} > 95%)")
        else:
            print(f"❌ FAIL: Duplicate NOT detected despite high similarity ({max_similarity:.2%})")
            print(f"   Expected: is_duplicate=True")
            print(f"   Got: is_duplicate={is_duplicate}")
    else:
        print(f"⚠️  INFO: Similarity is {max_similarity:.2%} (< 95%), duplicate detection depends on LLM analysis")
        if is_duplicate:
            print("   LLM determined this is a duplicate")
        else:
            print("   LLM determined this is novel")
    
    # Save results
    output_file = Path("test_novelty_duplicate_result.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(novelty_result, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n[15] Full result saved to: {output_file}")


if __name__ == "__main__":
    test_novelty_duplicate_detection()

