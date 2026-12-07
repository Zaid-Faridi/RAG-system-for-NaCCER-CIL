"""Test duplicate detection: Clear Qdrant, upload same PDF twice, check novelty - Direct service calls."""

import sys
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from qdrant_client import QdrantClient as NativeQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
from config.settings import Settings
from services.vectorstore import QdrantManager
from services.document_parser import DocumentParserService
from services.evaluation.nodes.novelty_node import novelty_node
from services.evaluation.state import EvaluationState
from langchain_core.documents import Document
import uuid

def clear_qdrant_collection():
    """Clear all data from Qdrant collection."""
    print("=" * 60)
    print("STEP 1: Clearing Qdrant Collection")
    print("=" * 60)
    
    try:
        native_client = NativeQdrantClient(
            url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
            api_key=Settings.QDRANT_API_KEY,
        )
        
        # Check if collection exists
        try:
            collection_info = native_client.get_collection("proposals")
            print(f"Collection 'proposals' exists with {collection_info.points_count} points")
        except Exception as e:
            print(f"Collection doesn't exist: {e}")
            return True  # Already empty
        
        # Delete all points
        print("Deleting all points from collection...")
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
        
    except Exception as e:
        print(f"[ERROR] Failed to clear collection: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


def upload_and_store_sections(pdf_path: str, doc_id: str, file_name: str = "rds1.pdf"):
    """Parse PDF and store sections directly."""
    print(f"\n{'=' * 60}")
    print(f"Processing: {file_name} (doc_id: {doc_id[:8]}...)")
    print("=" * 60)
    
    try:
        # Parse document
        parser_service = DocumentParserService()
        if not parser_service.is_available():
            print("[ERROR] Parser service not available")
            return None
        
        print("Parsing document...")
        parser_output = parser_service.parse_document(pdf_path)
        
        if not parser_output:
            print("[ERROR] Parsing failed")
            return None
        
        sections = parser_output.get("sections", [])
        print(f"[OK] Parsed {len(sections)} sections")
        
        # Store parser output and metadata
        qdrant_manager = QdrantManager(collection_name="proposals")
        qdrant_manager.store_document_metadata(
            doc_id,
            parser_output,
            status="approved",
            approved=True,
            file_path=pdf_path,
            file_name=file_name,
            user_id="test_user",
            file_hash=f"test-hash-{doc_id}",
            file_size=Path(pdf_path).stat().st_size,
        )
        print(f"[OK] Stored parser output and metadata")
        
        # Store sections
        if sections:
            section_documents = []
            for section in sections:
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
                        "section_text": section_text,
                        "is_section": True,
                        "file_name": file_name,
                        "file_hash": f"test-hash-{doc_id}",
                        "user_id": "test_user",
                    }
                )
                section_documents.append(section_doc)
            
            if section_documents:
                print(f"Storing {len(section_documents)} sections...")
                qdrant_manager.create_vectorstore(section_documents)
                print(f"[OK] Stored {len(section_documents)} sections in Qdrant")
        
        return parser_output
        
    except Exception as e:
        print(f"[ERROR] Failed to process document: {e}")
        import traceback
        traceback.print_exc()
        return None


def check_qdrant_sections():
    """Check what sections are in Qdrant."""
    print(f"\n{'=' * 60}")
    print("Checking Qdrant Sections")
    print("=" * 60)
    
    try:
        native_client = NativeQdrantClient(
            url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
            api_key=Settings.QDRANT_API_KEY,
        )
        
        scroll_result = native_client.scroll(
            collection_name="proposals",
            scroll_filter=Filter(
                must=[
                    FieldCondition(key="metadata.is_section", match=MatchValue(value=True)),
                ]
            ),
            limit=1000,
            with_payload=True,
            with_vectors=False,
        )
        
        points = scroll_result[0]
        print(f"Found {len(points)} section points in Qdrant")
        
        # Group by doc_id
        doc_sections = {}
        for point in points:
            payload = point.payload or {}
            metadata = payload.get("metadata", {})
            doc_id = metadata.get("doc_id", "unknown")
            section_id = metadata.get("section_id", "unknown")
            
            if doc_id not in doc_sections:
                doc_sections[doc_id] = []
            doc_sections[doc_id].append(section_id)
        
        print(f"\nSections by document:")
        for doc_id, sections in doc_sections.items():
            unique_sections = sorted(set(sections))
            print(f"   {doc_id[:8]}...: {len(sections)} sections - {unique_sections}")
        
    except Exception as e:
        print(f"[ERROR] Failed to check sections: {e}")
        import traceback
        traceback.print_exc()


