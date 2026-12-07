"""Reviewer routes - for managing proposals in review."""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Response
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
import base64
import io
import zipfile
import re
from api.middleware.auth import verify_firebase_token
from services.vectorstore import QdrantManager
from services.database.mongodb_client import MongoDBClient
from services.evaluation.background_evaluator import run_remaining_evaluation_nodes

router = APIRouter()


class ProposalSummary(BaseModel):
    """Proposal summary for reviewer dashboard."""
    doc_id: str
    file_name: str
    status: str
    submission_id: Optional[str] = None  # Submission ID
    issuing_authority_name: Optional[str] = None  # Issuing authority name
    created_at: Optional[str] = None
    approved: bool = False
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    rejected: bool = False
    rejected_by: Optional[str] = None
    rejected_at: Optional[str] = None
    rejection_reason: Optional[str] = None
    sections_count: int = 0
    final_score: Optional[float] = None
    novelty_score: Optional[float] = None
    commercialization_score: Optional[float] = None
    financial_score: Optional[float] = None
    technical_score: Optional[float] = None
    impact_score: Optional[float] = None
    team_score: Optional[float] = None
    applicant_id: Optional[str] = None  # Added applicant_id field


class UpdateStatusRequest(BaseModel):
    """Request to update proposal status."""
    status: str  # approved, rejected, ongoing, completed, pending_approval
    reviewer_reasoning: Optional[str] = None  # Reasoning for approval/rejection


