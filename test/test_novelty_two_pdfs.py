"""Test novelty node with two different PDFs - rds1.pdf and tp1.pdf."""

import sys
import json
import hashlib
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.document_parser import DocumentParserService
from services.vectorstore.qdrant_manager import QdrantManager
from services.evaluation.nodes.novelty_node import novelty_node
from services.evaluation.state import EvaluationState


def get_file_hash(file_path):
    """Calculate file hash for duplicate detection."""
    with open(file_path, 'rb') as f:
        file_content = f.read()
    return hashlib.sha256(file_content).hexdigest()


def upload_and_parse_pdf(file_path, doc_id):
    """Upload and parse a PDF, store sections in Qdrant."""
    print(f"\n{'='*60}")
    print(f"Processing: {Path(file_path).name}")
    print(f"{'='*60}")
    
    # Parse document
    parser_service = DocumentParserService()
    parser_output = parser_service.parse_document(file_path)
    
    if not parser_output:
        print(f"ERROR: Failed to parse {file_path}")
        return None
    
    print(f"[OK] Parsed document - {parser_output['metadata']['total_sections']} sections found")
    
    # Store sections in Qdrant
    from langchain_core.documents import Document
    
    section_documents = []
    if parser_output and "sections" in parser_output:
        for section in parser_output["sections"]:
            section_id = section.get("section_id", "")
            section_title = section.get("title", "")
            section_text = section.get("text", "")

            if not section_text or not section_id:
                continue

            section_doc = Document(
                page_content=section_text,
                metadata={
                    "doc_id": doc_id,
                    "section_id": section_id,
                    "section_name": section_title,
                    "is_section": True,
                    "file_name": Path(file_path).name,
                    "file_hash": get_file_hash(file_path),
                    "start_page": section.get("start_page"),
                    "end_page": section.get("end_page"),
                    "has_tables": len(section.get("tables", [])) > 0,
                    "has_images": len(section.get("images", [])) > 0,
                }
            )
            section_documents.append(section_doc)

        if section_documents:
            print(f"[OK] Storing {len(section_documents)} sections in Qdrant...")
            qdrant_manager = QdrantManager(collection_name="proposals")
            qdrant_manager.create_vectorstore(section_documents)
            print(f"[OK] Stored {len(section_documents)} sections")
    
    return parser_output