def test_novelty(doc_id: str, parser_output: dict):
    """Test novelty detection for a document."""
    print(f"\n{'=' * 60}")
    print(f"Testing Novelty for: {doc_id[:8]}...")
    print("=" * 60)
    
    # Build evaluation state
    sections = parser_output.get("sections", [])
    proposal_text = "\n\n".join([s.get("text", "") for s in sections if s.get("text")])
    
    state: EvaluationState = {
        "proposal_id": doc_id,
        "proposal_text": proposal_text,
        "parser_output": parser_output,
        "metadata": {
            "user_id": "test_user",
            "file_hash": f"test-hash-{doc_id}",
        },
        "novelty_result": {},
    }
    
    # Run novelty node
    print("Running novelty node...")
    state = novelty_node(state)
    
    # Extract results
    novelty_result = state.get("novelty_result", {})
    novelty_score = novelty_result.get("novelty_score", 0.0)
    max_similarity = novelty_result.get("max_similarity", 0.0)
    is_novel = novelty_result.get("is_novel", True)
    is_duplicate = novelty_result.get("is_duplicate", False)
    similar_docs_count = len(novelty_result.get("similar_doc_ids", []))
    similar_docs_details = novelty_result.get("similar_docs_details", [])
    
    print(f"\nNovelty Results:")
    print(f"   - Novelty Score: {novelty_score:.2%}")
    print(f"   - Max Similarity: {max_similarity:.2%}")
    print(f"   - Is Novel: {is_novel}")
    print(f"   - Is Duplicate: {is_duplicate}")
    print(f"   - Similar Documents Found: {similar_docs_count}")
    
    if similar_docs_details:
        print(f"\n   Similar Documents Details:")
        for i, doc_detail in enumerate(similar_docs_details[:5], 1):
            print(f"   {i}. doc_id: {doc_detail.get('doc_id', 'N/A')[:8]}...")
            print(f"      - Similarity: {doc_detail.get('similarity', 0.0):.2%}")
            print(f"      - File: {doc_detail.get('file_name', 'N/A')}")
            if 'sections_matched' in doc_detail:
                print(f"      - Sections matched: {doc_detail['sections_matched']}")
    
    return {
        "novelty_score": novelty_score,
        "max_similarity": max_similarity,
        "is_novel": is_novel,
        "is_duplicate": is_duplicate,
        "similar_docs_count": similar_docs_count,
        "similar_docs_details": similar_docs_details,
    }


