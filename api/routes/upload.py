"""Upload routes."""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List
from pathlib import Path
import uuid
import hashlib
from datetime import datetime
import tempfile
import os
import json
import base64
import io

from api.middleware.auth import verify_firebase_token
from services.ingestion import load_pdf, clean_documents, split_documents, extract_metadata, extract_sections
from services.vectorstore import QdrantManager
from services.document_parser import DocumentParserService
from services.document_processor import DocumentProcessor
from models.metadata import DocumentMetadata
from datetime import datetime
from fastapi import BackgroundTasks

router = APIRouter()


class UploadRequest(BaseModel):
    """PDF upload request."""
    file_path: str
    file_name: str
    issuing_authority_name: Optional[str] = None
    project_id: Optional[str] = None
    collection_id: Optional[str] = None
    tags: Optional[List[str]] = None


class UploadResponse(BaseModel):
    """Upload response."""
    doc_id: str
    status: str
    message: str
    submission_id: Optional[str] = None  # Random submission ID
    file_hash: Optional[str] = None  # File hash for duplicate detection
    parser_output_id: Optional[str] = None  # ID to fetch parser output
    auto_approved: bool = False  # Whether document was auto-approved
    all_sections_present: bool = False  # Whether all 21 sections are present
    sections_found: Optional[int] = None  # Number of sections found