def clear_qdrant_collection():
    """Clear the Qdrant collection for clean testing."""
    print("\n[0] Clearing Qdrant collection...")
    try:
        from qdrant_client import QdrantClient as NativeQdrantClient
        from config.settings import Settings
        import time
        
        native_client = NativeQdrantClient(
            url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
            api_key=Settings.QDRANT_API_KEY,
        )
        
        # Scroll through all points and delete in batches
        scroll_result = native_client.scroll(
            collection_name="proposals",
            limit=10000,
            with_payload=False,
            with_vectors=False,
        )
        
        point_ids = [point.id for point in scroll_result[0]]
        print(f"Found {len(point_ids)} points to delete")
        
        if point_ids:
            batch_size = 100
            for i in range(0, len(point_ids), batch_size):
                batch = point_ids[i:i+batch_size]
                native_client.delete(
                    collection_name="proposals",
                    points_selector=batch,
                )
                print(f"Deleted batch {i//batch_size + 1} ({len(batch)} points)")
        
        # Verify deletion
        time.sleep(1)
        collection_info = native_client.get_collection("proposals")
        print(f"[OK] Collection cleared. Remaining points: {collection_info.points_count}")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to clear Qdrant: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_novelty_comparison():
    """Test novelty comparison between two different PDFs with optimized top 11 approach."""
    print("=" * 60)
    print("NOVELTY NODE TEST: Two Different PDFs (Top 11 Optimized Approach)")
    print("=" * 60)
    
    # Clear Qdrant first
    if not clear_qdrant_collection():
        print("WARNING: Could not clear Qdrant. Continuing anyway...")
    
    # File paths
    rds1_path = Path(r"C:\Users\admin\Downloads\rds1.pdf")
    tp1_path = Path(r"C:\Users\admin\Downloads\tp1.pdf")
    
    # Check if files exist
    if not rds1_path.exists():
        print(f"ERROR: rds1.pdf not found at {rds1_path}")
        return
    
    if not tp1_path.exists():
        print(f"ERROR: tp1.pdf not found at {tp1_path}")
        return
    
    print(f"\n[1] File Check:")
    print(f"  - rds1.pdf: {'EXISTS' if rds1_path.exists() else 'NOT FOUND'}")
    print(f"  - tp1.pdf: {'EXISTS' if tp1_path.exists() else 'NOT FOUND'}")
    
    # Step 1: Store metadata for rds1.pdf (baseline)
    print(f"\n[1] Storing metadata for rds1.pdf as baseline document...")
    rds1_doc_id = "test-rds1-baseline"
    rds1_parser_output = upload_and_parse_pdf(str(rds1_path), rds1_doc_id)
    
    if not rds1_parser_output:
        print("ERROR: Failed to parse rds1.pdf")
        return
    
    # Store parser output and metadata in Qdrant
    qdrant_manager = QdrantManager(collection_name="proposals")
    qdrant_manager.store_document_metadata(
        doc_id=rds1_doc_id,
        parser_output=rds1_parser_output,
        status="approved",
        file_name=rds1_path.name,
        file_hash=get_file_hash(str(rds1_path)),
    )
    print("[OK] rds1.pdf metadata stored in Qdrant")
    
    # Step 2: Upload and parse tp1.pdf (test document)
    print(f"\n[2] Uploading tp1.pdf as test document...")
    tp1_doc_id = "test-tp1-novel"
    tp1_parser_output = upload_and_parse_pdf(str(tp1_path), tp1_doc_id)
    
    if not tp1_parser_output:
        print("ERROR: Failed to parse tp1.pdf")
        return
    
    # Store parser output and metadata in Qdrant
    qdrant_manager.store_document_metadata(
        doc_id=tp1_doc_id,
        parser_output=tp1_parser_output,
        status="approved",
        file_name=tp1_path.name,
        file_hash=get_file_hash(str(tp1_path)),
    )
    print("[OK] tp1.pdf metadata stored in Qdrant")
    
    # Wait a bit for sections to be indexed
    import time
    print("\n[3] Waiting 3 seconds for sections to be indexed...")
    time.sleep(3)
    
    # Step 3: Run novelty node on tp1.pdf (checking against rds1.pdf)
    print(f"\n[4] Running novelty analysis on tp1.pdf (checking against rds1.pdf)...")
    print(f"     Using OPTIMIZED approach: Top 11 similar proposals, then retrieve relevant sections only")
    
    state: EvaluationState = {
        "proposal_id": tp1_doc_id,
        "proposal_text": "Test proposal text",
        "parser_output": tp1_parser_output,
        "metadata": {
            "file_hash": get_file_hash(str(tp1_path)),
            "user_id": "test_user",
        },
        "novelty_result": {},
    }
    
    result_state = novelty_node(state)
    novelty_result = result_state.get("novelty_result", {})
    
    # Step 4: Display results
    print(f"\n{'='*60}")
    print("NOVELTY ANALYSIS RESULTS")
    print(f"{'='*60}")
    
    print(f"\n[5] Database Matching Metrics:")
    decision_data = novelty_result.get("decision_data", {})
    database_metrics = decision_data.get("database_metrics", {})
    max_similarity = database_metrics.get("max_similarity", novelty_result.get("max_similarity", 0))
    weighted_avg = database_metrics.get("weighted_avg_similarity", 0)
    overall_similarity = database_metrics.get("overall_similarity", 0)
    similar_docs = novelty_result.get("similar_docs_details", [])
    
    print(f"  - Max Similarity: {max_similarity:.2%}")
    print(f"  - Weighted Average Similarity: {weighted_avg:.2%}")
    print(f"  - Overall Similarity: {overall_similarity:.2%}")
    print(f"  - Similar Documents Found: {len(similar_docs)}")
    
    if similar_docs:
        print(f"\n  Similar Documents:")
        for doc in similar_docs[:3]:
            print(f"    - Doc ID: {doc.get('doc_id', 'N/A')[:16]}...")
            print(f"      Similarity: {doc.get('similarity', 0):.2%}")
            print(f"      Sections Matched: {doc.get('sections_matched', [])}")
    
    print(f"\n[6] LLM Analysis:")
    llm_analysis = decision_data.get("llm_analysis", {})
    llm_raw = novelty_result.get("llm_raw_response", "")
    
    if llm_raw:
        print(f"  - LLM Response Length: {len(llm_raw)} chars")
        print(f"  - First 500 chars:\n{llm_raw[:500]}...")
    else:
        print(f"  - [WARNING] No LLM response found!")
    
    if llm_analysis:
        print(f"\n  LLM Structured Analysis:")
        print(f"    - USPs: {llm_analysis.get('usps', [])}")
        print(f"    - Key Differences: {len(llm_analysis.get('key_differences', []))} differences")
        print(f"    - National Importance: {llm_analysis.get('national_importance', 'N/A')[:100]}...")
    
    print(f"\n[7] Final Decision (from LLM - AUTHORITATIVE):")
    print(f"  - Novelty Score (LLM): {novelty_result.get('novelty_score', 0):.2%}")
    print(f"  - Is Novel: {novelty_result.get('is_novel', 'N/A')}")
    print(f"  - Is Duplicate: {novelty_result.get('is_duplicate', 'N/A')}")
    print(f"  - Confidence: {novelty_result.get('confidence', 0):.2%}")
    
    explanation = novelty_result.get("explanation", "")
    print(f"\n  Explanation (first 300 chars):")
    print(f"  {explanation[:300]}...")
    
    # Step 4: Verify expected results
    print(f"\n[8] Expected Results:")
    print(f"  - Since tp1.pdf is different from rds1.pdf, it should be:")
    print(f"    * Is Novel: True")
    print(f"    * Novelty Score: > 50%")
    print(f"    * Max Similarity: < 50% (since they're different)")
    
    print(f"\n[9] Actual Results:")
    is_novel = novelty_result.get("is_novel", False)
    score = novelty_result.get("novelty_score", 0)
    max_sim = novelty_result.get("max_similarity", 0)
    
    print(f"  - Is Novel: {is_novel} {'[OK] CORRECT' if is_novel else '[FAIL] INCORRECT'}")
    print(f"  - Novelty Score: {score:.2%} {'[OK] CORRECT' if score > 0.5 else '[FAIL] INCORRECT'}")
    print(f"  - Max Similarity: {max_sim:.2%} {'[OK] CORRECT' if max_sim < 0.5 else '[FAIL] INCORRECT'}")
    
    # Save full result to file
    output_file = Path("test_novelty_two_pdfs_result.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(novelty_result, f, indent=2, default=str)
    print(f"\n[10] Full result saved to: {output_file}")
    
    # Print comparison method info
    comparison_method = decision_data.get("comparison_method", "unknown")
    print(f"\n[11] Comparison Method Used: {comparison_method}")
    top_proposals_count = database_metrics.get("top_proposals_count", 0)
    print(f"     Top Proposals Retrieved: {top_proposals_count}")
    
    print(f"\n{'='*60}")
    print("TEST COMPLETE")
    print(f"{'='*60}")


if __name__ == "__main__":
    test_novelty_comparison()