def main():
    """Main test flow."""
    print("\n" + "=" * 60)
    print("DUPLICATE DETECTION TEST (Direct Service Calls)")
    print("=" * 60)
    print("\nThis test will:")
    print("1. Clear all Qdrant data")
    print("2. Upload rds1.pdf (first time)")
    print("3. Upload rds1.pdf (second time)")
    print("4. Evaluate second upload and check novelty")
    print("=" * 60)
    
    # Find rds1.pdf
    pdf_path = None
    possible_paths = [
        Path("test/document_parser/rds1.pdf"),
        Path("rds1.pdf"),
        Path("../rds1.pdf"),
    ]
    
    for path in possible_paths:
        if path.exists():
            pdf_path = str(path.absolute())
            break
    
    if not pdf_path:
        print("[ERROR] Could not find rds1.pdf")
        return
    
    print(f"\nFound PDF: {pdf_path}")
    
    # Step 1: Clear Qdrant
    if not clear_qdrant_collection():
        print("[ERROR] Failed to clear Qdrant. Aborting.")
        return
    
    # Step 2: Upload first PDF
    doc_id_1 = str(uuid.uuid4())
    parser_output_1 = upload_and_store_sections(pdf_path, doc_id_1, "rds1.pdf")
    
    if not parser_output_1:
        print("[ERROR] First upload failed. Aborting.")
        return
    
    # Wait a bit
    print("\nWaiting 3 seconds...")
    time.sleep(3)
    
    # Check sections
    check_qdrant_sections()
    
    # Step 3: Upload second PDF (same file)
    doc_id_2 = str(uuid.uuid4())
    parser_output_2 = upload_and_store_sections(pdf_path, doc_id_2, "rds1.pdf")
    
    if not parser_output_2:
        print("[ERROR] Second upload failed. Aborting.")
        return
    
    # Wait a bit
    print("\nWaiting 3 seconds...")
    time.sleep(3)
    
    # Check sections again
    check_qdrant_sections()
    
    # Step 4: Compare section texts to verify they're identical
    print(f"\n{'=' * 60}")
    print("Comparing Section Texts")
    print("=" * 60)
    
    sections_1 = {s.get("section_id"): s.get("text", "") for s in parser_output_1.get("sections", [])}
    sections_2 = {s.get("section_id"): s.get("text", "") for s in parser_output_2.get("sections", [])}
    
    print(f"Comparing sections from both documents...")
    for section_id in ["1", "4", "5", "6"]:
        text_1 = sections_1.get(section_id, "")
        text_2 = sections_2.get(section_id, "")
        are_identical = text_1 == text_2
        print(f"   Section {section_id}: {'IDENTICAL' if are_identical else 'DIFFERENT'}")
        if not are_identical:
            print(f"      Length 1: {len(text_1)}, Length 2: {len(text_2)}")
            print(f"      First 100 chars match: {text_1[:100] == text_2[:100]}")
    
    # Step 4.5: Debug Qdrant search score
    print(f"\n{'=' * 60}")
    print("Debugging Qdrant Search Score")
    print("=" * 60)
    
    from services.vectorstore import QdrantManager
    from qdrant_client.models import Filter, FieldCondition, MatchValue
    
    qdrant_manager = QdrantManager(collection_name="proposals")
    embeddings_model = qdrant_manager.embeddings
    native_client = NativeQdrantClient(
        url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
        api_key=Settings.QDRANT_API_KEY,
    )
    
    # Get section 1 text
    section_1_text = sections_2.get("1", "")
    if section_1_text:
        # Generate embedding
        query_vector = embeddings_model.embed_query(section_1_text)
        
        # Search for section 1 from first document
        search_filter = Filter(
            must=[
                FieldCondition(key="metadata.section_id", match=MatchValue(value="1")),
                FieldCondition(key="metadata.is_section", match=MatchValue(value=True)),
                FieldCondition(key="metadata.doc_id", match=MatchValue(value=doc_id_1)),
            ]
        )
        
        search_results = native_client.search(
            collection_name="proposals",
            query_vector=query_vector,
            query_filter=search_filter,
            limit=1,
            with_payload=True,
            with_vectors=True,  # Get the stored vector
        )
        
        if search_results:
            result = search_results[0]
            stored_vector = result.vector
            score = result.score
            
            # Calculate manual cosine similarity
            import numpy as np
            dot_product = np.dot(query_vector, stored_vector)
            norm_query = np.linalg.norm(query_vector)
            norm_stored = np.linalg.norm(stored_vector)
            manual_similarity = dot_product / (norm_query * norm_stored)
            
            print(f"Section 1 text length: {len(section_1_text)} chars")
            print(f"Qdrant search score: {score:.4f}")
            print(f"Manual cosine similarity: {manual_similarity:.4f} ({manual_similarity*100:.2f}%)")
            print(f"Current calculation (1 - score): {1.0 - score:.4f} ({(1.0 - score)*100:.2f}%)")
            print(f"\nHypothesis: Qdrant score might already be similarity, not distance!")
            print(f"   If score is similarity: {score:.4f} ({score*100:.2f}%)")
            print(f"   If score is distance: {1.0 - score:.4f} ({(1.0 - score)*100:.2f}%)")
    
    # Step 5: Test novelty for second document
    novelty_result = test_novelty(doc_id_2, parser_output_2)
    
    # Step 5: Analyze results
    print("\n" + "=" * 60)
    print("TEST RESULTS ANALYSIS")
    print("=" * 60)
    
    if novelty_result:
        max_similarity = novelty_result["max_similarity"]
        is_duplicate = novelty_result["is_duplicate"]
        similar_docs_count = novelty_result["similar_docs_count"]
        similar_docs = novelty_result["similar_docs_details"]
        
        print(f"\nExpected: Second upload should find first upload as similar")
        print(f"\nActual Results:")
        print(f"   - Max Similarity: {max_similarity:.2%}")
        print(f"   - Is Duplicate: {is_duplicate}")
        print(f"   - Similar Docs Found: {similar_docs_count}")
        
        # Check if first doc is in similar docs
        first_doc_found = False
        for doc_detail in similar_docs:
            if doc_detail.get("doc_id") == doc_id_1:
                first_doc_found = True
                print(f"\n[SUCCESS] First document ({doc_id_1[:8]}...) found in similar documents!")
                print(f"   - Similarity: {doc_detail.get('similarity', 0.0):.2%}")
                break
        
        if not first_doc_found and similar_docs_count > 0:
            print(f"\n[WARNING] First document not found in similar documents list")
            print(f"   Found documents: {[d.get('doc_id', 'N/A')[:8] for d in similar_docs]}")
        elif similar_docs_count == 0:
            print(f"\n[FAILURE] No similar documents found!")
            print(f"   This suggests the section search is not working correctly.")
        elif max_similarity > 0.7:
            print(f"\n[SUCCESS] High similarity detected ({max_similarity:.2%}) - duplicate detection working!")
        else:
            print(f"\n[PARTIAL] Similarity detected but may be low ({max_similarity:.2%})")
    else:
        print("[ERROR] Could not get evaluation results")
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()