@router.get("/proposals")
async def list_proposals(
    status: Optional[str] = None,
    applicant_id: Optional[str] = None,  # Filter by applicant
    sort_by: Optional[str] = "final_score",  # Sort field
    sort_order: Optional[str] = "desc",  # Sort order: asc or desc
    limit: Optional[int] = 100,  # Maximum number of results
    offset: Optional[int] = 0,  # Number of results to skip
    user: dict = Depends(verify_firebase_token),
):
    """List all proposals for reviewer dashboard.
    
    Fetches proposals directly from MongoDB (primary source of truth).
    
    Args:
        status: Optional status filter (pending_approval, approved, rejected, etc.)
        applicant_id: Optional filter by applicant ID
        sort_by: Field to sort by (default: final_score)
        sort_order: Sort order - 'asc' or 'desc' (default: desc)
        limit: Maximum number of results to return (default: 100)
        offset: Number of results to skip for pagination (default: 0)
        user: Authenticated user (from middleware)
    
    Returns:
        List of proposal summaries with scores and status
    """
    try:
        # Fetch proposals directly from MongoDB
        db_client = MongoDBClient()
        mongo_proposals = db_client.list_all_proposals(status=status, applicant_id=applicant_id)
        
        print(f"DEBUG: Found {len(mongo_proposals)} proposals from MongoDB")
        
        proposals = []
        for proposal_doc in mongo_proposals:
            try:
                doc_id = proposal_doc.get("doc_id")
                if not doc_id:
                    continue
                
                # Extract basic information
                metadata = proposal_doc.get("metadata", {})
                parser_output = proposal_doc.get("parser_output", {})
                
                # Get file name from multiple possible locations
                file_name = (
                    proposal_doc.get("file_name") or 
                    metadata.get("file_name") or 
                    proposal_doc.get("pdf_storage", {}).get("file_name") or 
                    "Unknown"
                )
                
                proposal_status = proposal_doc.get("status", "unknown")
                created_at = proposal_doc.get("created_at") or metadata.get("created_at")
                applicant_id_value = proposal_doc.get("applicant_id") or metadata.get("applicant_id") or metadata.get("user_id")
                
                # Extract submission_id and issuing_authority_name from metadata
                submission_id = proposal_doc.get("submission_id") or metadata.get("submission_id")
                issuing_authority_name = proposal_doc.get("issuing_authority_name") or metadata.get("issuing_authority_name")
                
                # Extract approval/rejection information
                approved = proposal_doc.get("approved", False)
                approved_by = proposal_doc.get("approved_by")
                approved_at = proposal_doc.get("approved_at")
                rejected = proposal_doc.get("rejected", False)
                rejected_by = proposal_doc.get("rejected_by")
                rejected_at = proposal_doc.get("rejected_at")
                rejection_reason = proposal_doc.get("rejection_reason")
                
                # Get sections count
                sections_count = 0
                if parser_output:
                    if isinstance(parser_output, dict):
                        sections = parser_output.get("sections", [])
                        sections_count = len(sections) if sections else 0
                
                # Extract evaluation results
                final_score = None
                novelty_score = None
                commercialization_score = None
                financial_score = None
                technical_score = None
                impact_score = None
                team_score = None
                
                # Get evaluation results from MongoDB document
                evaluation_results = proposal_doc.get("evaluation_results", {})
                reviewer_results = evaluation_results.get("reviewer_dashboard")
                
                if reviewer_results:
                    # Extract scores from reviewer evaluation results
                    final_score = reviewer_results.get("final_score")
                    module_scores = reviewer_results.get("module_scores", {})
                    
                    novelty = module_scores.get("novelty", {})
                    novelty_score = novelty.get("score") or novelty.get("novelty_score")
                    
                    commercialization = module_scores.get("commercialization", {})
                    commercialization_score = commercialization.get("score")
                    
                    financial = module_scores.get("financial", {})
                    financial_score = financial.get("score") or financial.get("financial_score")
                    
                    technical = module_scores.get("technical", {})
                    technical_score = technical.get("score")
                    
                    impact = module_scores.get("potential_impact", {})
                    impact_score = impact.get("score")
                    
                    team = module_scores.get("team", {})
                    team_score = team.get("score")
                
                proposal_summary = ProposalSummary(
                    doc_id=doc_id,
                    file_name=file_name,
                    status=proposal_status,
                    submission_id=submission_id,
                    issuing_authority_name=issuing_authority_name,
                    created_at=created_at,
                    approved=approved,
                    approved_by=approved_by,
                    approved_at=approved_at,
                    rejected=rejected,
                    rejected_by=rejected_by,
                    rejected_at=rejected_at,
                    rejection_reason=rejection_reason,
                    sections_count=sections_count,
                    final_score=final_score,
                    novelty_score=novelty_score,
                    commercialization_score=commercialization_score,
                    financial_score=financial_score,
                    technical_score=technical_score,
                    impact_score=impact_score,
                    team_score=team_score,
                    applicant_id=applicant_id_value,
                )
                
                proposals.append(proposal_summary)
            except Exception as e:
                print(f"ERROR processing proposal {proposal_doc.get('doc_id', 'unknown')}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        # Sort proposals based on sort_by and sort_order parameters
        reverse_sort = (sort_order or "desc").lower() == "desc"
        sort_field = (sort_by or "final_score").lower()
        
        def get_sort_key(proposal):
            """Get sort key based on sort_field."""
            if sort_field == "final_score":
                return (proposal.final_score if proposal.final_score is not None else -1, 
                        proposal.created_at or "")
            elif sort_field == "created_at":
                return (proposal.created_at or "",)
            elif sort_field == "file_name":
                return (proposal.file_name or "",)
            elif sort_field == "status":
                return (proposal.status or "",)
            else:
                # Default to final_score
                return (proposal.final_score if proposal.final_score is not None else -1,
                        proposal.created_at or "")
        
        proposals.sort(key=get_sort_key, reverse=reverse_sort)
        
        # Apply pagination (offset and limit)
        total_count = len(proposals)
        paginated_proposals = proposals[offset:offset + limit] if limit else proposals[offset:]
        
        return {
            "proposals": [proposal.dict() for proposal in paginated_proposals],
            "total": total_count,
            "limit": limit,
            "offset": offset,
        }
        
    except Exception as e:
        print(f"ERROR in list_proposals: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to list proposals: {str(e)}")


@router.post("/proposals/{doc_id}/status")
async def update_proposal_status(
    doc_id: str,
    request: UpdateStatusRequest,
    user: dict = Depends(verify_firebase_token),
):
    """Update proposal status (approve, reject, mark as ongoing/completed).
    
    Args:
        doc_id: Document ID
        request: Update status request with new status and optional reasoning
        user: Authenticated user (from middleware)
    
    Returns:
        Updated proposal status
    """
    try:
        print(f"DEBUG: POST /proposals/{doc_id}/status - Updating proposal status to {request.status}")
        
        # Check MongoDB first (like evaluation endpoint does)
        db_client = MongoDBClient()
        proposal = db_client.get_proposal_complete(doc_id)
        
        qdrant_manager = QdrantManager(collection_name="proposals")
        
        # Get current metadata from Qdrant
        current_metadata = qdrant_manager.get_document_metadata(doc_id)
        
        # If not in Qdrant but exists in MongoDB, create it in Qdrant or use MongoDB data
        if not current_metadata and proposal:
            print(f"DEBUG: Proposal found in MongoDB but not in Qdrant for {doc_id}")
            # Create basic metadata in Qdrant from MongoDB data
            try:
                qdrant_manager.update_approval_status(
                    doc_id,
                    status=proposal.get("status", "pending_approval"),
                    approved=proposal.get("approved", False),
                    rejected=proposal.get("rejected", False),
                )
                current_metadata = qdrant_manager.get_document_metadata(doc_id)
                print(f"DEBUG: Created Qdrant entry for {doc_id}")
            except Exception as e:
                print(f"WARNING: Could not create Qdrant entry: {e}, will use MongoDB data")
                # Use MongoDB data as fallback
                current_metadata = {
                    "status": proposal.get("status", "pending_approval"),
                    "approved": proposal.get("approved", False),
                    "rejected": proposal.get("rejected", False),
                    "approved_by": proposal.get("approved_by"),
                    "approved_at": proposal.get("approved_at"),
                    "rejected_by": proposal.get("rejected_by"),
                    "rejected_at": proposal.get("rejected_at"),
                    "rejection_reason": proposal.get("rejection_reason"),
                }
        
        # If still not found, check in-memory storage directly
        if not current_metadata and not proposal:
            print(f"DEBUG: Proposal not found in MongoDB or Qdrant, checking in-memory storage for {doc_id}")
            # Check in-memory storage directly
            if hasattr(db_client.__class__, "_proposals_complete"):
                in_memory_proposals = list(db_client.__class__._proposals_complete.keys())
                print(f"DEBUG: Available proposals in memory: {len(in_memory_proposals)} proposals")
                if doc_id in db_client.__class__._proposals_complete:
                    print(f"DEBUG: Found proposal in in-memory storage, using it")
                    proposal = db_client.__class__._proposals_complete[doc_id]
                    current_metadata = {
                        "status": proposal.get("status", "pending_approval"),
                        "approved": proposal.get("approved", False),
                        "rejected": proposal.get("rejected", False),
                        "approved_by": proposal.get("approved_by"),
                        "approved_at": proposal.get("approved_at"),
                        "rejected_by": proposal.get("rejected_by"),
                        "rejected_at": proposal.get("rejected_at"),
                        "rejection_reason": proposal.get("rejection_reason"),
                    }
                else:
                    print(f"ERROR: Proposal {doc_id} not found in in-memory storage")
                    print(f"DEBUG: Sample doc_ids in memory: {in_memory_proposals[:3] if in_memory_proposals else 'None'}")
                    raise HTTPException(status_code=404, detail=f"Proposal not found. Available proposals: {len(in_memory_proposals)}")
            else:
                print(f"ERROR: Proposal not found and _proposals_complete not available")
                raise HTTPException(status_code=404, detail="Proposal not found")
        
        # Ensure we have current_metadata (use proposal data if Qdrant metadata is still missing)
        if not current_metadata and proposal:
            current_metadata = {
                "status": proposal.get("status", "pending_approval"),
                "approved": proposal.get("approved", False),
                "rejected": proposal.get("rejected", False),
                "approved_by": proposal.get("approved_by"),
                "approved_at": proposal.get("approved_at"),
                "rejected_by": proposal.get("rejected_by"),
                "rejected_at": proposal.get("rejected_at"),
                "rejection_reason": proposal.get("rejection_reason"),
            }
        
        reviewer_id = user.get("user_id", "unknown")
        new_status = request.status
        
        # Determine approval/rejection flags based on status
        approved = False
        rejected = False
        
        if new_status == "approved":
            approved = True
            rejected = False
        elif new_status == "rejected":
            approved = False
            rejected = True
        else:
            # For ongoing, completed, pending_approval - no change to approval flags
            approved = current_metadata.get("approved", False)
            rejected = current_metadata.get("rejected", False)
        
        # Update approval status in Qdrant (try to update, but don't fail if Qdrant is not available)
        try:
            qdrant_manager.update_approval_status(
                doc_id,
                status=new_status,
                approved=approved,
                approved_by=reviewer_id if approved else current_metadata.get("approved_by"),
                approved_at=datetime.utcnow().isoformat() if approved else current_metadata.get("approved_at"),
                rejected=rejected,
                rejected_by=reviewer_id if rejected else current_metadata.get("rejected_by"),
                rejected_at=datetime.utcnow().isoformat() if rejected else current_metadata.get("rejected_at"),
                rejection_reason=request.reviewer_reasoning if rejected else current_metadata.get("rejection_reason"),
            )
            print(f"DEBUG: ✅ Updated Qdrant status to {new_status} for {doc_id}")
        except Exception as e:
            print(f"WARNING: Could not update Qdrant status (will continue with MongoDB update): {e}")
        
        # Also update MongoDB if proposal exists there
        try:
            if proposal:
                # Update proposal status in MongoDB
                client = db_client._get_client()
                if client is not None:
                    try:
                        collection = db_client._db["proposals"]
                        update_data = {
                            "status": new_status,
                            "updated_at": datetime.utcnow().isoformat(),
                        }
                        if approved:
                            update_data["approved"] = True
                            update_data["approved_by"] = reviewer_id
                            update_data["approved_at"] = datetime.utcnow().isoformat()
                        if rejected:
                            update_data["rejected"] = True
                            update_data["rejected_by"] = reviewer_id
                            update_data["rejected_at"] = datetime.utcnow().isoformat()
                            update_data["rejection_reason"] = request.reviewer_reasoning
                        
                        collection.update_one(
                            {"doc_id": doc_id},
                            {"$set": update_data},
                            upsert=False
                        )
                        print(f"DEBUG: ✅ Proposal status updated to {new_status} in MongoDB for {doc_id}")
                    except Exception as e:
                        print(f"WARNING: Could not update MongoDB collection: {e}")
                
                # Also update in-memory storage
                if hasattr(db_client.__class__, "_proposals_complete") and doc_id in db_client.__class__._proposals_complete:
                    db_client.__class__._proposals_complete[doc_id]["status"] = new_status
                    db_client.__class__._proposals_complete[doc_id]["updated_at"] = datetime.utcnow().isoformat()
                    if approved:
                        db_client.__class__._proposals_complete[doc_id]["approved"] = True
                        db_client.__class__._proposals_complete[doc_id]["approved_by"] = reviewer_id
                        db_client.__class__._proposals_complete[doc_id]["approved_at"] = datetime.utcnow().isoformat()
                    if rejected:
                        db_client.__class__._proposals_complete[doc_id]["rejected"] = True
                        db_client.__class__._proposals_complete[doc_id]["rejected_by"] = reviewer_id
                        db_client.__class__._proposals_complete[doc_id]["rejected_at"] = datetime.utcnow().isoformat()
                        db_client.__class__._proposals_complete[doc_id]["rejection_reason"] = request.reviewer_reasoning
                    print(f"DEBUG: ✅ Proposal status updated in in-memory storage for {doc_id}")
        except Exception as e:
            print(f"WARNING: Could not update MongoDB: {e}")
            import traceback
            traceback.print_exc()
        
        return {
            "doc_id": doc_id,
            "status": new_status,
            "approved": approved,
            "rejected": rejected,
            "updated_by": reviewer_id,
            "updated_at": datetime.utcnow().isoformat(),
            "reviewer_reasoning": request.reviewer_reasoning if request.reviewer_reasoning else None,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in update_proposal_status: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to update proposal status: {str(e)}")


@router.get("/proposals/{doc_id}/export")
async def export_proposal(
    doc_id: str,
    include_analysis: bool = True,
    user: dict = Depends(verify_firebase_token),
):
    """Export proposal as ZIP file containing PDF and evaluation metadata JSON.
    
    Args:
        doc_id: Document ID
        include_analysis: Whether to include evaluation analysis
        user: Authenticated user (from middleware)
    
    Returns:
        ZIP file with PDF and evaluation JSON
    """
    try:
        print(f"DEBUG: GET /proposals/{doc_id}/export - include_analysis={include_analysis}")
        
        # Get proposal from MongoDB first
        db_client = MongoDBClient()
        proposal = db_client.get_proposal_complete(doc_id)
        
        # If not in MongoDB, check in-memory storage
        if not proposal:
            if hasattr(db_client.__class__, "_proposals_complete") and doc_id in db_client.__class__._proposals_complete:
                proposal = db_client.__class__._proposals_complete[doc_id]
                print(f"DEBUG: Found proposal in in-memory storage for export")
        
        if not proposal:
            raise HTTPException(status_code=404, detail="Proposal not found")
        
        # Get PDF data
        pdf_data = None
        pdf_storage = proposal.get("pdf_storage", {})
        file_name = proposal.get("file_name", f"proposal_{doc_id}.pdf")
        
        if pdf_storage.get("type") == "base64" and pdf_storage.get("base64_data"):
            pdf_data = base64.b64decode(pdf_storage["base64_data"])
        elif pdf_storage.get("type") == "gridfs" and pdf_storage.get("gridfs_id"):
            try:
                from gridfs import GridFS
                from bson import ObjectId
                client = db_client._get_client()
                if client:
                    fs = GridFS(db_client._db)
                    gridfs_id = pdf_storage["gridfs_id"]
                    if isinstance(gridfs_id, str):
                        gridfs_id = ObjectId(gridfs_id)
                    grid_file = fs.get(gridfs_id)
                    pdf_data = grid_file.read()
            except Exception as e:
                print(f"WARNING: Could not retrieve PDF from GridFS: {e}")
        elif hasattr(db_client.__class__, "_pdf_storage") and doc_id in db_client.__class__._pdf_storage:
            pdf_data = base64.b64decode(db_client.__class__._pdf_storage[doc_id])
        
        if not pdf_data:
            raise HTTPException(status_code=404, detail="PDF not found for proposal")
        
        # Get evaluation metadata (not parsed JSON, just evaluation results)
        evaluation_metadata = None
        if include_analysis:
            evaluation_results = proposal.get("evaluation_results", {})
            reviewer_results = evaluation_results.get("reviewer_dashboard")
            
            if reviewer_results:
                evaluation_metadata = reviewer_results
            else:
                # Try to get from Qdrant as fallback
                try:
                    qdrant_manager = QdrantManager(collection_name="proposals")
                    metadata = qdrant_manager.get_document_metadata(doc_id)
                    if metadata and "evaluation_result" in metadata:
                        eval_result = metadata.get("evaluation_result")
                        if isinstance(eval_result, str):
                            try:
                                eval_result = json.loads(eval_result)
                            except:
                                pass
                        evaluation_metadata = eval_result
                except Exception as e:
                    print(f"WARNING: Could not get evaluation from Qdrant: {e}")
        
        # Create ZIP file in memory
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            # Add PDF
            zip_file.writestr(file_name, pdf_data)
            
            # Add evaluation metadata JSON
            if evaluation_metadata:
                eval_json = json.dumps(evaluation_metadata, indent=2, ensure_ascii=False)
                zip_file.writestr("evaluation_metadata.json", eval_json.encode('utf-8'))
        
        zip_buffer.seek(0)
        
        # Return ZIP file
        return StreamingResponse(
            io.BytesIO(zip_buffer.read()),
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename=proposal_{doc_id}_export.zip"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in export_proposal: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to export proposal: {str(e)}")


@router.get("/proposals/{doc_id}/evaluation")
async def get_proposal_evaluation(
    doc_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Get complete evaluation results for a proposal.
    
    Checks MongoDB first for stored reviewer evaluation results, falls back to Qdrant metadata.
    
    Args:
        doc_id: Document ID
        user: Authenticated user (from middleware)
    
    Returns:
        Complete evaluation results
    """
    try:
        print(f"DEBUG: GET /proposals/{doc_id}/evaluation - Attempting to fetch reviewer evaluation results")
        # Try MongoDB first for reviewer evaluation results
        db_client = MongoDBClient()
        reviewer_results = db_client.get_reviewer_evaluation_results(doc_id)
        
        if reviewer_results:
            print(f"DEBUG: ✅ Returning reviewer evaluation results from MongoDB for {doc_id}")
            print(f"DEBUG: Reviewer results keys: {list(reviewer_results.keys()) if reviewer_results else 'None'}")
            return reviewer_results
        else:
            print(f"DEBUG: ⚠️ No reviewer evaluation results found in MongoDB for {doc_id}, trying Qdrant fallback...")
        
        # Fallback to Qdrant metadata
        qdrant_manager = QdrantManager(collection_name="proposals")
        metadata = qdrant_manager.get_document_metadata(doc_id)
        
        if not metadata:
            raise HTTPException(status_code=404, detail="Proposal not found")
        
        evaluation_result = metadata.get("evaluation_result")
        if evaluation_result:
            if isinstance(evaluation_result, str):
                try:
                    evaluation_result = json.loads(evaluation_result)
                except:
                    pass
            return evaluation_result
        
        raise HTTPException(status_code=404, detail="Evaluation results not found")
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in get_proposal_evaluation: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get evaluation results: {str(e)}")


@router.post("/proposals/{doc_id}/evaluate")
async def trigger_full_evaluation(
    doc_id: str,
    background_tasks: BackgroundTasks,
    user: dict = Depends(verify_firebase_token),
):
    """Manually trigger full evaluation for a proposal (fallback if background task failed).
    
    This endpoint allows reviewers to manually trigger evaluation if:
    - Background evaluation failed
    - Evaluation results are missing
    - Re-evaluation is needed
    
    Args:
        doc_id: Document ID
        background_tasks: FastAPI background tasks
        user: Authenticated user (from middleware)
    
    Returns:
        Status message
    """
    try:
        # Check if proposal exists
        qdrant_manager = QdrantManager(collection_name="proposals")
        metadata = qdrant_manager.get_document_metadata(doc_id)
        
        if not metadata:
            raise HTTPException(status_code=404, detail="Proposal not found")
        
        # Check if proposal is rejected
        if metadata.get("status") == "rejected":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot evaluate rejected proposal. Rejection reason: {metadata.get('rejection_reason', 'N/A')}"
            )
        
        # Check if evaluation already exists
        db_client = MongoDBClient()
        existing_results = db_client.get_reviewer_evaluation_results(doc_id)
        
        if existing_results:
            print(f"DEBUG: Evaluation results already exist for {doc_id}, running anyway per reviewer request")
        
        # Trigger background evaluation (runs all remaining nodes if applicant evaluation exists, otherwise full evaluation)
        print(f"DEBUG: Reviewer manually triggered full evaluation for {doc_id}")
        background_tasks.add_task(run_remaining_evaluation_nodes, doc_id)
        
        return {
            "doc_id": doc_id,
            "message": "Full evaluation triggered. Results will be available shortly.",
            "triggered_by": user.get("user_id", "unknown"),
            "triggered_at": datetime.utcnow().isoformat(),
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in trigger_full_evaluation: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to trigger evaluation: {str(e)}")


@router.delete("/proposals/{doc_id}")
async def delete_proposal(
    doc_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Delete a proposal and all its associated data."""
    try:
        print(f"DEBUG: DELETE /proposals/{doc_id} - Deleting proposal")
        
        # Check MongoDB first (like other endpoints)
        db_client = MongoDBClient()
        proposal = db_client.get_proposal_complete(doc_id)
        print(f"DEBUG: Proposal found via get_proposal_complete: {proposal is not None}")
        
        # Also check in-memory storage directly (in case get_proposal_complete didn't find it)
        if not proposal:
            if hasattr(db_client.__class__, "_proposals_complete") and doc_id in db_client.__class__._proposals_complete:
                proposal = db_client.__class__._proposals_complete[doc_id]
                print(f"DEBUG: Found proposal in in-memory storage (direct check)")
        
        qdrant_manager = QdrantManager(collection_name="proposals")
        
        # Check if proposal exists in Qdrant
        metadata = None
        try:
            metadata = qdrant_manager.get_document_metadata(doc_id)
            print(f"DEBUG: Proposal found in Qdrant: {metadata is not None}")
        except Exception as e:
            print(f"WARNING: Error getting Qdrant metadata: {e}")
            metadata = None
        
        # Note: We'll attempt deletion from all locations even if proposal not found
        # This allows cleanup of orphaned data
        if not metadata and not proposal:
            print(f"WARNING: Proposal not found in MongoDB, Qdrant, or in-memory storage for {doc_id}")
            print(f"DEBUG: Will attempt deletion from all locations anyway (cleanup)")
            # List available proposals for debugging
            available_proposals = []
            if hasattr(db_client.__class__, "_proposals_complete"):
                available_proposals = list(db_client.__class__._proposals_complete.keys())
                print(f"DEBUG: Available proposals in memory: {len(available_proposals)}")
                if available_proposals:
                    print(f"DEBUG: Sample doc_ids: {available_proposals[:3]}")
        
        # Delete from Qdrant (all chunks and metadata) - try to delete even if metadata not found
        qdrant_deleted = False
        if metadata:
            try:
                success = qdrant_manager.delete_document(doc_id)
                if success:
                    qdrant_deleted = True
                    print(f"DEBUG: ✅ Deleted proposal from Qdrant for {doc_id}")
                else:
                    print(f"WARNING: Failed to delete from Qdrant for {doc_id}")
            except Exception as e:
                print(f"WARNING: Error deleting from Qdrant: {e}")
        else:
            print(f"DEBUG: Skipping Qdrant deletion (proposal not in Qdrant)")
        
        # Delete from MongoDB
        mongo_deleted = False
        if proposal:
            client = db_client._get_client()
            if client is not None:
                try:
                    collection = db_client._db["proposals"]
                    result = collection.delete_one({"doc_id": doc_id})
                    if result.deleted_count > 0:
                        mongo_deleted = True
                        print(f"DEBUG: ✅ Deleted proposal from MongoDB for {doc_id}")
                    else:
                        print(f"DEBUG: Proposal not found in MongoDB collection (may have been already deleted)")
                except Exception as e:
                    print(f"WARNING: Could not delete from MongoDB collection: {e}")
            
            # Also try to delete evaluation results and parser output
            try:
                db_client.delete_evaluation_result(doc_id)
                db_client.delete_parser_output(doc_id)
                print(f"DEBUG: ✅ Deleted evaluation results and parser output from MongoDB for {doc_id}")
            except Exception as e:
                print(f"WARNING: Could not delete evaluation results/parser output from MongoDB for {doc_id}: {e}")
        
        # Delete from in-memory storage
        in_memory_deleted = False
        if hasattr(db_client.__class__, "_proposals_complete") and doc_id in db_client.__class__._proposals_complete:
            del db_client.__class__._proposals_complete[doc_id]
            in_memory_deleted = True
            print(f"DEBUG: ✅ Deleted proposal from in-memory storage for {doc_id}")
        
        # Also delete PDF from in-memory storage if it exists
        if hasattr(db_client.__class__, "_pdf_storage") and doc_id in db_client.__class__._pdf_storage:
            del db_client.__class__._pdf_storage[doc_id]
            print(f"DEBUG: ✅ Deleted PDF from in-memory storage for {doc_id}")
        
        # Return success if deleted from at least one location, or if proposal wasn't found (cleanup attempted)
        if not qdrant_deleted and not mongo_deleted and not in_memory_deleted:
            if not metadata and not proposal:
                # Proposal wasn't found, but we tried to clean up - return success
                print(f"DEBUG: Proposal not found, but cleanup attempted - returning success")
                return {
                    "doc_id": doc_id,
                    "message": "Proposal not found, but cleanup attempted",
                    "deleted_by": user.get("user_id", "unknown"),
                    "deleted_at": datetime.utcnow().isoformat(),
                }
            else:
                raise HTTPException(status_code=500, detail="Failed to delete proposal from any storage location")
        
        return {
            "doc_id": doc_id,
            "message": "Proposal deleted successfully",
            "deleted_by": user.get("user_id", "unknown"),
            "deleted_at": datetime.utcnow().isoformat(),
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in delete_proposal: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to delete proposal: {str(e)}")


@router.get("/proposals/{doc_id}/pdf")
async def get_proposal_pdf(
    doc_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Get PDF file for a proposal.
    
    Args:
        doc_id: Document ID
        user: Authenticated user (from middleware)
    
    Returns:
        PDF file as response
    """
    try:
        db_client = MongoDBClient()
        proposal = db_client.get_proposal_complete(doc_id)
        
        if not proposal:
            raise HTTPException(status_code=404, detail="Proposal not found")
        
        # Get PDF data
        pdf_data = None
        pdf_storage = proposal.get("pdf_storage", {})
        file_name = proposal.get("file_name", f"proposal_{doc_id}.pdf")
        
        if pdf_storage.get("type") == "base64" and pdf_storage.get("base64_data"):
            pdf_data = base64.b64decode(pdf_storage["base64_data"])
        elif pdf_storage.get("type") == "gridfs" and pdf_storage.get("gridfs_id"):
            try:
                from gridfs import GridFS
                from bson import ObjectId
                client = db_client._get_client()
                if client:
                    fs = GridFS(db_client._db)
                    gridfs_id = pdf_storage["gridfs_id"]
                    if isinstance(gridfs_id, str):
                        gridfs_id = ObjectId(gridfs_id)
                    grid_file = fs.get(gridfs_id)
                    pdf_data = grid_file.read()
            except Exception as e:
                print(f"WARNING: Could not retrieve PDF from GridFS: {e}")
        elif hasattr(db_client.__class__, "_pdf_storage") and doc_id in db_client.__class__._pdf_storage:
            pdf_data = base64.b64decode(db_client.__class__._pdf_storage[doc_id])
        
        if not pdf_data:
            raise HTTPException(status_code=404, detail="PDF not found for proposal")
        
        return Response(
            content=pdf_data,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{file_name}"',
                "Content-Type": "application/pdf"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in get_proposal_pdf: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get PDF: {str(e)}")


@router.get("/dashboard/overview")
async def get_dashboard_overview(
    user: dict = Depends(verify_firebase_token),
):
    """Get dashboard overview statistics and top 11 proposals sorted by final score.
    
    Returns:
        Dashboard statistics including:
        - Total proposals count
        - Approval rate
        - Budget statistics
        - Average TRL
        - Average time to decision
        - Top 11 proposals with detailed information
        - Evaluation funnel counts
        - Risk vs Reward data
        - Strategic alignment data
    """
    try:
        db_client = MongoDBClient()
        
        # Get all proposals
        all_proposals = db_client.list_all_proposals()
        
        # Calculate statistics
        total_proposals = len(all_proposals)
        approved_count = sum(1 for p in all_proposals if p.get("approved", False))
        approval_rate = (approved_count / total_proposals * 100) if total_proposals > 0 else 0
        
        # Calculate budget statistics
        # Budget is stored in lakhs, so we'll work in lakhs throughout
        total_budget_utilized = 0  # Will accumulate in lakhs
        total_budget_available = 1000  # 200 lakhs = 2 crores (can be made configurable)
        proposals_with_budget = []
        
        # Calculate average TRL and time to decision
        trl_values = []
        time_to_decision_values = []
        
        # Evaluation funnel counts
        funnel_counts = {
            "submitted": 0,
            "initial_screening": 0,
            "technical_review": 0,
            "committee_vote": 0,
            "approved": 0
        }
        
        # Risk vs Reward data
        risk_reward_data = []
        
        # Process proposals for detailed stats
        proposals_with_scores = []
        for proposal_doc in all_proposals:
            try:
                doc_id = proposal_doc.get("doc_id")
                if not doc_id:
                    continue
                
                # Get evaluation results
                evaluation_results = proposal_doc.get("evaluation_results", {})
                reviewer_results = evaluation_results.get("reviewer_dashboard")
                
                if not reviewer_results:
                    print(f"DEBUG dashboard: No reviewer_results for {doc_id}")
                    continue
                
                # Debug: Print structure of reviewer_results
                print(f"DEBUG dashboard: reviewer_results keys for {doc_id}: {list(reviewer_results.keys())[:20]}")
                if "financial_result" in reviewer_results:
                    fr = reviewer_results.get("financial_result")
                    print(f"DEBUG dashboard: financial_result type: {type(fr)}")
                    if isinstance(fr, dict):
                        print(f"DEBUG dashboard: financial_result keys: {list(fr.keys())[:20]}")
                        print(f"DEBUG dashboard: financial_result.budget_total: {fr.get('budget_total')}")
                    elif isinstance(fr, list) and len(fr) > 0:
                        print(f"DEBUG dashboard: financial_result is a list with {len(fr)} items")
                        if isinstance(fr[0], dict):
                            print(f"DEBUG dashboard: financial_result[0] keys: {list(fr[0].keys())[:20]}")
                            print(f"DEBUG dashboard: financial_result[0].budget_total: {fr[0].get('budget_total')}")
                
                final_score = reviewer_results.get("final_score")
                if final_score is None:
                    continue
                
                # Extract module scores - handle case where it might be a list
                module_scores_raw = reviewer_results.get("module_scores", {})
                if isinstance(module_scores_raw, list) and len(module_scores_raw) > 0:
                    module_scores = module_scores_raw[0] if isinstance(module_scores_raw[0], dict) else {}
                elif isinstance(module_scores_raw, dict):
                    module_scores = module_scores_raw
                else:
                    module_scores = {}
                
                # Get technical_result directly from reviewer_results (where technical_node stores TRL)
                technical_result = reviewer_results.get("technical_result", {})
                if isinstance(technical_result, list) and len(technical_result) > 0:
                    technical_result = technical_result[0] if isinstance(technical_result[0], dict) else {}
                elif not isinstance(technical_result, dict):
                    technical_result = {}
                
                # Get technical score for TRL and feasibility - safely access
                technical = module_scores.get("technical", {}) if isinstance(module_scores, dict) else {}
                if isinstance(technical, list) and len(technical) > 0:
                    technical = technical[0] if isinstance(technical[0], dict) else {}
                elif not isinstance(technical, dict):
                    technical = {}
                technical_score = technical.get("score", 0) if isinstance(technical, dict) else 0
                
                # Extract TRL from technical_result.analysis.technology_readiness_level (primary source)
                technology_readiness_level = None
                if isinstance(technical_result, dict) and technical_result:
                    analysis = technical_result.get("analysis", {})
                    if isinstance(analysis, dict):
                        technology_readiness_level = (
                            analysis.get("technology_readiness_level") or
                            analysis.get("trl") or
                            None
                        )
                        # Convert to string then extract number if needed
                        if technology_readiness_level:
                            try:
                                # If it's a string like "6" or "6.0", extract the number
                                if isinstance(technology_readiness_level, str):
                                    # Extract first number from string
                                    import re
                                    numbers = re.findall(r'\d+\.?\d*', technology_readiness_level)
                                    if numbers:
                                        technology_readiness_level = float(numbers[0])
                                else:
                                    technology_readiness_level = float(technology_readiness_level)
                            except:
                                technology_readiness_level = None
                
                # Fallback: Check technical module scores
                if not technology_readiness_level and isinstance(technical, dict):
                    technology_readiness_level = technical.get("technology_readiness_level") or technical.get("trl")
                    if technology_readiness_level:
                        try:
                            if isinstance(technology_readiness_level, str):
                                import re
                                numbers = re.findall(r'\d+\.?\d*', technology_readiness_level)
                                if numbers:
                                    technology_readiness_level = float(numbers[0])
                            else:
                                technology_readiness_level = float(technology_readiness_level)
                        except:
                            technology_readiness_level = None
                
                # Debug TRL extraction
                if technology_readiness_level:
                    print(f"DEBUG dashboard: ✅ Found TRL {technology_readiness_level} for {doc_id}")
                else:
                    print(f"DEBUG dashboard: ⚠️ No TRL found for {doc_id}")
                    if isinstance(technical_result, dict):
                        print(f"  - technical_result keys: {list(technical_result.keys())[:15]}")
                        analysis = technical_result.get("analysis", {})
                        if isinstance(analysis, dict):
                            print(f"  - analysis.technology_readiness_level: {analysis.get('technology_readiness_level')}")
                
                # Get commercialization score for ROI/commercial potential - safely access
                commercialization = module_scores.get("commercialization", {}) if isinstance(module_scores, dict) else {}
                if isinstance(commercialization, list) and len(commercialization) > 0:
                    commercialization = commercialization[0] if isinstance(commercialization[0], dict) else {}
                elif not isinstance(commercialization, dict):
                    commercialization = {}
                commercialization_score = commercialization.get("score", 0) if isinstance(commercialization, dict) else 0
                
                # Get financial data - check multiple sources - safely access
                financial = module_scores.get("financial", {}) if isinstance(module_scores, dict) else {}
                if isinstance(financial, list) and len(financial) > 0:
                    financial = financial[0] if isinstance(financial[0], dict) else {}
                elif not isinstance(financial, dict):
                    financial = {}
                
                # Also check financial_result directly from reviewer_results (this is where financial_node stores budget_total)
                financial_result = reviewer_results.get("financial_result", {})
                if isinstance(financial_result, list) and len(financial_result) > 0:
                    financial_result = financial_result[0] if isinstance(financial_result[0], dict) else {}
                elif not isinstance(financial_result, dict):
                    financial_result = {}
                
                # Get metadata and parser output - handle cases where they might be lists
                metadata_raw = proposal_doc.get("metadata", {})
                if isinstance(metadata_raw, list) and len(metadata_raw) > 0:
                    metadata = metadata_raw[0] if isinstance(metadata_raw[0], dict) else {}
                elif isinstance(metadata_raw, dict):
                    metadata = metadata_raw
                else:
                    metadata = {}
                
                parser_output_raw = proposal_doc.get("parser_output", {})
                if isinstance(parser_output_raw, list) and len(parser_output_raw) > 0:
                    parser_output = parser_output_raw[0] if isinstance(parser_output_raw[0], dict) else {}
                elif isinstance(parser_output_raw, dict):
                    parser_output = parser_output_raw
                else:
                    parser_output = {}
                
                sections_raw = parser_output.get("sections", {}) if isinstance(parser_output, dict) and parser_output else {}
                
                # Handle sections - it might be a dict or a list
                sections = {}
                if isinstance(sections_raw, dict):
                    sections = sections_raw
                elif isinstance(sections_raw, list):
                    # Convert list to dict by section ID
                    for section in sections_raw:
                        if isinstance(section, dict):
                            section_id = section.get("section_id") or section.get("id") or section.get("title", "")
                            if section_id:
                                sections[section_id] = section
                
                # Helper function to safely get section data
                def get_section_data(section_key):
                    """Safely get section data, handling both dict keys and list items."""
                    if isinstance(sections, dict):
                        return sections.get(section_key, {})
                    return {}
                
                # Try to get budget from multiple sources
                budget_total = 0
                
                # 1. PRIMARY SOURCE: Check financial_result first (most reliable - from financial_node)
                # financial_result.budget_total is where the financial node stores the budget in lakhs
                if isinstance(financial_result, dict) and financial_result:
                    # Try multiple possible keys for budget
                    budget_total = (
                        financial_result.get("budget_total") or
                        financial_result.get("budget") or
                        financial_result.get("total_budget") or
                        financial_result.get("total") or
                        0
                    )
                    
                    # Handle None values
                    if budget_total is None:
                        budget_total = 0
                    
                    # Convert to float if it's a string
                    if isinstance(budget_total, str):
                        try:
                            budget_total = float(budget_total)
                        except:
                            budget_total = 0
                    
                    if budget_total and budget_total > 0:
                        print(f"DEBUG dashboard: ✅ Found budget_total {budget_total} lakhs in financial_result for {doc_id}")
                    else:
                        # Check if budget_total exists but is 0 or None
                        if "budget_total" in financial_result:
                            print(f"DEBUG dashboard: ⚠️ financial_result.budget_total exists but is {financial_result.get('budget_total')} (type: {type(financial_result.get('budget_total'))}) for {doc_id}")
                        else:
                            print(f"DEBUG dashboard: ⚠️ financial_result exists but no budget_total key for {doc_id}")
                            print(f"  - financial_result keys: {list(financial_result.keys())[:20]}")
                            # Print all numeric values that might be budget
                            for key, value in financial_result.items():
                                if isinstance(value, (int, float)) and value > 0:
                                    print(f"  - {key}: {value} (possible budget?)")
                
                # 2. FALLBACK: Check financial module scores
                if (not budget_total or budget_total == 0) and isinstance(financial, dict) and financial:
                    budget_total = (
                        financial.get("budget_total") or 
                        financial.get("total") or
                        0
                    )
                    if budget_total and budget_total > 0:
                        print(f"DEBUG dashboard: ✅ Found budget_total {budget_total} in financial module_scores for {doc_id}")
                
                # 3. FALLBACK: Check section_9 from parser output
                if not budget_total or budget_total == 0:
                    section_9 = get_section_data("section_9") or get_section_data("9") or get_section_data("9.0")
                    if isinstance(section_9, dict):
                        # Check for budget_total in section_9
                        budget_total = (
                            section_9.get("budget_total") or
                            section_9.get("total") or
                            section_9.get("grand_total") or
                            0
                        )
                        
                        # If still no budget, try to extract from tables
                        if not budget_total or budget_total == 0:
                            tables = section_9.get("tables", [])
                            if isinstance(tables, list) and len(tables) > 0:
                                # Look for total in table data
                                for table in tables:
                                    if isinstance(table, dict):
                                        table_data = table.get("data", [])
                                        if isinstance(table_data, list):
                                            # Look for "TOTAL" or "GRAND TOTAL" row
                                            for row in table_data:
                                                if isinstance(row, list):
                                                    row_text = " ".join(str(cell) for cell in row if cell).upper()
                                                    if "TOTAL" in row_text or "GRAND" in row_text:
                                                        # Extract number from row
                                                        for cell in reversed(row):
                                                            if cell:
                                                                try:
                                                                    # Try to extract number
                                                                    numbers = re.findall(r'\d+\.?\d*', str(cell))
                                                                    if numbers:
                                                                        value = float(numbers[-1])
                                                                        if value > budget_total:
                                                                            budget_total = value
                                                                        break
                                                                except:
                                                                    pass
                
                # 3. Check financial_data in evaluation results
                if not budget_total or budget_total == 0:
                    financial_data = reviewer_results.get("financial_data", {})
                    if isinstance(financial_data, dict):
                        grand_total = financial_data.get("grand_total", {})
                        if isinstance(grand_total, dict):
                            budget_total = grand_total.get("amount", 0) or grand_total.get("total", 0) or 0
                        
                        if not budget_total or budget_total == 0:
                            # Try capital + revenue totals
                            capital_exp = financial_data.get("capital_expenditure", {})
                            revenue_exp = financial_data.get("revenue_expenditure", {})
                            if isinstance(capital_exp, dict) and isinstance(revenue_exp, dict):
                                capital_total = capital_exp.get("capital_total", {}).get("amount", 0) if isinstance(capital_exp.get("capital_total"), dict) else 0
                                revenue_total = revenue_exp.get("revenue_total", {}).get("amount", 0) if isinstance(revenue_exp.get("revenue_total"), dict) else 0
                                if capital_total or revenue_total:
                                    budget_total = (capital_total or 0) + (revenue_total or 0)
                
                # Budget is typically stored in lakhs (1 lakh = 100,000)
                # Convert to base currency if needed, but for display we'll keep it in lakhs
                # The formatCurrency function will handle the display
                
                # Debug logging
                if budget_total == 0:
                    print(f"DEBUG dashboard: Budget is 0 for {doc_id}, checking all sources...")
                    print(f"  - financial_result keys: {list(financial_result.keys()) if isinstance(financial_result, dict) else 'N/A'}")
                    print(f"  - financial keys: {list(financial.keys()) if isinstance(financial, dict) else 'N/A'}")
                    print(f"  - section_9 available: {bool(section_9)}")
                    if isinstance(section_9, dict):
                        print(f"  - section_9 keys: {list(section_9.keys())[:10]}")
                else:
                    print(f"DEBUG dashboard: Found budget_total {budget_total} for {doc_id}")
                
                # Get impact score - safely access
                impact = module_scores.get("potential_impact", {}) if isinstance(module_scores, dict) else {}
                if isinstance(impact, list) and len(impact) > 0:
                    impact = impact[0] if isinstance(impact[0], dict) else {}
                elif not isinstance(impact, dict):
                    impact = {}
                impact_score = impact.get("score", 0) if isinstance(impact, dict) else 0
                
                # Get novelty score - safely access (needed for risk_reward_data)
                novelty = module_scores.get("novelty", {}) if isinstance(module_scores, dict) else {}
                if isinstance(novelty, list) and len(novelty) > 0:
                    novelty = novelty[0] if isinstance(novelty[0], dict) else {}
                elif not isinstance(novelty, dict):
                    novelty = {}
                novelty_score = novelty.get("score") or novelty.get("novelty_score") if isinstance(novelty, dict) else None
                
                # Get team score - safely access (needed for risk_reward_data)
                team = module_scores.get("team", {}) if isinstance(module_scores, dict) else {}
                if isinstance(team, list) and len(team) > 0:
                    team = team[0] if isinstance(team[0], dict) else {}
                elif not isinstance(team, dict):
                    team = {}
                team_score = team.get("score") if isinstance(team, dict) else None
                
                # Extract project title
                section_1 = get_section_data("section_1") or get_section_data("1") or get_section_data("1.0")
                section_1_content = ""
                if isinstance(section_1, dict):
                    section_1_content = section_1.get("content", "")[:100] if section_1.get("content") else ""
                
                # Extract project title - safely access metadata
                metadata_title = metadata.get("title") if isinstance(metadata, dict) else None
                project_title = (
                    metadata_title or 
                    section_1_content or 
                    proposal_doc.get("file_name", "Unknown Project")
                )
                
                # Extract domain/department - safely access metadata
                domain = "General"
                if isinstance(metadata, dict):
                    domain = metadata.get("domain") or metadata.get("category") or "General"
                
                # Extract PI name from multiple sources
                pi_name = "Unknown"
                
                # 1. Check team_result first (most reliable - from team_node)
                team_result = reviewer_results.get("team_result", {})
                if isinstance(team_result, list) and len(team_result) > 0:
                    team_result = team_result[0] if isinstance(team_result[0], dict) else {}
                elif not isinstance(team_result, dict):
                    team_result = {}
                
                if isinstance(team_result, dict) and team_result:
                    # Check mentors_advisors for PI
                    mentors = team_result.get("mentors_advisors", {})
                    if isinstance(mentors, dict):
                        mentors_list = mentors.get("mentors_list", [])
                        if isinstance(mentors_list, list) and len(mentors_list) > 0:
                            # Get first mentor who is Principal Investigator
                            for mentor in mentors_list:
                                if isinstance(mentor, dict):
                                    role = mentor.get("role", "").lower()
                                    if "principal" in role or "pi" in role:
                                        pi_name = mentor.get("name", "")
                                        if pi_name:
                                            print(f"DEBUG dashboard: ✅ Found PI name '{pi_name}' in team_result.mentors_advisors for {doc_id}")
                                            break
                    
                    # If not found, check technical_expertise
                    if not pi_name or pi_name == "Unknown":
                        tech_exp = team_result.get("technical_expertise", {})
                        if isinstance(tech_exp, dict):
                            # Sometimes PI name might be in assessment or other fields
                            assessment = tech_exp.get("assessment", "")
                            if assessment and len(assessment) > 10:
                                # Try to extract name from assessment text
                                import re
                                # Look for patterns like "Dr. Name" or "Name, Ph.D"
                                name_patterns = [
                                    r'Dr\.\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
                                    r'([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\s*,\s*Ph\.?D\.?)',
                                    r'Principal Investigator[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
                                ]
                                for pattern in name_patterns:
                                    match = re.search(pattern, assessment)
                                    if match:
                                        pi_name = match.group(1).strip()
                                        if len(pi_name) > 3:  # Valid name
                                            print(f"DEBUG dashboard: ✅ Extracted PI name '{pi_name}' from team_result.technical_expertise for {doc_id}")
                                            break
                
                # 2. Check section_2 (Principal Implementing Agency)
                if not pi_name or pi_name == "Unknown":
                    section_2 = get_section_data("section_2") or get_section_data("2") or get_section_data("2.0")
                    if isinstance(section_2, dict):
                        # Check for principal_investigator dict
                        pi_dict = section_2.get("principal_investigator", {})
                        if isinstance(pi_dict, dict):
                            pi_name = pi_dict.get("name", "")
                            if pi_name:
                                print(f"DEBUG dashboard: ✅ Found PI name '{pi_name}' in section_2.principal_investigator for {doc_id}")
                        
                        # If not found, try to extract from content/text
                        if not pi_name or pi_name == "Unknown":
                            content = section_2.get("content", "") or section_2.get("text", "")
                            if content:
                                # Extract first line or look for name patterns
                                lines = content.split("\n")
                                for line in lines[:5]:  # Check first 5 lines
                                    line = line.strip()
                                    if line and len(line) > 5 and len(line) < 100:
                                        # Check if it looks like a name (has capital letters, not all caps)
                                        if line[0].isupper() and not line.isupper():
                                            pi_name = line
                                            print(f"DEBUG dashboard: ✅ Extracted PI name '{pi_name}' from section_2 content for {doc_id}")
                                            break
                
                # 3. Check section_16 (CV of Project Proponents)
                if not pi_name or pi_name == "Unknown":
                    section_16 = get_section_data("section_16") or get_section_data("16") or get_section_data("16.0")
                    if isinstance(section_16, dict):
                        content = section_16.get("content", "") or section_16.get("text", "")
                        if content:
                            # Look for "Principal Investigator" followed by name
                            import re
                            pi_patterns = [
                                r'Principal Investigator[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
                                r'Name[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
                            ]
                            for pattern in pi_patterns:
                                match = re.search(pattern, content, re.IGNORECASE)
                                if match:
                                    pi_name = match.group(1).strip()
                                    if len(pi_name) > 3:  # Valid name
                                        print(f"DEBUG dashboard: ✅ Extracted PI name '{pi_name}' from section_16 for {doc_id}")
                                        break
                            
                            # Fallback: get first line that looks like a name
                            if not pi_name or pi_name == "Unknown":
                                lines = content.split("\n")
                                for line in lines[:10]:  # Check first 10 lines
                                    line = line.strip()
                                    if line and len(line) > 5 and len(line) < 100:
                                        if line[0].isupper() and not line.isupper() and not line.startswith("Section"):
                                            pi_name = line
                                            print(f"DEBUG dashboard: ✅ Extracted PI name '{pi_name}' from section_16 content (fallback) for {doc_id}")
                                            break
                
                # 4. Check metadata
                if (not pi_name or pi_name == "Unknown") and isinstance(metadata, dict):
                    pi_name = metadata.get("principal_investigator", {}).get("name", "") if isinstance(metadata.get("principal_investigator"), dict) else ""
                    if pi_name:
                        print(f"DEBUG dashboard: ✅ Found PI name '{pi_name}' in metadata for {doc_id}")
                
                # Final fallback
                if not pi_name or pi_name == "" or pi_name == "Unknown":
                    pi_name = "Unknown"
                    print(f"DEBUG dashboard: ⚠️ Could not find PI name for {doc_id}")
                
                # Get submission_id safely (needed for risk_reward_data)
                submission_id_value = proposal_doc.get("submission_id")
                if not submission_id_value and isinstance(metadata, dict):
                    submission_id_value = metadata.get("submission_id")
                
                # Calculate time to decision - safely access metadata
                created_at = proposal_doc.get("created_at")
                if not created_at and isinstance(metadata, dict):
                    created_at = metadata.get("created_at")
                approved_at = proposal_doc.get("approved_at")
                rejected_at = proposal_doc.get("rejected_at")
                
                decision_date = approved_at or rejected_at
                if created_at and decision_date:
                    try:
                        from datetime import datetime
                        created = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                        decision = datetime.fromisoformat(decision_date.replace('Z', '+00:00'))
                        days_diff = (decision - created).days
                        if days_diff > 0:
                            time_to_decision_values.append(days_diff)
                    except:
                        pass
                
                # Collect TRL
                if technology_readiness_level:
                    try:
                        trl_values.append(float(technology_readiness_level))
                    except:
                        pass
                
                # Get status and approval status (needed for filtering)
                status = proposal_doc.get("status", "pending_submission")
                is_approved = proposal_doc.get("approved", False)
                
                # Collect budget - ONLY from approved proposals
                if is_approved and budget_total and budget_total > 0:
                    total_budget_utilized += budget_total
                    proposals_with_budget.append(budget_total)
                
                # Update funnel counts
                if status == "pending_submission":
                    funnel_counts["submitted"] += 1
                elif status == "pending_approval":
                    funnel_counts["initial_screening"] += 1
                    funnel_counts["technical_review"] += 1
                elif status == "approved":
                    funnel_counts["committee_vote"] += 1
                    funnel_counts["approved"] += 1
                
                # Strategic Portfolio data - Multi-dimensional visualization
                # Only include APPROVED proposals in the portfolio matrix
                # X-axis: Commercial Potential / ROI (commercialization_score)
                # Y-axis: Technical Feasibility / Business Probability (technical_score)
                # Size: Budget (budget_total in lakhs)
                # Color: Final Score
                # Additional: Status, TRL, Risk, Impact, etc.
                if is_approved:
                    risk_reward_data.append({
                    "x": commercialization_score,
                    "y": technical_score,
                    "doc_id": doc_id,
                    "title": project_title,
                    "final_score": final_score,
                    "budget": budget_total,  # In lakhs
                    "status": status,
                    "approved": proposal_doc.get("approved", False),
                    "trl": technology_readiness_level,
                    "novelty_score": novelty_score,
                    "impact_score": impact_score,
                    "team_score": team_score,
                    "financial_score": financial.get("score") or financial.get("financial_score") if isinstance(financial, dict) else None,
                    "pi_name": pi_name,
                    "submission_id": submission_id_value
                    })
                
                # Collect proposal for top 11 - safely access all nested structures
                # Note: novelty_score, team_score, submission_id_value already extracted above for risk_reward_data
                
                proposals_with_scores.append({
                    "doc_id": doc_id,
                    "submission_id": submission_id_value,
                    "project_title": project_title,
                    "domain": domain,
                    "pi_name": pi_name,
                    "final_score": final_score,
                    "novelty_score": novelty_score,
                    "commercialization_score": commercialization_score,
                    "financial_score": financial.get("score") or financial.get("financial_score") if isinstance(financial, dict) else None,
                    "technical_score": technical_score,
                    "impact_score": impact_score,
                    "team_score": team_score,
                    "trl": technology_readiness_level,
                    "budget_ask": budget_total,
                    "status": status,
                    "approved": proposal_doc.get("approved", False),
                    "rejected": proposal_doc.get("rejected", False),
                    "reviewer_consensus": "approved" if proposal_doc.get("approved") else ("needs_revision" if status == "pending_approval" else "pending"),
                    "created_at": created_at
                })
                
            except Exception as e:
                print(f"ERROR processing proposal for dashboard: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        # Sort by final score (rank) first, then by status (approved on top)
        # Sort key: (final_score descending, approved status, rejected status)
        # This ensures: 1) Higher scores first, 2) Approved proposals before others at same score, 3) Rejected last
        proposals_with_scores.sort(
            key=lambda x: (
                -(x.get("final_score", 0) or 0),  # Negative for descending (higher scores first)
                0 if x.get("approved", False) else 1,  # Approved first (0 < 1, so approved comes before non-approved)
                1 if x.get("rejected", False) else 0,  # Rejected last (1 > 0, so rejected comes after non-rejected)
            ),
            reverse=False  # Using negative for score, so reverse=False
        )
        top_11_proposals = proposals_with_scores[:11]
        
        # Calculate averages
        avg_trl = sum(trl_values) / len(trl_values) if trl_values else 0
        avg_time_to_decision = sum(time_to_decision_values) / len(time_to_decision_values) if time_to_decision_values else 0
        
        # Calculate budget utilization percentage
        budget_utilization_percent = (total_budget_utilized / total_budget_available * 100) if total_budget_available > 0 else 0
        
        # Strategic alignment data (mock data based on scores)
        # In a real system, this would come from strategic pillar assessments
        strategic_alignment = {
            "innovation": sum(p.get("novelty_score", 0) or 0 for p in proposals_with_scores) / len(proposals_with_scores) if proposals_with_scores else 0,
            "sustainability": sum(p.get("impact_score", 0) or 0 for p in proposals_with_scores) / len(proposals_with_scores) if proposals_with_scores else 0,
            "cost_efficiency": 1 - (sum(p.get("financial_score", 0) or 0 for p in proposals_with_scores) / len(proposals_with_scores) if proposals_with_scores else 0),  # Inverted for cost efficiency
            "speed_to_market": sum(p.get("commercialization_score", 0) or 0 for p in proposals_with_scores) / len(proposals_with_scores) if proposals_with_scores else 0,
            "scalability": sum(p.get("technical_score", 0) or 0 for p in proposals_with_scores) / len(proposals_with_scores) if proposals_with_scores else 0
        }
        
        return {
            "metrics": {
                "total_proposals": total_proposals,
                "approval_rate": round(approval_rate, 1),
                "budget_utilized": total_budget_utilized,
                "budget_available": total_budget_available,
                "budget_utilization_percent": round(budget_utilization_percent, 1),
                "avg_trl": round(avg_trl, 1),
                "avg_time_to_decision": round(avg_time_to_decision, 1)
            },
            "funnel": funnel_counts,
            "risk_reward_data": risk_reward_data,
            "strategic_alignment": strategic_alignment,
            "top_proposals": top_11_proposals
        }
        
    except Exception as e:
        print(f"ERROR in get_dashboard_overview: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get dashboard overview: {str(e)}")
