"""Evaluation routes."""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from api.middleware.auth import verify_firebase_token
from services.evaluation import create_evaluation_graph
from services.evaluation.graph import create_applicant_evaluation_graph
from services.evaluation.background_evaluator import run_remaining_evaluation_nodes
from services.scoring import aggregate_scores, generate_report, make_decision
from services.database import MongoDBClient
from services.vectorstore import QdrantClient

router = APIRouter()


class EvaluateRequest(BaseModel):
    """Evaluation request."""
    proposal_id: str
    proposal_text: str
    proposal_chunks: List[Dict[str, Any]]
    metadata: Dict[str, Any]
    file_hash: Optional[str] = None  # Optional file hash for exact duplicate detection
    evaluation_type: Optional[str] = "full"  # "applicant" (Novelty + Financial) or "full" (all 6 nodes)


@router.post("/{proposal_id}/evaluate")
async def evaluate_proposal(
    proposal_id: str,
    request: EvaluateRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(verify_firebase_token),
):
    """Evaluate a proposal."""
    try:
        # Get Qdrant client for document retrieval
        qdrant_client = QdrantClient(collection_name="proposals")
        
        # Check for exact duplicate by file_hash first (most reliable)
        file_hash = request.metadata.get("file_hash") or request.file_hash
        exact_duplicate_doc_id = None
        
        print(f"DEBUG evaluation: Checking for duplicates. file_hash from request: {file_hash}")
        print(f"DEBUG evaluation: request.metadata: {request.metadata.get('file_hash')}")
        print(f"DEBUG evaluation: request.file_hash: {request.file_hash}")
        
        if file_hash:
            try:
                print(f"DEBUG evaluation: Searching for documents with file_hash: {file_hash[:16]}...")
                # Use native Qdrant client for metadata filtering (more reliable)
                from qdrant_client import QdrantClient as NativeQdrantClient
                from config.settings import Settings
                
                native_client = NativeQdrantClient(
                    url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
                    api_key=Settings.QDRANT_API_KEY,
                )
                
                # Search using scroll to get all documents, then filter by metadata
                print(f"DEBUG evaluation: Using native Qdrant client to search for file_hash")
                scroll_result = native_client.scroll(
                    collection_name="proposals",
                    limit=1000,  # Get many documents
                    with_payload=True,
                    with_vectors=False,
                )
                
                print(f"DEBUG evaluation: Scrolled {len(scroll_result[0])} documents from Qdrant")
                
                # Find documents with matching file_hash
                # LangChain stores metadata in payload['metadata'], not directly in payload
                for i, point in enumerate(scroll_result[0]):
                    if point.payload:
                        # Get metadata from nested structure
                        metadata = point.payload.get("metadata", {}) if isinstance(point.payload.get("metadata"), dict) else {}
                        point_hash = metadata.get("file_hash")
                        point_doc_id = metadata.get("doc_id")
                        
                        # Debug: print first few payloads to see structure
                        if i < 3:
                            print(f"DEBUG evaluation: Point {i} payload keys: {list(point.payload.keys())[:10]}")
                            if metadata:
                                print(f"DEBUG evaluation: Point {i} metadata keys: {list(metadata.keys())[:10]}")
                            print(f"DEBUG evaluation: Point {i} doc_id: {point_doc_id}, file_hash: {point_hash[:16] if point_hash else 'None'}...")
                        
                        if point_hash == file_hash and point_doc_id and point_doc_id != proposal_id:
                            exact_duplicate_doc_id = point_doc_id
                            print(f"DEBUG evaluation: ✅ Found exact duplicate by file_hash: {exact_duplicate_doc_id}")
                            break
                    else:
                        if i < 3:
                            print(f"DEBUG evaluation: Point {i} has no payload")
                
                if not exact_duplicate_doc_id:
                    print(f"DEBUG evaluation: No duplicate found with file_hash {file_hash[:16]}...")
                    # Debug: check if any documents have this hash at all
                    matching_hashes = []
                    for point in scroll_result[0]:
                        if point.payload:
                            metadata = point.payload.get("metadata", {}) if isinstance(point.payload.get("metadata"), dict) else {}
                            ph = metadata.get("file_hash")
                            if ph == file_hash:
                                matching_hashes.append(metadata.get("doc_id"))
                    if matching_hashes:
                        print(f"DEBUG evaluation: Found {len(matching_hashes)} documents with matching hash: {matching_hashes}")
                        if proposal_id in matching_hashes:
                            print(f"DEBUG evaluation: Current proposal_id {proposal_id} is in matching list, but no other doc_id found")
                    
            except Exception as e:
                print(f"DEBUG evaluation: Error checking file_hash: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"DEBUG evaluation: No file_hash provided, skipping exact duplicate check")
        
        # Try to get the actual document text from Qdrant if proposal_text is too short
        proposal_text = request.proposal_text
        original_text_length = len(proposal_text)
        extracted_sections = None  # Initialize for later use
        
        print(f"DEBUG evaluation: Original proposal_text length: {original_text_length} chars")
        
        # ALWAYS try to get full text from Qdrant for better similarity matching
        # The sample text (140 chars) is not enough for accurate similarity
        try:
            print(f"DEBUG evaluation: Attempting to retrieve full document text from Qdrant for doc_id: {proposal_id}")
            # Use native Qdrant client with filter to get chunks directly (exclude metadata-only points)
            from qdrant_client import QdrantClient as NativeQdrantClient
            from qdrant_client.models import Filter, FieldCondition, MatchValue, IsNullCondition
            from config.settings import Settings
            
            native_client = NativeQdrantClient(
                url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
                api_key=Settings.QDRANT_API_KEY,
            )
            
            # Get chunks using scroll with filter - exclude metadata-only points
            # Try to retrieve, catch and handle if collection doesn't exist
            print(f"DEBUG evaluation: Using native Qdrant client to retrieve chunks for doc_id")
            scroll_result = None
            try:
                scroll_result = native_client.scroll(
                    collection_name="proposals",
                    scroll_filter=Filter(
                        must=[
                            FieldCondition(
                                key="doc_id",
                                match=MatchValue(value=proposal_id)
                            ),
                        ],
                        # Exclude metadata-only points
                        must_not=[
                            FieldCondition(
                                key="is_metadata_point",
                                match=MatchValue(value=True)
                            ),
                        ]
                    ),
                    limit=1000,  # Get all chunks for this document
                    with_payload=True,
                    with_vectors=False,
                )
                
                print(f"DEBUG evaluation: Retrieved {len(scroll_result[0])} chunks from Qdrant")
            except Exception as scroll_error:
                error_msg = str(scroll_error)
                if "doesn't exist" in error_msg.lower() or "404" in error_msg or "not found" in error_msg.lower():
                    print(f"WARNING: Collection 'proposals' does not exist. Document may not have been processed yet. Skipping chunk retrieval.")
                    scroll_result = ([], None)  # Empty result tuple
                else:
                    raise  # Re-raise other errors
            
            # Extract chunks from points
            chunks_by_index = {}
            if scroll_result and scroll_result[0] and len(scroll_result[0]) > 0:
                for point in scroll_result[0]:
                    if not point.payload:
                        continue
                    
                    # Skip metadata-only points
                    if point.payload.get("is_metadata_point", False):
                        continue
                    
                    # LangChain stores page_content directly in payload for document chunks
                    # For metadata points, it might be in payload or metadata nested structure
                    page_content = None
                    
                    # Check payload directly first (LangChain standard)
                    if "page_content" in point.payload:
                        page_content = point.payload["page_content"]
                    # Check nested metadata structure
                    elif "metadata" in point.payload:
                        metadata_obj = point.payload["metadata"]
                        if isinstance(metadata_obj, dict):
                            page_content = metadata_obj.get("page_content")
                    
                    # Skip metadata placeholder points and invalid content
                    if (not page_content or 
                        not isinstance(page_content, str) or 
                        len(page_content.strip()) == 0 or
                        page_content == "[METADATA_POINT]"):
                        continue
                    
                    # Also skip if this looks like a metadata-only point
                    if point.payload.get("is_metadata_point", False):
                        continue
                    
                    # Get chunk_index
                    chunk_idx = point.payload.get("chunk_index", 999)
                    if chunk_idx == 999 and "metadata" in point.payload:
                        metadata = point.payload["metadata"]
                        if isinstance(metadata, dict):
                            chunk_idx = metadata.get("chunk_index", 999)
                    
                    chunks_by_index[chunk_idx] = page_content
            
            # Sort by chunk index and combine
            if chunks_by_index:
                sorted_chunks = [chunks_by_index[i] for i in sorted(chunks_by_index.keys())]
                proposal_text = "\n\n".join(sorted_chunks)
                print(f"DEBUG evaluation: ✅ Retrieved full document text: {len(proposal_text)} chars from {len(sorted_chunks)} chunks")
            else:
                print(f"DEBUG evaluation: No chunks found for doc_id {proposal_id}, trying parser_output fallback...")
                # Fallback: extract text from parser_output sections
                try:
                    from services.vectorstore import QdrantManager
                    qdrant_manager = QdrantManager(collection_name="proposals")
                    parser_data = qdrant_manager.get_document_metadata(proposal_id)
                    if parser_data and parser_data.get("parser_output"):
                        parser_output = parser_data["parser_output"]
                        sections = parser_output.get("sections", [])
                        section_texts = []
                        for section in sections:
                            text = section.get("text", "")
                            if text and isinstance(text, str):
                                section_texts.append(text)
                        if section_texts:
                            proposal_text = "\n\n".join(section_texts)
                            print(f"DEBUG evaluation: ✅ Retrieved text from parser_output sections: {len(proposal_text)} chars")
                except Exception as fallback_error:
                    print(f"DEBUG evaluation: Fallback method also failed: {fallback_error}")
                    print(f"DEBUG evaluation: Using provided proposal_text ({len(proposal_text)} chars)")
            
            # Try to retrieve extracted sections from first chunk's metadata
            extracted_sections = None
            if scroll_result and scroll_result[0] and len(scroll_result[0]) > 0:
                for point in scroll_result[0]:
                    if not point.payload:
                        continue
                    payload = point.payload
                    # Skip metadata points
                    if payload.get("is_metadata_point", False):
                        continue
                    
                    point_doc_id = payload.get("doc_id")
                    chunk_idx = payload.get("chunk_index", 999)
                    if point_doc_id == proposal_id and chunk_idx == 0:
                        extracted_sections = payload.get("extracted_sections")
                        if not extracted_sections and "metadata" in payload:
                            metadata_dict = payload["metadata"]
                            if isinstance(metadata_dict, dict):
                                extracted_sections = metadata_dict.get("extracted_sections")
                        if extracted_sections:
                            print(f"DEBUG evaluation: ✅ Retrieved extracted sections from metadata")
                            break
                
        except Exception as e:
            print(f"DEBUG evaluation: Could not retrieve full text from Qdrant: {e}, using provided text")
            import traceback
            traceback.print_exc()
        
        # If we still have short text, at least try to get more
        if len(proposal_text) < 500:
            # This is a fallback - we already tried above
            print(f"DEBUG evaluation: Text still too short after retrieval attempt")
        
        # Create evaluation graph
        graph = create_evaluation_graph()
        
        # Initialize state
        # Add file_hash and exact_duplicate info to metadata for novelty node
        metadata = {**request.metadata, "user_id": user["user_id"]}
        if file_hash:
            metadata["file_hash"] = file_hash
        if exact_duplicate_doc_id:
            metadata["exact_duplicate_doc_id"] = exact_duplicate_doc_id
        
        initial_state = {
            "proposal_id": proposal_id,
            "proposal_text": proposal_text,  # Use potentially retrieved full text
            "proposal_chunks": request.proposal_chunks,
            "metadata": metadata,
            # S&T-FIRST evaluation results
            "novelty_result": {},
            "technical_result": {},
            "potential_impact_result": {},
            "commercialization_result": {},
            "team_result": {},
            # Legacy results (for backward compatibility)
            "financial_result": {},
            "compliance_result": {},
            "risk_result": {},
            "final_score": 0.0,
        }
        
        # Add extracted sections if available
        if 'extracted_sections' in locals() and extracted_sections:
            initial_state["extracted_sections"] = extracted_sections
        
        # Check proposal status - reject evaluation if proposal is rejected
        try:
            from services.vectorstore import QdrantManager
            qdrant_manager = QdrantManager(collection_name="proposals")
            proposal_metadata = qdrant_manager.get_document_metadata(proposal_id)
            
            if proposal_metadata:
                proposal_status = proposal_metadata.get("status", "unknown")
                if proposal_status == "rejected":
                    raise HTTPException(
                        status_code=400,
                        detail="Cannot evaluate proposal with status 'rejected'. The proposal has been rejected and cannot be processed further."
                    )
            
            # Try to retrieve parser output from Qdrant (stored in first chunk's metadata)
            parser_output = qdrant_manager.get_parser_output(proposal_id)
            if parser_output:
                print(f"DEBUG evaluation: ✅ Retrieved parser output from Qdrant for financial analysis")
                # Add parser output to state for nodes to use
                initial_state["parser_output"] = parser_output
            else:
                print(f"DEBUG evaluation: Parser output not found in Qdrant for doc_id: {proposal_id}")
        except HTTPException:
            raise
        except Exception as e:
            print(f"DEBUG evaluation: Could not retrieve parser output: {e}")
        
        # Check evaluation type
        evaluation_type = request.evaluation_type or "full"
        is_applicant_evaluation = evaluation_type == "applicant"
        
        # For applicant evaluation, use applicant-only graph (Novelty + Financial)
        # For reviewer/full evaluation, use full graph
        if is_applicant_evaluation:
            print(f"DEBUG evaluation: Running APPLICANT evaluation (Novelty + Financial only) for {proposal_id}")
            applicant_graph = create_applicant_evaluation_graph()
            final_state = applicant_graph.invoke(initial_state)
            
            # Extract only Novelty and Financial results
            novelty_result = final_state.get("novelty_result", {})
            financial_result = final_state.get("financial_result", {})
            
            # Save applicant evaluation results to MongoDB
            db_client = MongoDBClient()
            db_client.save_applicant_evaluation_results(
                doc_id=proposal_id,
                novelty_result=novelty_result,
                financial_result=financial_result,
            )
            print(f"DEBUG: ✅ Saved applicant evaluation results (Novelty + Financial) to MongoDB for {proposal_id}")
            
            # Check status - if pending_approval (not rejected), trigger background task for remaining nodes
            try:
                from services.vectorstore import QdrantManager
                qdrant_manager = QdrantManager(collection_name="proposals")
                current_metadata = qdrant_manager.get_document_metadata(proposal_id)
                current_status = current_metadata.get("status", "pending_approval") if current_metadata else "pending_approval"
                
                # Update status to pending_approval
                qdrant_manager.update_approval_status(
                    proposal_id,
                    status="pending_approval",
                    approved=False,
                )
                
                # If status is pending_approval (not rejected), trigger background task IMMEDIATELY
                if current_status != "rejected":
                    print(f"DEBUG: Status is {current_status} (not rejected) - triggering background task for remaining 4 nodes...")
                    # Trigger background task to run remaining evaluation nodes (Technical, Impact, Commercialization, Team)
                    background_tasks.add_task(run_remaining_evaluation_nodes, proposal_id)
                    print(f"DEBUG: ✅ Background task queued for remaining evaluation nodes")
                else:
                    print(f"DEBUG: Status is rejected - skipping background task")
                    
            except Exception as e:
                print(f"WARNING: Could not check status or trigger background task: {e}")
                import traceback
                traceback.print_exc()
            
            # Return applicant results (for display in applicant dashboard)
            return {
                "proposal_id": proposal_id,
                "evaluation_type": "applicant",
                "module_scores": {
                    "novelty": novelty_result,
                    "financial": financial_result,
                },
                "message": "Applicant evaluation complete (Novelty + Financial). Remaining nodes will be evaluated in background.",
            }
        else:
            # Full evaluation - for reviewer dashboard
            # First check if applicant evaluation results exist (Novelty + Financial)
            db_client = MongoDBClient()
            applicant_results = db_client.get_applicant_evaluation_results(proposal_id)
            
            novelty_result = None
            financial_result = None
            
            if applicant_results:
                novelty_result = applicant_results.get("novelty_result", {})
                financial_result = applicant_results.get("financial_result", {})
                print(f"DEBUG evaluation: ✅ Found pre-calculated applicant results - Novelty: {bool(novelty_result)}, Financial: {bool(financial_result)}")
                print(f"DEBUG evaluation: Using pre-calculated novelty and financial metrics, running only remaining 4 nodes (Technical, Impact, Commercialization, Team)")
            else:
                print(f"DEBUG evaluation: ⚠️ No applicant evaluation results found - will run all 6 nodes including Novelty and Financial")
            
            # If we have pre-calculated results, use them and skip novelty/financial nodes
            if novelty_result and financial_result:
                # Pre-populate state with applicant results
                initial_state["novelty_result"] = novelty_result
                initial_state["financial_result"] = financial_result
                
                # Create a graph with only the remaining 4 nodes (skip novelty and financial)
                from langgraph.graph import StateGraph, END
                from services.evaluation.state import EvaluationState
                from services.evaluation.nodes import (
                    technical_node,
                    potential_impact_node,
                    commercialization_node,
                    team_node,
                )
                
                remaining_workflow = StateGraph(EvaluationState)
                remaining_workflow.add_node("technical", technical_node)
                remaining_workflow.add_node("potential_impact", potential_impact_node)
                remaining_workflow.add_node("commercialization", commercialization_node)
                remaining_workflow.add_node("team", team_node)
                
                remaining_workflow.set_entry_point("technical")
                remaining_workflow.add_edge("technical", "potential_impact")
                remaining_workflow.add_edge("potential_impact", "commercialization")
                remaining_workflow.add_edge("commercialization", "team")
                remaining_workflow.add_edge("team", END)
                
                remaining_graph = remaining_workflow.compile()
                print(f"DEBUG evaluation: Running remaining 4 evaluation nodes (skipping Novelty and Financial)...")
                final_state = remaining_graph.invoke(initial_state)
                
                # Use pre-calculated novelty and financial results
                final_state["novelty_result"] = novelty_result
                final_state["financial_result"] = financial_result
            else:
                # No pre-calculated results - run full evaluation including novelty and financial
                print(f"DEBUG evaluation: Running FULL evaluation (all 6 nodes) for {proposal_id}")
                final_state = graph.invoke(initial_state)
        
        # Extract module results - S&T-FIRST criteria (for full evaluation)
        module_results = {
            "novelty": final_state.get("novelty_result", {}),
            "technical": final_state.get("technical_result", {}),
            "potential_impact": final_state.get("potential_impact_result", {}),
            "commercialization": final_state.get("commercialization_result", {}),
            "team": final_state.get("team_result", {}),
            # Legacy nodes (for backward compatibility)
            "financial": final_state.get("financial_result", {}),
            "compliance": final_state.get("compliance_result", {}),
            "risk": final_state.get("risk_result", {}),
        }
        
        # Aggregate scores
        final_score = aggregate_scores(module_results)
        
        # Make decision
        recommendation = make_decision(final_score, module_results)
        
        # Generate report
        report = generate_report(
            proposal_id,
            module_results,
            final_score,
            recommendation,
        )
        
        # Save to MongoDB (or in-memory fallback)
        db_client = MongoDBClient()
        saved = db_client.save_evaluation_result(proposal_id, report.to_dict())
        
        # Also save reviewer evaluation results to MongoDB
        reviewer_results = {
            "novelty_result": final_state.get("novelty_result", {}),
            "financial_result": final_state.get("financial_result", {}),
            "technical_result": final_state.get("technical_result", {}),
            "potential_impact_result": final_state.get("potential_impact_result", {}),
            "commercialization_result": final_state.get("commercialization_result", {}),
            "team_result": final_state.get("team_result", {}),
            "final_score": final_score,
            "recommendation": recommendation,
            "module_scores": report.to_dict().get("module_scores", {}),
        }
        db_client.save_reviewer_evaluation_results(proposal_id, reviewer_results)
        print(f"DEBUG: ✅ Saved reviewer evaluation results (all 6 nodes) to MongoDB for {proposal_id}")
        
        if not saved:
            # This shouldn't happen with in-memory fallback, but log if it does
            print(f"Warning: Failed to save evaluation result for {proposal_id}")
        
        # Also store evaluation result in Qdrant metadata for easy access
        # After evaluation, set status to pending_approval so it appears in reviewer dashboard
        try:
            from services.vectorstore import QdrantManager
            qdrant_manager = QdrantManager(collection_name="proposals")
            
            # Get current status to preserve it if it's not pending_approval
            current_metadata = qdrant_manager.get_document_metadata(proposal_id)
            current_status = current_metadata.get("status", "pending_approval") if current_metadata else "pending_approval"
            
            # If status was approved or processing, change to pending_approval for reviewer review
            if current_status in ["approved", "approved_and_processing"]:
                new_status = "pending_approval"
                approved_flag = False
            else:
                # Keep existing status (likely already pending_approval)
                new_status = current_status
                approved_flag = current_metadata.get("approved", False) if current_metadata else False
            
            qdrant_manager.update_approval_status(
                proposal_id,
                status=new_status,  # Set to pending_approval for reviewer review
                approved=approved_flag,  # Not approved until reviewer approves
                evaluation_result=report.to_dict(),  # Store evaluation result
            )
            print(f"DEBUG: Stored evaluation result in Qdrant metadata for {proposal_id}. Status set to {new_status} for reviewer review.")
        except Exception as e:
            print(f"WARNING: Could not store evaluation result in Qdrant: {e}")
        
        return report.to_dict()
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")


@router.get("/{proposal_id}/results")
async def get_results(
    proposal_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Get evaluation results for a proposal."""
    db_client = MongoDBClient()
    result = db_client.get_evaluation_result(proposal_id)
    
    if result is None:
        raise HTTPException(status_code=404, detail="Results not found")
    
    return result

