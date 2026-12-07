"""MongoDB client for storing results."""

from typing import Dict, Any, Optional, List
from datetime import datetime
from config.settings import Settings
import base64
from pathlib import Path


class MongoDBClient:
    """Client for MongoDB operations with in-memory fallback."""
    
    # In-memory storage as fallback when MongoDB is not available
    _in_memory_store: Dict[str, Dict[str, Any]] = {}
    
    def __init__(self):
        self.uri = Settings.MONGODB_URI
        self.db_name = Settings.MONGODB_DB
        self._client = None
        self._db = None
    
    def _get_client(self):
        """Get MongoDB client (lazy initialization)."""
        # Skip MongoDB if URI is not configured
        if not self.uri:
            return None
            
        if self._client is None:
            try:
                from pymongo import MongoClient
                self._client = MongoClient(self.uri)
                self._db = self._client[self.db_name]
            except ImportError:
                # pymongo not installed, silently use in-memory storage
                self._client = None
            except Exception:
                # Connection failed, silently use in-memory storage
                self._client = None
        return self._client
    
    def save_evaluation_result(self, proposal_id: str, report: Dict[str, Any]) -> bool:
        """Save evaluation result to MongoDB (or in-memory if MongoDB unavailable).
        
        Args:
            proposal_id: Proposal ID
            report: Evaluation report dictionary
            
        Returns:
            True if successful
        """
        client = self._get_client()
        
        # Try MongoDB first (only if configured)
        if client is not None:
            try:
                collection = self._db["evaluation_results"]
                document = {
                    "proposal_id": proposal_id,
                    **report,
                }
                collection.insert_one(document)
                return True
            except Exception:
                # MongoDB failed, silently fall back to in-memory storage
                pass
        
        # Use in-memory storage (default when MongoDB not configured)
        document = {
            "proposal_id": proposal_id,
            **report,
        }
        self._in_memory_store[proposal_id] = document
        return True
    
    def get_evaluation_result(self, proposal_id: str) -> Optional[Dict[str, Any]]:
        """Get evaluation result from MongoDB (or in-memory if MongoDB unavailable).
        
        Args:
            proposal_id: Proposal ID
            
        Returns:
            Evaluation result dictionary or None
        """
        client = self._get_client()
        
        # Try MongoDB first (only if configured)
        if client is not None:
            try:
                collection = self._db["evaluation_results"]
                result = collection.find_one({"proposal_id": proposal_id})
                if result:
                    result.pop("_id", None)  # Remove MongoDB _id
                    return result
            except Exception:
                # MongoDB failed, silently fall back to in-memory storage
                pass
        
        # Use in-memory storage (default when MongoDB not configured)
        return self._in_memory_store.get(proposal_id)
    
    def save_parser_output(self, doc_id: str, parser_output: Dict[str, Any], **additional_metadata) -> bool:
        """Save document parser output with optional additional metadata.
        
        Args:
            doc_id: Document ID
            parser_output: Parser output dictionary
            **additional_metadata: Additional metadata fields to store
            
        Returns:
            True if successful
        """
        client = self._get_client()
        
        # Get existing document if it exists
        existing = self.get_parser_output(doc_id)
        
        document = {
            "doc_id": doc_id,
            "parser_output": parser_output,
            "status": existing.get("status", "pending_approval") if existing else "pending_approval",
            "created_at": existing.get("created_at", datetime.utcnow().isoformat()) if existing else datetime.utcnow().isoformat(),
            "approved": existing.get("approved", False) if existing else False,
            "approved_at": existing.get("approved_at") if existing else None,
            "approved_by": existing.get("approved_by") if existing else None,
        }
        
        # Merge additional metadata (but don't override parser_output)
        for key, value in additional_metadata.items():
            if key != "parser_output":
                document[key] = value
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["parser_outputs"]
                # Upsert: update if exists, insert if not
                collection.update_one(
                    {"doc_id": doc_id},
                    {"$set": document},
                    upsert=True
                )
                return True
            except Exception:
                pass
        
        # Use in-memory storage
        if not hasattr(self.__class__, "_parser_outputs"):
            self.__class__._parser_outputs = {}
        
        # Merge with existing if present
        if doc_id in self.__class__._parser_outputs:
            self.__class__._parser_outputs[doc_id].update(document)
        else:
            self.__class__._parser_outputs[doc_id] = document
        return True
    
    def get_parser_output(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get document parser output.
        
        Args:
            doc_id: Document ID
            
        Returns:
            Parser output document or None
        """
        client = self._get_client()
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["parser_outputs"]
                result = collection.find_one({"doc_id": doc_id})
                if result:
                    result.pop("_id", None)
                    return result
            except Exception:
                pass
        
        # Use in-memory storage
        if hasattr(self.__class__, "_parser_outputs"):
            return self.__class__._parser_outputs.get(doc_id)
        return None
    
    def approve_parser_output(self, doc_id: str, approved_by: Optional[str] = None) -> bool:
        """Approve parser output and mark for processing.
        
        Args:
            doc_id: Document ID
            approved_by: User ID who approved
            
        Returns:
            True if successful
        """
        client = self._get_client()
        
        update_doc = {
            "status": "approved",
            "approved": True,
            "approved_at": datetime.utcnow().isoformat(),
            "approved_by": approved_by,
        }
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["parser_outputs"]
                result = collection.update_one(
                    {"doc_id": doc_id},
                    {"$set": update_doc}
                )
                return result.modified_count > 0
            except Exception:
                pass
        
        # Use in-memory storage
        if hasattr(self.__class__, "_parser_outputs"):
            if doc_id in self.__class__._parser_outputs:
                self.__class__._parser_outputs[doc_id].update(update_doc)
                return True
        return False
    
    def reject_parser_output(self, doc_id: str, reason: Optional[str] = None, rejected_by: Optional[str] = None) -> bool:
        """Reject parser output.
        
        Args:
            doc_id: Document ID
            reason: Reason for rejection
            rejected_by: User ID who rejected
            
        Returns:
            True if successful
        """
        client = self._get_client()
        
        update_doc = {
            "status": "rejected",
            "approved": False,
            "rejected_at": datetime.utcnow().isoformat(),
            "rejected_by": rejected_by,
            "rejection_reason": reason,
        }
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["parser_outputs"]
                result = collection.update_one(
                    {"doc_id": doc_id},
                    {"$set": update_doc}
                )
                return result.modified_count > 0
            except Exception:
                pass
        
        # Use in-memory storage
        if hasattr(self.__class__, "_parser_outputs"):
            if doc_id in self.__class__._parser_outputs:
                self.__class__._parser_outputs[doc_id].update(update_doc)
                return True
        return False
    
    def is_approved(self, doc_id: str) -> bool:
        """Check if parser output is approved.
        
        Args:
            doc_id: Document ID
            
        Returns:
            True if approved, False otherwise
        """
        parser_data = self.get_parser_output(doc_id)
        if parser_data:
            return parser_data.get("approved", False)
        return False
    
    def update_parser_status(self, doc_id: str, status: str, **additional_fields) -> bool:
        """Update parser output status.
        
        Args:
            doc_id: Document ID
            status: New status value
            **additional_fields: Additional fields to update
            
        Returns:
            True if successful
        """
        client = self._get_client()
        
        update_doc = {
            "status": status,
            **additional_fields
        }
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["parser_outputs"]
                result = collection.update_one(
                    {"doc_id": doc_id},
                    {"$set": update_doc}
                )
                # Also update in-memory for consistency
                if hasattr(self.__class__, "_parser_outputs"):
                    if doc_id in self.__class__._parser_outputs:
                        self.__class__._parser_outputs[doc_id].update(update_doc)
                return True
            except Exception:
                pass
        
        # Use in-memory storage
        if hasattr(self.__class__, "_parser_outputs"):
            if doc_id in self.__class__._parser_outputs:
                self.__class__._parser_outputs[doc_id].update(update_doc)
                return True
        return False
    
    # ==================== NEW METHODS FOR COMPLETE PROPOSAL STORAGE ====================
    
    def save_proposal_complete(
        self,
        doc_id: str,
        file_path: str,
        parser_output: Dict[str, Any],
        applicant_id: str,
        file_name: str,
        file_hash: str,
        file_size: int,
        **additional_metadata
    ) -> bool:
        """Save complete proposal: PDF + parser output + metadata to MongoDB.
        
        Args:
            doc_id: Document ID
            file_path: Path to PDF file
            parser_output: Parser output dictionary
            applicant_id: Applicant/user ID who uploaded
            file_name: Original file name
            file_hash: File hash
            file_size: File size in bytes
            **additional_metadata: Additional metadata fields
            
        Returns:
            True if successful
        """
        # Read PDF as base64 (for small files) or prepare for GridFS (for large files)
        pdf_base64 = None
        pdf_gridfs_id = None
        
        try:
            pdf_path = Path(file_path)
            if pdf_path.exists():
                file_size_mb = file_size / (1024 * 1024)
                
                # For small files (< 10MB), store as base64
                if file_size_mb < 10:
                    with open(pdf_path, 'rb') as f:
                        pdf_bytes = f.read()
                        pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                else:
                    # For large files, use GridFS if MongoDB available
                    client = self._get_client()
                    if client is not None:
                        try:
                            from gridfs import GridFS
                            fs = GridFS(self._db)
                            with open(pdf_path, 'rb') as f:
                                pdf_gridfs_id = fs.put(f, filename=file_name, doc_id=doc_id)
                        except ImportError:
                            # GridFS not available, fallback to base64 (might be too large)
                            print(f"WARNING: GridFS not available, using base64 for large file ({file_size_mb:.1f}MB)")
                            with open(pdf_path, 'rb') as f:
                                pdf_bytes = f.read()
                                pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                    else:
                        # MongoDB not available, use base64 for in-memory storage
                        with open(pdf_path, 'rb') as f:
                            pdf_bytes = f.read()
                            pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
        except Exception as e:
            print(f"WARNING: Could not read PDF file for storage: {e}")
            pdf_base64 = None
        
        # Get existing proposal if it exists
        existing = self.get_proposal_complete(doc_id)
        
        # Build complete proposal document
        document = {
            "doc_id": doc_id,
            "applicant_id": applicant_id,
            "file_name": file_name,
            "file_hash": file_hash,
            "file_size": file_size,
            "status": existing.get("status", "pending_submission") if existing else "pending_submission",
            "created_at": existing.get("created_at", datetime.utcnow().isoformat()) if existing else datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
            "parser_output": parser_output,
            "pdf_storage": {
                "type": "gridfs" if pdf_gridfs_id else "base64" if pdf_base64 else "file_path",
                "gridfs_id": str(pdf_gridfs_id) if pdf_gridfs_id else None,
                "file_path": file_path if not pdf_base64 and not pdf_gridfs_id else None,
                "file_size": file_size,
            },
            "evaluation_results": existing.get("evaluation_results", {}) if existing else {},
            "metadata": {
                **(existing.get("metadata", {}) if existing else {}),
                **additional_metadata,
            }
        }
        
        # Extract submission_id and issuing_authority_name from additional_metadata to store at root level
        if "submission_id" in additional_metadata:
            document["submission_id"] = additional_metadata["submission_id"]
        if "issuing_authority_name" in additional_metadata:
            document["issuing_authority_name"] = additional_metadata["issuing_authority_name"]
        
        # Store full base64 data separately for in-memory retrieval
        if pdf_base64 and not pdf_gridfs_id:
            if not hasattr(self.__class__, "_pdf_storage"):
                self.__class__._pdf_storage = {}
            self.__class__._pdf_storage[doc_id] = pdf_base64
        
        # Try MongoDB first
        client = self._get_client()
        if client is not None:
            try:
                collection = self._db["proposals"]
                
                # For MongoDB, if we have base64, try to use GridFS instead
                if pdf_base64 and not pdf_gridfs_id:
                    try:
                        from gridfs import GridFS
                        fs = GridFS(self._db)
                        pdf_bytes = base64.b64decode(pdf_base64)
                        pdf_gridfs_id = fs.put(pdf_bytes, filename=file_name, doc_id=doc_id)
                        document["pdf_storage"]["type"] = "gridfs"
                        document["pdf_storage"]["gridfs_id"] = str(pdf_gridfs_id)
                    except ImportError:
                        pass  # Keep base64 in document
                
                result = collection.update_one(
                    {"doc_id": doc_id},
                    {"$set": document},
                    upsert=True
                )
                
                # Verify the operation succeeded
                if result.acknowledged:
                    # Verify document was actually saved by querying it back
                    saved_doc = collection.find_one({"doc_id": doc_id})
                    if saved_doc:
                        print(f"DEBUG: ✅ Saved complete proposal to MongoDB: {doc_id} (collection: proposals, database: {self.db_name})")
                        return True
                    else:
                        print(f"WARNING: update_one succeeded but document not found after save: {doc_id}")
                else:
                    print(f"WARNING: MongoDB update_one operation not acknowledged for: {doc_id}")
            except Exception as e:
                print(f"WARNING: Failed to save to MongoDB: {e}")
                import traceback
                traceback.print_exc()
        
        # Use in-memory storage (fallback when MongoDB not available)
        if not hasattr(self.__class__, "_proposals_complete"):
            self.__class__._proposals_complete = {}
        
        self.__class__._proposals_complete[doc_id] = document
        print(f"DEBUG: ⚠️ Saved complete proposal to IN-MEMORY storage (MongoDB not configured): {doc_id}")
        return True
    
    def get_proposal_complete(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get complete proposal data: PDF + parser output + metadata + evaluations.
        
        Args:
            doc_id: Document ID
            
        Returns:
            Complete proposal document or None
        """
        client = self._get_client()
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["proposals"]
                result = collection.find_one({"doc_id": doc_id})
                if result:
                    result.pop("_id", None)
                    
                    # If PDF stored in GridFS, retrieve it as base64
                    pdf_storage = result.get("pdf_storage", {})
                    if pdf_storage.get("type") == "gridfs" and pdf_storage.get("gridfs_id"):
                        try:
                            from gridfs import GridFS
                            from bson import ObjectId
                            fs = GridFS(self._db)
                            # Convert string ID to ObjectId
                            gridfs_id = pdf_storage["gridfs_id"]
                            if isinstance(gridfs_id, str):
                                gridfs_id = ObjectId(gridfs_id)
                            grid_file = fs.get(gridfs_id)
                            pdf_bytes = grid_file.read()
                            pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')
                            result["pdf_storage"]["base64_data"] = pdf_base64
                            result["pdf_storage"]["type"] = "base64"  # Convert to base64 for retrieval
                        except Exception as e:
                            print(f"WARNING: Could not retrieve PDF from GridFS: {e}")
                            import traceback
                            traceback.print_exc()
                    
                    return result
            except Exception as e:
                print(f"WARNING: Failed to get from MongoDB: {e}")
        
        # Use in-memory storage
        if hasattr(self.__class__, "_proposals_complete"):
            proposal = self.__class__._proposals_complete.get(doc_id)
            if proposal:
                print(f"DEBUG: get_proposal_complete - Found proposal in in-memory storage for doc_id: {doc_id}")
                # Retrieve full PDF from separate storage if available
                if hasattr(self.__class__, "_pdf_storage") and doc_id in self.__class__._pdf_storage:
                    if "pdf_storage" in proposal:
                        proposal["pdf_storage"]["base64_data"] = self.__class__._pdf_storage[doc_id]
                        proposal["pdf_storage"]["type"] = "base64"
                return proposal
            else:
                print(f"DEBUG: get_proposal_complete - Proposal not found in in-memory storage for doc_id: {doc_id}")
                print(f"DEBUG: Available doc_ids in memory: {list(self.__class__._proposals_complete.keys())}")
        else:
            print(f"DEBUG: get_proposal_complete - _proposals_complete class variable does not exist")
        return None
    
    def save_applicant_evaluation_results(
        self,
        doc_id: str,
        novelty_result: Dict[str, Any],
        financial_result: Dict[str, Any]
    ) -> bool:
        """Save applicant dashboard evaluation results (Novelty + Financial).
        
        Args:
            doc_id: Document ID
            novelty_result: Novelty evaluation result
            financial_result: Financial compliance evaluation result
            
        Returns:
            True if successful
        """
        # Get existing proposal
        proposal = self.get_proposal_complete(doc_id)
        if not proposal:
            proposal = {"doc_id": doc_id, "evaluation_results": {}}
        
        # Update evaluation results
        if "evaluation_results" not in proposal:
            proposal["evaluation_results"] = {}
        
        proposal["evaluation_results"]["applicant_dashboard"] = {
            "novelty_result": novelty_result,
            "financial_result": financial_result,
            "evaluated_at": datetime.utcnow().isoformat()
        }
        
        # Save back
        client = self._get_client()
        if client is not None:
            try:
                collection = self._db["proposals"]
                collection.update_one(
                    {"doc_id": doc_id},
                    {"$set": {
                        "evaluation_results": proposal["evaluation_results"],
                        "updated_at": datetime.utcnow().isoformat()
                    }},
                    upsert=True
                )
                return True
            except Exception as e:
                print(f"WARNING: Failed to save applicant evaluation to MongoDB: {e}")
        
        # Update in-memory storage
        if not hasattr(self.__class__, "_proposals_complete"):
            self.__class__._proposals_complete = {}
        
        if doc_id in self.__class__._proposals_complete:
            self.__class__._proposals_complete[doc_id]["evaluation_results"] = proposal["evaluation_results"]
            self.__class__._proposals_complete[doc_id]["updated_at"] = datetime.utcnow().isoformat()
        else:
            self.__class__._proposals_complete[doc_id] = proposal
        return True
    
    def get_applicant_evaluation_results(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get applicant evaluation results (Novelty + Financial).
        
        Args:
            doc_id: Document ID
            
        Returns:
            Applicant evaluation results or None
        """
        proposal = self.get_proposal_complete(doc_id)
        if proposal and "evaluation_results" in proposal:
            return proposal["evaluation_results"].get("applicant_dashboard")
        return None
    
    def save_reviewer_evaluation_results(
        self,
        doc_id: str,
        evaluation_results: Dict[str, Any]
    ) -> bool:
        """Save complete reviewer evaluation results (all 6 nodes).
        
        Args:
            doc_id: Document ID
            evaluation_results: Complete evaluation results dictionary
            
        Returns:
            True if successful
        """
        # Get existing proposal
        proposal = self.get_proposal_complete(doc_id)
        if not proposal:
            proposal = {"doc_id": doc_id, "evaluation_results": {}}
        
        # Update evaluation results
        if "evaluation_results" not in proposal:
            proposal["evaluation_results"] = {}
        
        proposal["evaluation_results"]["reviewer_dashboard"] = {
            **evaluation_results,
            "evaluated_at": datetime.utcnow().isoformat()
        }
        
        # Save back
        client = self._get_client()
        if client is not None:
            try:
                collection = self._db["proposals"]
                collection.update_one(
                    {"doc_id": doc_id},
                    {"$set": {
                        "evaluation_results": proposal["evaluation_results"],
                        "updated_at": datetime.utcnow().isoformat()
                    }},
                    upsert=True
                )
                return True
            except Exception as e:
                print(f"WARNING: Failed to save reviewer evaluation to MongoDB: {e}")
        
        # Update in-memory storage
        if not hasattr(self.__class__, "_proposals_complete"):
            self.__class__._proposals_complete = {}
        
        if doc_id in self.__class__._proposals_complete:
            self.__class__._proposals_complete[doc_id]["evaluation_results"] = proposal["evaluation_results"]
            self.__class__._proposals_complete[doc_id]["updated_at"] = datetime.utcnow().isoformat()
        else:
            self.__class__._proposals_complete[doc_id] = proposal
        return True
    
    def get_reviewer_evaluation_results(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get reviewer evaluation results (all 6 nodes).
        
        Args:
            doc_id: Document ID
            
        Returns:
            Reviewer evaluation results or None
        """
        proposal = self.get_proposal_complete(doc_id)
        if not proposal:
            print(f"DEBUG: get_reviewer_evaluation_results - Proposal not found for doc_id: {doc_id}")
            return None
        
        if "evaluation_results" not in proposal:
            print(f"DEBUG: get_reviewer_evaluation_results - No evaluation_results key in proposal for doc_id: {doc_id}")
            return None
        
        reviewer_dashboard = proposal["evaluation_results"].get("reviewer_dashboard")
        if reviewer_dashboard:
            print(f"DEBUG: get_reviewer_evaluation_results - Found reviewer_dashboard data for doc_id: {doc_id}")
            print(f"DEBUG: Reviewer dashboard keys: {list(reviewer_dashboard.keys()) if reviewer_dashboard else 'None'}")
        else:
            print(f"DEBUG: get_reviewer_evaluation_results - No reviewer_dashboard key in evaluation_results for doc_id: {doc_id}")
            print(f"DEBUG: Available keys in evaluation_results: {list(proposal['evaluation_results'].keys())}")
        
        return reviewer_dashboard
    
    def list_proposals_by_applicant(self, applicant_id: str) -> List[Dict[str, Any]]:
        """List all proposals for a specific applicant.
        
        Args:
            applicant_id: Applicant/user ID
            
        Returns:
            List of proposal documents
        """
        client = self._get_client()
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["proposals"]
                results = list(collection.find({"applicant_id": applicant_id}))
                for result in results:
                    result.pop("_id", None)
                return results
            except Exception as e:
                print(f"WARNING: Failed to query MongoDB: {e}")
        
        # Use in-memory storage
        if hasattr(self.__class__, "_proposals_complete"):
            return [
                proposal for proposal in self.__class__._proposals_complete.values()
                if proposal.get("applicant_id") == applicant_id
            ]
        return []
    
    def list_all_proposals(
        self, 
        status: Optional[str] = None, 
        applicant_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List all proposals with optional filtering.
        
        Args:
            status: Optional status filter (pending_approval, approved, rejected, etc.)
            applicant_id: Optional filter by applicant ID
            
        Returns:
            List of all proposal documents matching the filters
        """
        client = self._get_client()
        
        # Build MongoDB query
        query = {}
        if status:
            query["status"] = status
        if applicant_id:
            query["applicant_id"] = applicant_id
        
        # Try MongoDB first
        if client is not None:
            try:
                collection = self._db["proposals"]
                results = list(collection.find(query))
                for result in results:
                    result.pop("_id", None)
                return results
            except Exception as e:
                print(f"WARNING: Failed to query MongoDB for proposals: {e}")
        
        # Fallback to in-memory storage
        if hasattr(self.__class__, "_proposals_complete"):
            proposals = list(self.__class__._proposals_complete.values())
            if status:
                proposals = [p for p in proposals if p.get("status") == status]
            if applicant_id:
                proposals = [p for p in proposals if p.get("applicant_id") == applicant_id]
            return proposals
        
        return []