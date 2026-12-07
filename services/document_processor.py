"""Document processing service - handles approved documents through the full pipeline."""

from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime

from services.ingestion import load_pdf, clean_documents, split_documents, extract_metadata, extract_sections
from services.vectorstore import QdrantManager
from models.metadata import DocumentMetadata


class DocumentProcessor:
    """Process approved documents through the full ingestion pipeline."""
    
    def __init__(self):
        self.qdrant_manager = QdrantManager(collection_name="proposals")
    
    def process_approved_document(
        self,
        doc_id: str,
        file_path: str,
        file_name: str,
        user_id: str,
        file_hash: str,
        file_size: int,
        project_id: Optional[str] = None,
        collection_id: Optional[str] = None,
        tags: Optional[list] = None,
    ) -> Dict[str, Any]:
        """Process an approved document through the full pipeline.
        
        Args:
            doc_id: Document ID
            file_path: Path to the PDF file
            file_name: Original file name
            user_id: User ID
            file_hash: File hash
            file_size: File size in bytes
            project_id: Optional project ID
            collection_id: Optional collection ID
            tags: Optional tags
            
        Returns:
            Processing result dictionary
        """
        try:
            # Check proposal status before processing
            proposal_metadata = self.qdrant_manager.get_document_metadata(doc_id)
            
            if proposal_metadata:
                proposal_status = proposal_metadata.get("status", "unknown")
                
                # Reject processing if proposal is rejected
                if proposal_status == "rejected":
                    return {
                        "success": False,
                        "error": "Cannot process proposal with status 'rejected'. The proposal has been rejected and cannot be processed further.",
                        "doc_id": doc_id,
                        "status": proposal_status
                    }
                
                # Check if already approved (or pending_approval)
                if proposal_status not in ["approved", "pending_approval"]:
                    return {
                        "success": False,
                        "error": f"Document status '{proposal_status}' does not allow processing. Only approved or pending_approval documents can be processed.",
                        "doc_id": doc_id,
                        "status": proposal_status
                    }
            else:
                # Check if already approved (fallback)
                if not self.qdrant_manager.is_approved(doc_id):
                    return {
                        "success": False,
                        "error": "Document not approved",
                        "doc_id": doc_id
                    }
            
            # Process PDF
            docs = load_pdf(str(file_path))
            docs = clean_documents(docs)
            chunks = split_documents(docs)
            
            # Extract metadata
            extracted_metadata = extract_metadata(docs)
            
            # Extract structured sections
            try:
                extracted_sections = extract_sections(docs)
                sections_dict = extracted_sections.model_dump() if hasattr(extracted_sections, 'model_dump') else extracted_sections.dict()
            except Exception as e:
                print(f"Warning: Section extraction failed: {e}")
                sections_dict = {}
            
            # Retrieve parser_output from Qdrant
            parser_output = None
            try:
                parser_data = self.qdrant_manager.get_document_metadata(doc_id)
                if parser_data and parser_data.get("parser_output"):
                    parser_output = parser_data["parser_output"]
                    print(f"DEBUG: Retrieved parser_output from Qdrant for doc_id: {doc_id}")
            except Exception as e:
                print(f"Warning: Could not retrieve parser_output from Qdrant: {e}")
            
            # Prepare document metadata
            doc_metadata = DocumentMetadata(
                doc_id=doc_id,
                user_id=user_id,
                file_name=file_name,
                file_hash=file_hash,
                file_size=file_size,
                uploaded_at=datetime.utcnow(),
                processed_at=datetime.utcnow(),
                num_pages=len(docs),
                num_chunks=len(chunks),
                total_chars=sum(len(doc.page_content) for doc in docs),
                project_id=project_id,
                collection_id=collection_id,
                tags=tags or [],
                status="completed",
            )
            
            # Add metadata to chunks
            for i, chunk in enumerate(chunks):
                chunk.metadata.update(doc_metadata.to_dict())
                chunk.metadata.update({
                    "chunk_index": i,
                    "page_number": chunk.metadata.get("page", 1),
                })
                # Store extracted sections and parser_output in first chunk's metadata
                if i == 0:
                    if sections_dict:
                        chunk.metadata["extracted_sections"] = sections_dict
                    if parser_output:
                        chunk.metadata["parser_output"] = parser_output
                        print(f"DEBUG: Stored parser_output in first chunk metadata for doc_id: {doc_id}")
            
            # Store regular chunks in Qdrant
            vectorstore = self.qdrant_manager.create_vectorstore(chunks)
            
            # Store sections separately for section-by-section comparison
            section_documents = []
            if parser_output and "sections" in parser_output:
                from langchain_core.documents import Document
                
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
                            "file_name": file_name,
                            "file_hash": file_hash,
                            "user_id": user_id,
                            "start_page": section.get("start_page"),
                            "end_page": section.get("end_page"),
                            "has_tables": len(section.get("tables", [])) > 0,
                            "has_images": len(section.get("images", [])) > 0,
                        }
                    )
                    section_documents.append(section_doc)
                
                if section_documents:
                    print(f"DEBUG: Storing {len(section_documents)} sections separately for doc_id: {doc_id}")
                    self.qdrant_manager.create_vectorstore(section_documents)
                    print(f"DEBUG: ✅ Stored {len(section_documents)} sections in Qdrant")
            
            # Update parser output status to processed
            self.qdrant_manager.update_approval_status(
                doc_id,
                status="processed",
                processed_at=datetime.utcnow().isoformat()
            )
            
            return {
                "success": True,
                "doc_id": doc_id,
                "num_chunks": len(chunks),
                "num_pages": len(docs),
                "status": "completed",
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "doc_id": doc_id
            }

