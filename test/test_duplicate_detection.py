"""Test duplicate detection: Clear Qdrant, upload same PDF twice, check novelty."""

import sys
import time
import requests
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from qdrant_client import QdrantClient as NativeQdrantClient
from config.settings import Settings
import json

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
            return
        
        # Delete all points - use filter that matches all
        print("Deleting all points from collection...")
        from qdrant_client.models import Filter, FieldCondition, MatchAny
        
        # Delete all points by using a filter that matches everything
        # We'll scroll to get all point IDs and delete them
        scroll_result = native_client.scroll(
            collection_name="proposals",
            limit=10000,  # Get all points
            with_payload=False,
            with_vectors=False,
        )
        
        point_ids = [point.id for point in scroll_result[0]]
        print(f"Found {len(point_ids)} points to delete")
        
        if point_ids:
            # Delete in batches
            batch_size = 100
            for i in range(0, len(point_ids), batch_size):
                batch = point_ids[i:i+batch_size]
                native_client.delete(
                    collection_name="proposals",
                    points_selector=batch,
                )
                print(f"Deleted batch {i//batch_size + 1} ({len(batch)} points)")
        
        # Verify deletion
        time.sleep(1)  # Wait for deletion to complete
        collection_info = native_client.get_collection("proposals")
        print(f"[OK] Collection cleared. Remaining points: {collection_info.points_count}")
        
    except Exception as e:
        print(f"[ERROR] Failed to clear collection: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


def upload_pdf(file_path: str, doc_name: str = "rds1.pdf"):
    """Upload PDF via API."""
    print(f"\n{'=' * 60}")
    print(f"Uploading: {doc_name}")
    print("=" * 60)
    
    # Prepare file path
    pdf_path = Path(file_path)
    if not pdf_path.exists():
        print(f"[ERROR] File not found: {file_path}")
        return None
    
    # Upload request
    upload_url = "http://localhost:8000/api/v1/proposals/upload"
    
    # Create upload request payload
    payload = {
        "file_path": str(pdf_path.absolute()),
        "file_name": doc_name,
    }
    
    # Headers (assuming no auth for testing, or use test token)
    headers = {
        "Content-Type": "application/json",
    }
    
    try:
        print(f"Sending upload request to {upload_url}...")
        response = requests.post(upload_url, json=payload, headers=headers, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            doc_id = result.get("doc_id")
            auto_approved = result.get("auto_approved", False)
            sections_found = result.get("sections_found", 0)
            
            print(f"[OK] Upload successful!")
            print(f"   - doc_id: {doc_id}")
            print(f"   - auto_approved: {auto_approved}")
            print(f"   - sections_found: {sections_found}")
            
            return doc_id
        else:
            print(f"[ERROR] Upload failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"[ERROR] Upload error: {e}")
        import traceback
        traceback.print_exc()
        return None


def evaluate_proposal(doc_id: str, proposal_text: str = "Test proposal text"):
    """Evaluate proposal via API."""
    print(f"\n{'=' * 60}")
    print(f"Evaluating Proposal: {doc_id[:8]}...")
    print("=" * 60)
    
    eval_url = f"http://localhost:8000/api/v1/proposals/{doc_id}/evaluate"
    
    payload = {
        "proposal_id": doc_id,
        "proposal_text": proposal_text,
        "proposal_chunks": [],
        "metadata": {},
    }
    
    headers = {
        "Content-Type": "application/json",
    }
    
    try:
        print(f"Sending evaluation request...")
        response = requests.post(eval_url, json=payload, headers=headers, timeout=120)
        
        if response.status_code == 200:
            result = response.json()
            
            # Extract novelty results
            evaluation = result.get("evaluation", {})
            novelty_result = evaluation.get("novelty_result", {})
            
            novelty_score = novelty_result.get("novelty_score", 0.0)
            max_similarity = novelty_result.get("max_similarity", 0.0)
            is_novel = novelty_result.get("is_novel", True)
            is_duplicate = novelty_result.get("is_duplicate", False)
            similar_docs_count = len(novelty_result.get("similar_doc_ids", []))
            similar_docs_details = novelty_result.get("similar_docs_details", [])
            
            print(f"[OK] Evaluation completed!")
            print(f"\nNovelty Results:")
            print(f"   - Novelty Score: {novelty_score:.2%}")
            print(f"   - Max Similarity: {max_similarity:.2%}")
            print(f"   - Is Novel: {is_novel}")
            print(f"   - Is Duplicate: {is_duplicate}")
            print(f"   - Similar Documents Found: {similar_docs_count}")
            
            if similar_docs_details:
                print(f"\n   Similar Documents Details:")
                for i, doc_detail in enumerate(similar_docs_details[:3], 1):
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
        else:
            print(f"[ERROR] Evaluation failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"[ERROR] Evaluation error: {e}")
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
        
        from qdrant_client.models import Filter, FieldCondition, MatchValue
        
        # Count sections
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
            print(f"   {doc_id[:8]}...: {len(sections)} sections - {sorted(set(sections))}")
        
    except Exception as e:
        print(f"[ERROR] Failed to check sections: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Main test flow."""
    print("\n" + "=" * 60)
    print("DUPLICATE DETECTION TEST")
    print("=" * 60)
    print("\nThis test will:")
    print("1. Clear all Qdrant data")
    print("2. Upload rds1.pdf (first time)")
    print("3. Wait for processing")
    print("4. Upload rds1.pdf (second time)")
    print("5. Evaluate second upload and check novelty")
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
            pdf_path = path
            break
    
    if not pdf_path:
        print("[ERROR] Could not find rds1.pdf")
        print("   Searched in:")
        for path in possible_paths:
            print(f"   - {path}")
        return
    
    print(f"\nFound PDF: {pdf_path.absolute()}")
    
    # Step 1: Clear Qdrant
    if not clear_qdrant_collection():
        print("[ERROR] Failed to clear Qdrant. Aborting.")
        return
    
    # Step 2: Upload first PDF
    print("\n" + "=" * 60)
    print("STEP 2: Uploading First PDF")
    print("=" * 60)
    doc_id_1 = upload_pdf(str(pdf_path), "rds1.pdf")
    
    if not doc_id_1:
        print("[ERROR] First upload failed. Aborting.")
        return
    
    # Wait for processing
    print("\nWaiting 10 seconds for sections to be stored...")
    time.sleep(10)
    
    # Check sections
    check_qdrant_sections()
    
    # Step 3: Upload second PDF (same file)
    print("\n" + "=" * 60)
    print("STEP 3: Uploading Second PDF (Same File)")
    print("=" * 60)
    doc_id_2 = upload_pdf(str(pdf_path), "rds1.pdf")
    
    if not doc_id_2:
        print("[ERROR] Second upload failed. Aborting.")
        return
    
    # Wait for processing
    print("\nWaiting 10 seconds for sections to be stored...")
    time.sleep(10)
    
    # Check sections again
    check_qdrant_sections()
    
    # Step 4: Evaluate second PDF
    print("\n" + "=" * 60)
    print("STEP 4: Evaluating Second PDF")
    print("=" * 60)
    novelty_result = evaluate_proposal(doc_id_2, "Test proposal text")
    
    # Step 5: Analyze results
    print("\n" + "=" * 60)
    print("TEST RESULTS ANALYSIS")
    print("=" * 60)
    
    if novelty_result:
        max_similarity = novelty_result["max_similarity"]
        is_duplicate = novelty_result["is_duplicate"]
        similar_docs_count = novelty_result["similar_docs_count"]
        
        print(f"\nExpected: Second upload should find first upload as similar")
        print(f"\nActual Results:")
        print(f"   - Max Similarity: {max_similarity:.2%}")
        print(f"   - Is Duplicate: {is_duplicate}")
        print(f"   - Similar Docs Found: {similar_docs_count}")
        
        if similar_docs_count > 0:
            print(f"\n[SUCCESS] Similar documents detected!")
            if doc_id_1 in [d.get("doc_id") for d in novelty_result["similar_docs_details"]]:
                print(f"[SUCCESS] First document ({doc_id_1[:8]}...) found in similar documents!")
            else:
                print(f"[WARNING] First document not found in similar documents list")
        else:
            print(f"\n[FAILURE] No similar documents found!")
            print(f"   This suggests the section search is not working correctly.")
    else:
        print("[ERROR] Could not get evaluation results")
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()