def compute_file_hash(file_path: str) -> str:
    """Compute SHA256 hash of file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


@router.post("/upload")
async def upload_proposal(
    file: UploadFile = File(...),
    file_name: str = Form(""),
    issuing_authority_name: str = Form(""),
    project_id: str = Form(""),
    collection_id: str = Form(""),
    tags: str = Form(""),
    pdf_type: str = Form("regular"),  # "regular" or "scanned"
    background_tasks: BackgroundTasks = BackgroundTasks(),
    user: dict = Depends(verify_firebase_token),
):
    """Upload a PDF proposal - accepts file upload, runs document parser first, requires approval for full processing."""
    try:
        # Debug logging
        print(f"\n{'='*60}")
        print(f"DEBUG: Upload endpoint called")
        print(f"File: {file.filename if file else 'None'}")
        print(f"file_name: {file_name}")
        print(f"issuing_authority_name: {issuing_authority_name}")
        print(f"{'='*60}\n")
        
        # Validate file exists
        if not file:
            print("ERROR: No file object provided")
            raise HTTPException(status_code=400, detail="No file provided")
        
        if not hasattr(file, 'filename') or not file.filename:
            print("ERROR: File has no filename")
            raise HTTPException(status_code=400, detail="File has no filename")
        
        # Validate file type
        if not file.filename.lower().endswith('.pdf'):
            print(f"ERROR: Invalid file type: {file.filename}")
            raise HTTPException(status_code=400, detail="Only PDF files are allowed")
        
        # Use provided file_name or extract from uploaded file
        actual_file_name = (file_name.strip() if file_name else None) or file.filename or "proposal.pdf"
        
        # Save uploaded file to temporary location
        temp_dir = Path(tempfile.gettempdir())
        temp_file_path = temp_dir / f"{uuid.uuid4()}.pdf"
        
        try:
            # Write uploaded file to temp location
            with open(temp_file_path, "wb") as f:
                content = await file.read()
                f.write(content)
            
            file_path = temp_file_path
            file_size = len(content)
            file_hash = compute_file_hash(str(file_path))
            
            # Generate doc_id
            doc_id = str(uuid.uuid4())
            
            # Generate random submission ID (format: SUB-XXXXXX where X is alphanumeric)
            import random
            import string
            submission_id = "SUB-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            
            # Get user ID
            user_id_value = user.get("user_id", "user_123")  # Fallback for testing
            
            # Get issuing authority name (handle empty strings)
            issuing_authority_name_value = issuing_authority_name.strip() if issuing_authority_name else ""
            
            # Parse tags if provided (handle empty strings)
            tags_list = []
            if tags and tags.strip():
                try:
                    tags_list = json.loads(tags) if isinstance(tags, str) else tags
                except:
                    pass
            
            # Handle optional fields (convert empty strings to None)
            project_id_value = project_id.strip() if project_id else None
            collection_id_value = collection_id.strip() if collection_id else None
            
            # STEP 1: Run document parser (regular or scanned PDF)
            parser_output = None
            
            if pdf_type == "scanned":
                # Use LlamaParse for scanned PDFs
                print(f"DEBUG: Using LlamaParse for scanned PDF: {actual_file_name}")
                try:
                    # Import LlamaParse converter (from root directory)
                    import sys
                    root_dir = Path(__file__).parent.parent.parent
                    if str(root_dir) not in sys.path:
                        sys.path.insert(0, str(root_dir))
                    
                    from pdf_to_json_llamaparse import PDFToJSONConverter
                    from services.document_parser.llamaparse_converter import convert_llamaparse_to_parser_format
                    
                    # Initialize LlamaParse converter
                    converter = PDFToJSONConverter()
                    
                    # Parse PDF using LlamaParse
                    llamaparse_result = converter.convert_pdf_to_json(
                        pdf_path=str(file_path),
                        output_path=None,  # Don't save intermediate file
                        hierarchical=True
                    )
                    
                    # Convert LlamaParse output to normal parser format
                    parser_output = convert_llamaparse_to_parser_format(
                        llamaparse_result,
                        str(file_path)
                    )
                    
                    print(f"DEBUG: ✅ LlamaParse conversion completed. Found {len(parser_output.get('sections', []))} sections")
                    
                except ImportError as e:
                    raise HTTPException(
                        status_code=500,
                        detail=f"LlamaParse is not available. Please ensure llama-parse is installed: {str(e)}"
                    )
                except Exception as e:
                    print(f"ERROR: LlamaParse parsing failed: {e}")
                    import traceback
                    traceback.print_exc()
                    raise HTTPException(
                        status_code=500,
                        detail=f"Scanned PDF parsing failed: {str(e)}"
                    )
            else:
                # Use regular parser for normal PDFs
                print(f"DEBUG: Using regular parser for PDF: {actual_file_name}")
                parser_service = DocumentParserService()
                if not parser_service.is_available():
                    raise HTTPException(status_code=500, detail="Document parser is not available")
                
                try:
                    parser_output = parser_service.parse_document(str(file_path))
                except Exception as e:
                    raise HTTPException(status_code=500, detail=f"Document parsing failed: {str(e)}")
            
            # STEP 2: Check sections count (for info only, no auto-approval)
            sections_count = 0
            all_sections_present = False
            
            if parser_output and isinstance(parser_output, dict):
                # Check metadata for total_sections
                metadata = parser_output.get("metadata", {})
                sections = parser_output.get("sections", [])
                
                total_sections = metadata.get("total_sections", 0)
                sections_count = len(sections)
                
                # Check if we have all 21 sections (for info only)
                if total_sections == 21 and sections_count == 21:
                    all_sections_present = True
                    print(f"✅ All 21 sections found in document {doc_id} (ready for manual submission)")
            
            # STEP 3: Store parser output and metadata in Qdrant with pending_submission status
            # NO AUTO-APPROVAL - applicant must manually submit
            qdrant_manager = QdrantManager(collection_name="proposals")
            initial_status = "pending_submission"  # Always pending submission
            
            qdrant_manager.store_document_metadata(
                doc_id,
                parser_output,
                status=initial_status,
                created_at=datetime.utcnow().isoformat(),
                approved=False,  # Not approved until manually submitted
                file_path=str(file_path),
                file_name=actual_file_name,
                user_id=user_id_value,
                applicant_id=user_id_value,  # Store applicant_id for filtering in reviewer dashboard
                file_hash=file_hash,
                file_size=file_size,
                project_id=project_id_value,
                collection_id=collection_id_value,
                tags=tags_list,
                submission_id=submission_id,
                issuing_authority_name=issuing_authority_name_value,
            )
        
            # STEP 3.6: Store sections immediately for section-by-section comparison
            # This ensures sections are available before evaluation runs
            if parser_output and "sections" in parser_output:
                try:
                    from langchain_core.documents import Document
                    section_documents = []
                    
                    for section in parser_output["sections"]:
                        section_id = section.get("section_id", "")
                        section_title = section.get("title", "")
                        section_text = section.get("text", "")
                        
                        if not section_text or not section_id:
                            continue
                        
                        # Create a Document for each section
                        section_doc = Document(
                            page_content=section_text,
                            metadata={
                                "doc_id": doc_id,
                                "section_id": section_id,
                                "section_name": section_title,
                                "section_text": section_text,
                                "is_section": True,  # Flag to identify section documents
                                "file_name": actual_file_name,
                                "file_hash": file_hash,
                                "user_id": user_id_value,
                                "start_page": section.get("start_page"),
                                "end_page": section.get("end_page"),
                                "has_tables": len(section.get("tables", [])) > 0,
                                "has_images": len(section.get("images", [])) > 0,
                            }
                        )
                        section_documents.append(section_doc)
                    
                    if section_documents:
                        print(f"DEBUG: Storing {len(section_documents)} sections immediately for doc_id: {doc_id}")
                        qdrant_manager.create_vectorstore(section_documents)
                        print(f"DEBUG: ✅ Stored {len(section_documents)} sections in Qdrant (available for evaluation)")
                except Exception as e:
                    print(f"⚠️ Warning: Could not store sections immediately: {e}")
                    import traceback
                    traceback.print_exc()
            
            # STEP 3.7: Save complete proposal to MongoDB (PDF + parser_output + metadata with applicant_id)
            try:
                from services.database.mongodb_client import MongoDBClient
                db_client = MongoDBClient()
                
                db_client.save_proposal_complete(
                    doc_id=doc_id,
                    file_path=str(file_path),
                    parser_output=parser_output,
                    applicant_id=user_id_value,  # Store applicant_id for filtering proposals by applicant
                    file_name=actual_file_name,
                    file_hash=file_hash,
                    file_size=file_size,
                    status=initial_status,
                    project_id=project_id_value,
                    collection_id=collection_id_value,
                    tags=tags_list,
                    submission_id=submission_id,
                    issuing_authority_name=issuing_authority_name_value,
                )
                print(f"DEBUG: ✅ Saved complete proposal to MongoDB: {doc_id} (applicant_id: {user_id_value}, submission_id: {submission_id})")
            except Exception as e:
                print(f"⚠️ Warning: Could not save complete proposal to MongoDB: {e}")
                import traceback
                traceback.print_exc()
            
            # STEP 4: Prepare response (NO auto-approval or auto-processing)
            status_msg = "pending_submission"
            if all_sections_present:
                message = f"PDF uploaded and parsed successfully! Found all {sections_count} sections. You can review the parsed document and submit manually when ready."
            else:
                message = f"PDF uploaded and parsed successfully. Found {sections_count} sections (21 expected). You can review the parsed document and submit manually when ready."
            
            return UploadResponse(
                doc_id=doc_id,
                status=status_msg,
                message=message,
                submission_id=submission_id,
                file_hash=file_hash,
                parser_output_id=doc_id,
                auto_approved=False,  # Never auto-approved in manual submission flow
                all_sections_present=all_sections_present,
                sections_found=sections_count,
            )
        
        finally:
            # Clean up temporary file
            try:
                if temp_file_path.exists():
                    temp_file_path.unlink()
            except Exception as e:
                print(f"Warning: Could not delete temporary file {temp_file_path}: {e}")
        
    except HTTPException:
        raise
    except ValueError as e:
        # Handle validation errors
        print(f"Validation error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=422, detail=f"Validation error: {str(e)}")
    except Exception as e:
        print(f"Upload error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


class SubmitRequest(BaseModel):
    """Manual submission request."""
    doc_id: str


class SubmitResponse(BaseModel):
    """Submission response."""
    doc_id: str
    status: str
    message: str
    auto_approved: bool = False
    processing_started: bool = False


@router.get("/parsed-document/{doc_id}")
async def get_parsed_document(
    doc_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Get parsed document (parser output) for a proposal."""
    try:
        qdrant_manager = QdrantManager(collection_name="proposals")
        
        # Get document metadata
        metadata = qdrant_manager.get_document_metadata(doc_id)
        if not metadata:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Get parser output
        parser_output = qdrant_manager.get_parser_output(doc_id)
        if not parser_output:
            raise HTTPException(status_code=404, detail="Parser output not found for this document")
        
        return {
            "doc_id": doc_id,
            "file_name": metadata.get("file_name", "unknown.pdf"),
            "status": metadata.get("status", "unknown"),
            "sections_found": len(parser_output.get("sections", [])) if parser_output else 0,
            "parser_output": parser_output,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve parsed document: {str(e)}")


@router.get("/pdf/{doc_id}")
async def get_pdf(
    doc_id: str,
    user: dict = Depends(verify_firebase_token),
):
    """Get PDF file for a proposal."""
    try:
        from services.database.mongodb_client import MongoDBClient
        
        db_client = MongoDBClient()
        proposal = db_client.get_proposal_complete(doc_id)
        
        # If not in MongoDB, check in-memory storage
        if not proposal:
            if hasattr(db_client.__class__, "_proposals_complete") and doc_id in db_client.__class__._proposals_complete:
                proposal = db_client.__class__._proposals_complete[doc_id]
        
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
        
        # Return PDF file
        return StreamingResponse(
            io.BytesIO(pdf_data),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{file_name}"',
                "Content-Length": str(len(pdf_data)),
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve PDF: {str(e)}")


@router.post("/submit", response_model=SubmitResponse)
async def submit_proposal(
    request: SubmitRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(verify_firebase_token),
):
    """Manually submit a proposal - triggers approval and processing if all sections present."""
    try:
        doc_id = request.doc_id
        qdrant_manager = QdrantManager(collection_name="proposals")
        
        # Get document metadata
        metadata = qdrant_manager.get_document_metadata(doc_id)
        if not metadata:
            raise HTTPException(status_code=404, detail="Document not found")
        
        current_status = metadata.get("status", "unknown")
        
        # Reject submission if proposal is already rejected
        if current_status == "rejected":
            raise HTTPException(
                status_code=400,
                detail="Cannot submit proposal with status 'rejected'. The proposal has been rejected and cannot be resubmitted."
            )
        
        if current_status not in ["pending_submission", "pending_approval"]:
            raise HTTPException(
                status_code=400, 
                detail=f"Cannot submit document with status: {current_status}"
            )
        
        # Get parser output
        parser_output = qdrant_manager.get_parser_output(doc_id)
        if not parser_output:
            raise HTTPException(status_code=404, detail="Parser output not found")
        
        # Check if all 21 sections are present
        sections = parser_output.get("sections", [])
        sections_count = len(sections)
        all_sections_present = sections_count == 21
        
        user_id_value = user.get("user_id", "user_123")
        file_path = metadata.get("file_path", "")
        file_name = metadata.get("file_name", "")
        file_hash = metadata.get("file_hash", "")
        file_size = metadata.get("file_size", 0)
        project_id = metadata.get("project_id")
        collection_id = metadata.get("collection_id")
        tags = metadata.get("tags", [])
        
        processing_started = False
        
        # Always set status to pending_approval after submission - evaluation will run and then reviewer can approve
        if all_sections_present:
            try:
                # Update status to pending_approval (will go to review after evaluation)
                qdrant_manager.update_approval_status(
                    doc_id,
                    status="pending_approval",
                    approved=False,
                )
                
                # Queue background processing (non-blocking) - this will run evaluation
                def process_document():
                    try:
                        processor = DocumentProcessor()
                        result = processor.process_approved_document(
                            doc_id=doc_id,
                            file_path=file_path,
                            file_name=file_name,
                            user_id=user_id_value,
                            file_hash=file_hash,
                            file_size=file_size,
                            project_id=project_id,
                            collection_id=collection_id,
                            tags=tags,
                        )
                        
                        if result.get("success"):
                            print(f"✅ Processed document {doc_id} successfully after manual submission")
                        else:
                            print(f"⚠️ Processing failed for {doc_id}: {result.get('error')}")
                    except Exception as e:
                        print(f"⚠️ Error during background processing: {e}")
                
                background_tasks.add_task(process_document)
                processing_started = True
                print(f"✅ Document {doc_id} submitted with all {sections_count} sections. Status set to pending_approval. Processing started for evaluation.")
            except Exception as e:
                print(f"⚠️ Error during submission: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")
        else:
            # Not all sections present - move to pending_approval for reviewer
            qdrant_manager.update_approval_status(
                doc_id,
                status="pending_approval",
                approved=False,
            )
            print(f"⚠️ Document {doc_id} submitted but only {sections_count} sections found. Requires manual approval.")
        
        # Prepare response - always return pending_approval status
        if all_sections_present:
            status_msg = "pending_approval"
            message = f"Proposal submitted successfully! All {sections_count} sections found. Evaluation is running. Status set to pending approval - reviewer will review and approve manually."
            processing_started = True
        else:
            status_msg = "pending_approval"
            message = f"Proposal submitted successfully! Found {sections_count} sections (21 required). Document is pending manual approval by reviewer."
        
        return SubmitResponse(
            doc_id=doc_id,
            status=status_msg,
            message=message,
            auto_approved=False,  # No longer auto-approving - reviewer must approve manually
            processing_started=processing_started,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Submission failed: {str(e)}")

