"""Test reviewer dashboard functionality."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.document_parser import DocumentParserService
from services.vectorstore.qdrant_manager import QdrantManager
from services.evaluation.graph import create_evaluation_graph
from services.evaluation.state import EvaluationState
import uuid
import json
from datetime import datetime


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
        
        time.sleep(1)
        collection_info = native_client.get_collection("proposals")
        print(f"[OK] Collection cleared. Remaining points: {collection_info.points_count}")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to clear Qdrant: {e}")
        return False


def upload_and_evaluate_pdf(file_path, doc_id, status="pending_approval"):
    """Upload PDF, parse, and run evaluation."""
    print(f"\n{'='*60}")
    print(f"Processing: {Path(file_path).name}")
    print(f"{'='*60}")
    
    # Parse document
    parser_service = DocumentParserService()
    parser_output = parser_service.parse_document(str(file_path))
    
    if not parser_output:
        print(f"ERROR: Failed to parse {file_path}")
        return None, None
    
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
                    "start_page": section.get("start_page"),
                    "end_page": section.get("end_page"),
                }
            )
            section_documents.append(section_doc)

        if section_documents:
            qdrant_manager = QdrantManager(collection_name="proposals")
            qdrant_manager.create_vectorstore(section_documents)
            print(f"[OK] Stored {len(section_documents)} sections")
    
    # Store metadata
    qdrant_manager = QdrantManager(collection_name="proposals")
    qdrant_manager.store_document_metadata(
        doc_id=doc_id,
        parser_output=parser_output,
        status=status,
        file_name=Path(file_path).name,
        created_at=datetime.utcnow().isoformat(),
    )
    print(f"[OK] Stored metadata with status: {status}")
    
    # Run evaluation
    print(f"[INFO] Running evaluation...")
    evaluation_graph = create_evaluation_graph()
    
    state: EvaluationState = {
        "proposal_id": doc_id,
        "proposal_text": "Test proposal",
        "parser_output": parser_output,
        "metadata": {
            "file_hash": "test_hash",
            "user_id": "test_user",
        },
    }
    
    result_state = evaluation_graph.invoke(state)
    
    # Store evaluation result in Qdrant metadata
    evaluation_result = {
        "final_score": result_state.get("final_score", 0),
        "module_scores": {
            "novelty": result_state.get("novelty_result", {}),
            "technical": result_state.get("technical_result", {}),
            "potential_impact": result_state.get("potential_impact_result", {}),
            "commercialization": result_state.get("commercialization_result", {}),
            "team": result_state.get("team_result", {}),
            "financial": result_state.get("financial_result", {}),
        },
    }
    
    # Update metadata with evaluation result
    qdrant_manager.update_approval_status(
        doc_id,
        status=status,
        approved=False,
        evaluation_result=evaluation_result,
    )
    print(f"[OK] Stored evaluation result")
    
    return parser_output, evaluation_result


def test_reviewer_dashboard():
    """Test reviewer dashboard functionality."""
    print("=" * 60)
    print("REVIEWER DASHBOARD TEST")
    print("=" * 60)
    
    # Clear Qdrant
    if not clear_qdrant_collection():
        print("WARNING: Could not clear Qdrant. Continuing anyway...")
    
    # Test files
    rds1_path = Path(r"C:\Users\admin\Downloads\rds1.pdf")
    tp1_path = Path(r"C:\Users\admin\Downloads\tp1.pdf")
    
    if not rds1_path.exists():
        print(f"ERROR: rds1.pdf not found at {rds1_path}")
        return
    
    if not tp1_path.exists():
        print(f"ERROR: tp1.pdf not found at {tp1_path}")
        return
    
    # Upload and evaluate rds1.pdf
    print(f"\n[1] Uploading and evaluating rds1.pdf...")
    rds1_doc_id = "test-rds1-reviewer"
    rds1_parser, rds1_eval = upload_and_evaluate_pdf(
        str(rds1_path), 
        rds1_doc_id,
        status="pending_approval"
    )
    
    if not rds1_parser:
        print("ERROR: Failed to process rds1.pdf")
        return
    
    print(f"\n[2] Uploading and evaluating tp1.pdf...")
    tp1_doc_id = "test-tp1-reviewer"
    tp1_parser, tp1_eval = upload_and_evaluate_pdf(
        str(tp1_path),
        tp1_doc_id,
        status="approved"
    )
    
    if not tp1_parser:
        print("ERROR: Failed to process tp1.pdf")
        return
    
    # Wait a bit for indexing
    import time
    print("\n[3] Waiting 3 seconds for indexing...")
    time.sleep(3)
    
    # Test listing proposals
    print(f"\n[4] Testing proposal listing...")
    try:
        from api.routes.reviewer import list_proposals
        from unittest.mock import MagicMock
        
        # Mock user
        mock_user = MagicMock()
        mock_user.get.return_value = "test_reviewer"
        
        # List all proposals
        result = list_proposals(
            status=None,
            sort_by="final_score",
            sort_order="desc",
            limit=100,
            offset=0,
            user=mock_user
        )
        
        print(f"[OK] Listed {len(result.proposals)} proposals")
        print(f"     Total: {result.total}")
        
        for prop in result.proposals:
            print(f"     - {prop.file_name}: status={prop.status}, final_score={prop.final_score}")
        
        # List only approved
        approved_result = list_proposals(
            status="approved",
            sort_by="final_score",
            sort_order="desc",
            limit=100,
            offset=0,
            user=mock_user
        )
        
        print(f"\n[OK] Listed {len(approved_result.proposals)} approved proposals")
        
    except Exception as e:
        print(f"[ERROR] Failed to list proposals: {e}")
        import traceback
        traceback.print_exc()
    
    print(f"\n{'='*60}")
    print("TEST COMPLETE")
    print(f"{'='*60}")
    print("\nTo test the reviewer dashboard:")
    print("1. Start the API server: python run_api.py")
    print("2. Open: http://localhost:8000/reviewer-dashboard.html")
    print("3. You should see the proposals listed with scores and status indicators")


if __name__ == "__main__":
    test_reviewer_dashboard()

