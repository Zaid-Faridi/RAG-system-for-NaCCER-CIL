"""End-to-end test for novelty duplicate detection using rds1.pdf."""

import json
import sys
import os
import hashlib
import uuid
from pathlib import Path
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.document_parser import DocumentParserService
from services.vectorstore import QdrantManager
from services.database.mongodb_client import MongoDBClient
from services.evaluation.nodes.novelty_node import novelty_node
from services.evaluation.state import EvaluationState


def compute_file_hash(file_path: str) -> str:
    """Compute SHA256 hash of file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def process_pdf_end_to_end(pdf_path: str, doc_id: str, file_hash: str):
    """Process PDF end-to-end: parse, store embeddings, store metadata."""
    print(f"\n{'='*60}")
    print(f"PROCESSING PDF: {Path(pdf_path).name}")
    print(f"Document ID: {doc_id}")
    print(f"File Hash: {file_hash[:16]}...")
    print(f"{'='*60}")
    
    # Step 1: Parse document
    print("\n[1] Parsing document...")
    parser_service = DocumentParserService()
    if not parser_service.is_available():
        raise Exception("Document parser is not available")
    
    parser_output = parser_service.parse_document(pdf_path)
    if not parser_output:
        raise Exception("Document parsing failed")
    
    sections_count = len(parser_output.get("sections", []))
    print(f"    [OK] Parsed successfully: {sections_count} sections found")
    
    # Step 2: Store in MongoDB
    print("\n[2] Storing in MongoDB...")
    mongo_client = MongoDBClient()
    
    proposal_data = {
        "doc_id": doc_id,
        "file_name": Path(pdf_path).name,
        "file_hash": file_hash,
        "file_size": os.path.getsize(pdf_path),
        "status": "pending_submission",
        "created_at": datetime.utcnow().isoformat(),
        "parser_output": parser_output,
        "user_id": "test_user",
        "applicant_id": "test_user",
    }
    
    # Store in MongoDB
    if mongo_client._db:
        mongo_client._db.proposals.insert_one(proposal_data)
        print(f"    [OK] Stored in MongoDB proposals collection")
    else:
        # Fallback to in-memory
        if not hasattr(mongo_client.__class__, "_proposals_complete"):
            mongo_client.__class__._proposals_complete = {}
        mongo_client.__class__._proposals_complete[doc_id] = proposal_data
        print(f"    [OK] Stored in in-memory storage (MongoDB not available)")
    
    # Also store parser output separately
    parser_output_data = {
        "doc_id": doc_id,
        "parser_output": parser_output,
        "created_at": datetime.utcnow().isoformat(),
    }
    
    if mongo_client._db:
        mongo_client._db.parser_outputs.insert_one(parser_output_data)
        print(f"    [OK] Stored parser output in parser_outputs collection")
    
    # Step 3: Generate embeddings and store in Qdrant
    print("\n[3] Generating embeddings and storing in Qdrant...")
    qdrant_manager = QdrantManager(collection_name="proposals")
    
    # Store document metadata
    qdrant_manager.store_document_metadata(
        doc_id,
        parser_output,
        status="pending_submission",
        created_at=datetime.utcnow().isoformat(),
        approved=False,
        file_path=pdf_path,
        file_name=Path(pdf_path).name,
        user_id="test_user",
        applicant_id="test_user",
        file_hash=file_hash,
        file_size=os.path.getsize(pdf_path),
    )
    print(f"    [OK] Stored metadata in Qdrant")
    
    # Store sections as separate documents for section-by-section comparison
    if parser_output and "sections" in parser_output:
        from langchain_core.documents import Document
        
        section_documents = []
        for section in parser_output["sections"]:
            section_id = section.get("section_id", "")
            section_title = section.get("title", "")
            section_text = section.get("text", "")
            
            if not section_text or not section_id:
                continue
            
            # Create document for this section
            doc = Document(
                page_content=section_text,
                metadata={
                    "doc_id": doc_id,
                    "section_id": section_id,
                    "section_title": section_title,
                    "file_name": Path(pdf_path).name,
                    "is_section": True,
                }
            )
            section_documents.append(doc)
        
        if section_documents:
            # Add documents to vectorstore
            qdrant_manager.add_documents(section_documents)
            print(f"    [OK] Stored {len(section_documents)} sections in Qdrant vectorstore")
    
    return parser_output


def test_novelty_analysis(doc_id: str, file_hash: str, is_duplicate: bool = False, original_doc_id: str = None):
    """Test novelty analysis on a document."""
    print(f"\n{'='*60}")
    print(f"NOVELTY ANALYSIS: {doc_id}")
    if is_duplicate:
        print(f"Expected: DUPLICATE (original: {original_doc_id})")
    else:
        print(f"Expected: NOVEL")
    print(f"{'='*60}")
    
    # Get parser output from MongoDB
    mongo_client = MongoDBClient()
    proposal = mongo_client.get_proposal_complete(doc_id)
    
    if not proposal:
        print(f"ERROR: Document {doc_id} not found in MongoDB")
        return None
    
    parser_output = proposal.get("parser_output")
    if not parser_output:
        parser_output = proposal.get("parser_output_data")
    
    if not parser_output:
        print(f"ERROR: Parser output not found for {doc_id}")
        return None
    
    # Prepare state for novelty node
    state: EvaluationState = {
        "proposal_id": doc_id,
        "proposal_text": "Test proposal",
        "parser_output": parser_output,
        "metadata": {
            "doc_id": doc_id,
            "user_id": "test_user",
            "file_hash": file_hash,
            "exact_duplicate_doc_id": original_doc_id if is_duplicate else None,
        },
        "novelty_result": {},
    }
    
    # Run novelty node
    print("\n[4] Running novelty node...")
    try:
        result_state = novelty_node(state)
        novelty_result = result_state.get("novelty_result", {})
    except Exception as e:
        print(f"ERROR: Novelty node failed: {e}")
        import traceback
        traceback.print_exc()
        return None
    
    # Display results
    print("\n" + "="*60)
    print("NOVELTY ANALYSIS RESULTS")
    print("="*60)
    
    novelty_score = novelty_result.get("novelty_score", 0)
    is_novel = novelty_result.get("is_novel", False)
    is_duplicate_result = novelty_result.get("is_duplicate", False)
    is_exact_duplicate = novelty_result.get("is_exact_duplicate", False)
    max_similarity = novelty_result.get("max_similarity", 0)
    confidence = novelty_result.get("confidence", 0)
    
    print(f"\n[Results]")
    print(f"   Novelty Score: {novelty_score:.3f} ({novelty_score*100:.1f}%)")
    print(f"   Is Novel: {'YES' if is_novel else 'NO'}")
    print(f"   Is Duplicate: {'YES' if is_duplicate_result else 'NO'}")
    print(f"   Is Exact Duplicate: {'YES' if is_exact_duplicate else 'NO'}")
    print(f"   Max Similarity: {max_similarity:.3f} ({max_similarity*100:.1f}%)")
    print(f"   Confidence: {confidence:.3f} ({confidence*100:.1f}%)")
    
    # Database metrics
    db_metrics = novelty_result.get("database_metrics", {})
    if db_metrics:
        print(f"\n[Database Metrics]")
        print(f"   Overall Similarity: {db_metrics.get('overall_similarity', 0):.3f} ({db_metrics.get('overall_similarity', 0)*100:.1f}%)")
        print(f"   Max Similarity: {db_metrics.get('max_similarity', 0):.3f} ({db_metrics.get('max_similarity', 0)*100:.1f}%)")
        print(f"   Similar Docs Found: {db_metrics.get('similar_docs_count', 0)}")
    
    # Similar documents
    similar_docs = novelty_result.get("similar_docs_details", [])
    if similar_docs:
        print(f"\n[Similar Documents] ({len(similar_docs)}):")
        for i, doc in enumerate(similar_docs[:5], 1):
            doc_id_similar = doc.get('doc_id', 'Unknown')
            similarity = doc.get('similarity', 0)
            print(f"   {i}. {doc_id_similar[:16]}... (Similarity: {similarity:.3f} = {similarity*100:.1f}%)")
            if original_doc_id and doc_id_similar == original_doc_id:
                print(f"      [*] This is the original document!")
    
    # Verification
    print(f"\n{'='*60}")
    print("VERIFICATION")
    print("="*60)
    
    if is_duplicate:
        if is_duplicate_result or is_exact_duplicate:
            print("[PASS] Duplicate correctly detected!")
        else:
            print("[FAIL] Duplicate NOT detected!")
            print(f"   Expected: is_duplicate=True or is_exact_duplicate=True")
            print(f"   Got: is_duplicate={is_duplicate_result}, is_exact_duplicate={is_exact_duplicate}")
    else:
        if is_novel and not is_duplicate_result:
            print("[PASS] Novel document correctly identified!")
        else:
            print("[WARNING] Document marked as duplicate (might be similar to existing docs)")
    
    return novelty_result


def main():
    """Main test function."""
    print("="*60)
    print("END-TO-END NOVELTY DUPLICATE DETECTION TEST")
    print("="*60)
    
    # Find PDF file
    pdf_path = Path("rds1.pdf")
    if not pdf_path.exists():
        # Try in parent directory
        pdf_path = Path(__file__).parent.parent / "rds1.pdf"
        if not pdf_path.exists():
            print(f"ERROR: PDF file not found: rds1.pdf")
            print(f"Please ensure rds1.pdf is in the project root directory")
            return
    
    print(f"\n[PDF File] {pdf_path.absolute()}")
    print(f"   Size: {os.path.getsize(pdf_path)} bytes")
    
    # Compute file hash
    file_hash = compute_file_hash(str(pdf_path))
    print(f"   Hash: {file_hash[:32]}...")
    
    # Generate document IDs
    doc_id_1 = str(uuid.uuid4())
    doc_id_2 = str(uuid.uuid4())
    
    print(f"\n[Document IDs]")
    print(f"   Original: {doc_id_1}")
    print(f"   Duplicate: {doc_id_2}")
    
    # Process first upload (original)
    print(f"\n{'='*60}")
    print("STEP 1: PROCESSING ORIGINAL DOCUMENT")
    print(f"{'='*60}")
    try:
        parser_output_1 = process_pdf_end_to_end(str(pdf_path), doc_id_1, file_hash)
        print(f"\n[OK] Original document processed successfully")
    except Exception as e:
        print(f"\n[ERROR] Processing original document: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Test novelty on original (should be novel)
    print(f"\n{'='*60}")
    print("STEP 2: TESTING NOVELTY ON ORIGINAL")
    print(f"{'='*60}")
    novelty_result_1 = test_novelty_analysis(doc_id_1, file_hash, is_duplicate=False)
    
    # Process second upload (duplicate - same file)
    print(f"\n{'='*60}")
    print("STEP 3: PROCESSING DUPLICATE DOCUMENT (SAME FILE)")
    print(f"{'='*60}")
    try:
        parser_output_2 = process_pdf_end_to_end(str(pdf_path), doc_id_2, file_hash)
        print(f"\n[OK] Duplicate document processed successfully")
    except Exception as e:
        print(f"\n[ERROR] Processing duplicate document: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Test novelty on duplicate (should detect as duplicate)
    print(f"\n{'='*60}")
    print("STEP 4: TESTING NOVELTY ON DUPLICATE")
    print(f"{'='*60}")
    novelty_result_2 = test_novelty_analysis(doc_id_2, file_hash, is_duplicate=True, original_doc_id=doc_id_1)
    
    # Save results
    print(f"\n{'='*60}")
    print("SAVING RESULTS")
    print(f"{'='*60}")
    
    results = {
        "test_info": {
            "pdf_file": str(pdf_path),
            "file_hash": file_hash,
            "original_doc_id": doc_id_1,
            "duplicate_doc_id": doc_id_2,
            "test_timestamp": datetime.utcnow().isoformat(),
        },
        "original_novelty": novelty_result_1,
        "duplicate_novelty": novelty_result_2,
    }
    
    output_file = Path("test_novelty_end_to_end_result.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, default=str, ensure_ascii=False)
    print(f"\n[OK] Results saved to: {output_file}")
    
    # Final summary
    print(f"\n{'='*60}")
    print("FINAL SUMMARY")
    print(f"{'='*60}")
    
    if novelty_result_1 and novelty_result_2:
        original_is_novel = novelty_result_1.get("is_novel", False)
        duplicate_is_duplicate = novelty_result_2.get("is_duplicate", False) or novelty_result_2.get("is_exact_duplicate", False)
        
        print(f"\n[Original Document]")
        print(f"   Is Novel: {'YES' if original_is_novel else 'NO'}")
        print(f"   Novelty Score: {novelty_result_1.get('novelty_score', 0):.3f}")
        
        print(f"\n[Duplicate Document]")
        print(f"   Is Duplicate: {'YES' if duplicate_is_duplicate else 'NO'}")
        print(f"   Is Exact Duplicate: {'YES' if novelty_result_2.get('is_exact_duplicate') else 'NO'}")
        print(f"   Max Similarity: {novelty_result_2.get('max_similarity', 0):.3f}")
        
        if duplicate_is_duplicate:
            print(f"\n[SUCCESS] Duplicate detection is working correctly!")
        else:
            print(f"\n[WARNING] Duplicate was not detected. Check the similarity threshold.")


if __name__ == "__main__":
    main()

