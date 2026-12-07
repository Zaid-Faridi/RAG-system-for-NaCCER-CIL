"""Approval routes for document parser outputs."""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, Dict, Any

from api.middleware.auth import verify_firebase_token
from services.vectorstore import QdrantManager
from services.document_processor import DocumentProcessor

router = APIRouter()


class ApprovalRequest(BaseModel):
    """Approval request."""
    approved: bool
    reason: Optional[str] = None


class ParserOutputResponse(BaseModel):
    """Parser output response."""
    doc_id: str
    status: str
    parser_output: Dict[str, Any]
    approved: bool
    approved_at: Optional[str] = None
    approved_by: Optional[str] = None
    rejection_reason: Optional[str] = None


class ApprovalResponse(BaseModel):
    """Approval response."""
    doc_id: str
    status: str
    message: str
    processing_started: bool = False


@router.get("/parser-output/{doc_id}", response_model=ParserOutputResponse)
async def get_parser_output(
    doc_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Get parser output for a document."""
    qdrant_manager = QdrantManager(collection_name="proposals")
    parser_data = qdrant_manager.get_document_metadata(doc_id)
    
    if not parser_data:
        raise HTTPException(status_code=404, detail="Parser output not found")
    
    return ParserOutputResponse(
        doc_id=doc_id,
        status=parser_data.get("status", "unknown"),
        parser_output=parser_data.get("parser_output", {}),
        approved=parser_data.get("approved", False),
        approved_at=parser_data.get("approved_at"),
        approved_by=parser_data.get("approved_by"),
        rejection_reason=parser_data.get("rejection_reason"),
    )


async def process_approved_document(doc_id: str):
    """Background task to process an approved document."""
    try:
        qdrant_manager = QdrantManager(collection_name="proposals")
        parser_data = qdrant_manager.get_document_metadata(doc_id)
        
        if not parser_data:
            print(f"Error: Parser data not found for doc_id: {doc_id}")
            return
        
        # Get stored metadata
        file_path = parser_data.get("file_path")
        file_name = parser_data.get("file_name", "")
        user_id = parser_data.get("user_id", "")
        file_hash = parser_data.get("file_hash", "")
        file_size = parser_data.get("file_size", 0)
        project_id = parser_data.get("project_id")
        collection_id = parser_data.get("collection_id")
        tags = parser_data.get("tags", [])
        
        if not file_path:
            print(f"Error: File path not found in parser data for doc_id: {doc_id}")
            return
        
        # Process the document
        processor = DocumentProcessor()
        result = processor.process_approved_document(
            doc_id=doc_id,
            file_path=file_path,
            file_name=file_name,
            user_id=user_id,
            file_hash=file_hash,
            file_size=file_size,
            project_id=project_id,
            collection_id=collection_id,
            tags=tags,
        )
        
        if result.get("success"):
            print(f"Successfully processed approved document: {doc_id}")
        else:
            print(f"Failed to process approved document {doc_id}: {result.get('error')}")
            
    except Exception as e:
        print(f"Error processing approved document {doc_id}: {str(e)}")


@router.post("/approve/{doc_id}", response_model=ApprovalResponse)
async def approve_parser_output(
    doc_id: str,
    request: ApprovalRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(verify_firebase_token),
):
    """Approve or reject parser output."""
    qdrant_manager = QdrantManager(collection_name="proposals")
    parser_data = qdrant_manager.get_document_metadata(doc_id)
    
    if not parser_data:
        raise HTTPException(status_code=404, detail="Parser output not found")
    
    user_id = user.get("user_id", "unknown")
    processing_started = False
    
    if request.approved:
        # Approve the parser output
        success = qdrant_manager.update_approval_status(
            doc_id,
            status="approved",
            approved=True,
            approved_by=user_id
        )
        if not success:
            raise HTTPException(status_code=500, detail="Failed to approve parser output")
        
        # Start background processing
        background_tasks.add_task(process_approved_document, doc_id)
        processing_started = True
        
        return ApprovalResponse(
            doc_id=doc_id,
            status="approved",
            message="Parser output approved. Document processing has started.",
            processing_started=True,
        )
    else:
        # Reject the parser output
        success = qdrant_manager.update_approval_status(
            doc_id,
            status="rejected",
            approved=False,
            rejection_reason=request.reason,
        )
        if not success:
            raise HTTPException(status_code=500, detail="Failed to reject parser output")
        
        return ApprovalResponse(
            doc_id=doc_id,
            status="rejected",
            message="Parser output rejected.",
            processing_started=False,
        )


@router.get("/status/{doc_id}")
async def get_approval_status(
    doc_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Get approval status for a document."""
    qdrant_manager = QdrantManager(collection_name="proposals")
    parser_data = qdrant_manager.get_document_metadata(doc_id)
    
    if not parser_data:
        raise HTTPException(status_code=404, detail="Parser output not found")
    
    return {
        "doc_id": doc_id,
        "status": parser_data.get("status", "unknown"),
        "approved": parser_data.get("approved", False),
        "created_at": parser_data.get("created_at"),
        "approved_at": parser_data.get("approved_at"),
        "approved_by": parser_data.get("approved_by"),
        "rejected_at": parser_data.get("rejected_at"),
        "rejected_by": parser_data.get("rejected_by"),
        "rejection_reason": parser_data.get("rejection_reason"),
        "processed_at": parser_data.get("processed_at"),
    }

