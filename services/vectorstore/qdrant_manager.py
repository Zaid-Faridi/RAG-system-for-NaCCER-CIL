"""Qdrant vector database manager."""

from typing import List, Optional, Dict, Any
import json
from langchain_community.vectorstores import Qdrant
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from qdrant_client import QdrantClient as QdrantPythonClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
from config.settings import Settings


class QdrantManager:
    """Manager for Qdrant vector database operations."""
    
    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        api_key: Optional[str] = None,
        collection_name: Optional[str] = None,
    ):
        self.host = host or Settings.QDRANT_HOST
        self.port = port or Settings.QDRANT_PORT
        self.api_key = api_key or Settings.QDRANT_API_KEY
        self.collection_name = collection_name or Settings.QDRANT_COLLECTION
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model=Settings.EMBEDDING_MODEL,
        )
    
    def create_vectorstore(
        self,
        documents: List[Document],
        collection_name: Optional[str] = None,
    ) -> Qdrant:
        """Create a new Qdrant collection from documents, or add to existing.
        
        Args:
            documents: List of Document objects with metadata
            collection_name: Name of the collection (defaults to instance collection)
            
        Returns:
            Qdrant vectorstore instance
        """
        collection = collection_name or self.collection_name
        
        # Try to get existing collection first
        try:
            existing_vectorstore = self.get_existing_vectorstore(collection)
            # If collection exists, add documents to it
            existing_vectorstore.add_documents(documents)
            return existing_vectorstore
        except Exception:
            # Collection doesn't exist, create new one
            vectorstore = Qdrant.from_documents(
                documents=documents,
                embedding=self.embeddings,
                host=self.host,
                port=self.port,
                api_key=self.api_key,
                collection_name=collection,
            )
            return vectorstore
    
    def get_existing_vectorstore(
        self,
        collection_name: Optional[str] = None,
    ) -> Qdrant:
        """Connect to an existing Qdrant collection.
        
        Args:
            collection_name: Name of the collection (defaults to instance collection)
            
        Returns:
            Qdrant vectorstore instance
        """
        collection = collection_name or self.collection_name
        
        vectorstore = Qdrant.from_existing_collection(
            collection_name=collection,
            embedding=self.embeddings,
            path=None,
            url=f"http://{self.host}:{self.port}",
            api_key=self.api_key,
        )
        return vectorstore
    
    def add_documents(
        self,
        documents: List[Document],
        collection_name: Optional[str] = None,
    ) -> List[str]:
        """Add documents to an existing collection.
        
        Args:
            documents: List of Document objects
            collection_name: Name of the collection
            
        Returns:
            List of document IDs
        """
        vectorstore = self.get_existing_vectorstore(collection_name)
        ids = vectorstore.add_documents(documents)
        return ids
    
    def get_client(self) -> QdrantPythonClient:
        """Get Qdrant client for direct operations.
        
        Returns:
            QdrantPythonClient instance
        """
        return QdrantPythonClient(
            host=self.host,
            port=self.port,
            api_key=self.api_key,
        )
    
    def store_parser_output(
        self,
        doc_id: str,
        parser_output: Dict[str, Any],
        collection_name: Optional[str] = None,
    ) -> bool:
        """Store parser output in Qdrant as metadata in the first chunk.
        
        Args:
            doc_id: Document ID
            parser_output: Parser output dictionary
            collection_name: Name of the collection
            
        Returns:
            True if successful
        """
        try:
            collection = collection_name or self.collection_name
            client = self.get_client()
            
            # Find the first chunk for this document
            results = client.scroll(
                collection_name=collection,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id)
                        ),
                        FieldCondition(
                            key="chunk_index",
                            match=MatchValue(value=0)  # First chunk
                        ),
                    ]
                ),
                limit=1,
            )
            
            if results[0]:  # points found
                point = results[0][0]
                # Update the point's payload with parser_output
                new_payload = dict(point.payload) if point.payload else {}
                new_payload["parser_output"] = parser_output
                
                client.set_payload(
                    collection_name=collection,
                    payload=new_payload,
                    points=[point.id],
                )
                return True
            else:
                # Create a special metadata point for parser output if no chunks exist yet
                # This is a placeholder point that only stores metadata
                import uuid
                metadata_point_id = str(uuid.uuid4())
                
                # Store as a special document point with parser_output
                # We'll need to create a minimal embedding vector (zeros)
                # Since this is metadata-only, we'll store it with the first chunk later
                return False  # Will be stored when chunks are created
        except Exception as e:
            print(f"Error storing parser output in Qdrant: {e}")
            return False
    
    def _check_collection_exists(self, collection_name: Optional[str] = None) -> bool:
        """Check if collection exists in Qdrant.
        
        Returns:
            True if collection exists, False otherwise
        """
        collection = collection_name or self.collection_name
        client = self.get_client()
        try:
            client.get_collection(collection)
            return True
        except Exception:
            return False
    
    def get_parser_output(
        self,
        doc_id: str,
        collection_name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve parser output from Qdrant metadata.
        
        Args:
            doc_id: Document ID
            collection_name: Name of the collection
            
        Returns:
            Parser output dictionary or None
        """
        collection = collection_name or self.collection_name
        
        # Check if collection exists first
        if not self._check_collection_exists(collection):
            print(f"WARNING: Collection '{collection}' does not exist. Document may not have been processed yet.")
            return None
        
        try:
            # First, try to get from document metadata (metadata points)
            metadata = self.get_document_metadata(doc_id)
            if metadata and metadata.get("parser_output"):
                return metadata.get("parser_output")
            
            # Fallback: check in chunks (first chunk)
            collection = collection_name or self.collection_name
            client = self.get_client()
            
            results = client.scroll(
                collection_name=collection,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id)
                        ),
                        FieldCondition(
                            key="chunk_index",
                            match=MatchValue(value=0)
                        ),
                    ]
                ),
                limit=1,
            )
            
            if results[0]:
                payload = results[0][0].payload or {}
                if "parser_output" in payload:
                    return payload.get("parser_output")
            
            # Check any chunk as last resort
            results = client.scroll(
                collection_name=collection,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id)
                        ),
                    ]
                ),
                limit=10,
            )
            
            if results[0]:
                for point in results[0]:
                    payload = point.payload or {}
                    if "parser_output" in payload:
                        return payload.get("parser_output")
            
            return None
        except Exception as e:
            error_msg = str(e)
            # Check if collection doesn't exist
            if "doesn't exist" in error_msg.lower() or "404" in error_msg or "not found" in error_msg.lower():
                print(f"WARNING: Collection '{collection}' does not exist in Qdrant. Document may not have been processed yet.")
                return None
            print(f"Error retrieving parser output from Qdrant: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def store_document_metadata(
        self,
        doc_id: str,
        parser_output: Dict[str, Any],
        **additional_metadata
    ) -> bool:
        """Store document metadata (parser_output, approval status, file info) in Qdrant.
        
        This creates a metadata-only point that can exist before document chunks are created.
        The metadata is stored in a special point with a predictable ID format.
        
        Args:
            doc_id: Document ID
            parser_output: Parser output dictionary
            **additional_metadata: Additional metadata fields (status, file_path, etc.)
            
        Returns:
            True if successful
        """
        try:
            collection = self.collection_name
            client = self.get_client()
            
            # Create metadata document
            metadata = {
                "doc_id": doc_id,
                "parser_output": parser_output,
                "status": additional_metadata.get("status", "pending_approval"),
                "created_at": additional_metadata.get("created_at"),
                "approved": additional_metadata.get("approved", False),
                "approved_at": additional_metadata.get("approved_at"),
                "approved_by": additional_metadata.get("approved_by"),
                "rejected_at": additional_metadata.get("rejected_at"),
                "rejected_by": additional_metadata.get("rejected_by"),
                "rejection_reason": additional_metadata.get("rejection_reason"),
                "file_path": additional_metadata.get("file_path"),
                "file_name": additional_metadata.get("file_name"),
                "user_id": additional_metadata.get("user_id"),
                "applicant_id": additional_metadata.get("applicant_id") or additional_metadata.get("user_id"),  # Store applicant_id for filtering
                "file_hash": additional_metadata.get("file_hash"),
                "file_size": additional_metadata.get("file_size"),
                "project_id": additional_metadata.get("project_id"),
                "collection_id": additional_metadata.get("collection_id"),
                "tags": additional_metadata.get("tags", []),
                "submission_id": additional_metadata.get("submission_id"),  # Random submission ID
                "issuing_authority_name": additional_metadata.get("issuing_authority_name"),  # Issuing authority name
                "is_metadata_point": True,  # Mark this as a metadata-only point
            }
            
            # Use a predictable point ID based on doc_id
            # Format: metadata_{doc_id} as a hash to create a valid point ID
            import hashlib
            point_id = int(hashlib.md5(f"metadata_{doc_id}".encode()).hexdigest()[:8], 16)
            
            # Check if collection exists, get its dimension
            try:
                collection_info = client.get_collection(collection)
                vector_size = collection_info.config.params.vectors.size
                print(f"DEBUG: Existing collection '{collection}' has dimension: {vector_size}")
            except Exception:
                # Collection doesn't exist, create it with the correct embedding dimension
                # Get embedding dimension dynamically from the embeddings model
                try:
                    test_embedding = self.embeddings.embed_query("test")
                    embedding_dimension = len(test_embedding)
                    print(f"DEBUG: Embedding model produces {embedding_dimension} dimensions")
                except Exception as e:
                    print(f"WARNING: Could not determine embedding dimension: {e}. Using default 768.")
                    embedding_dimension = 768  # Default for embedding-001
                
                from qdrant_client.models import Distance, VectorParams
                client.create_collection(
                    collection_name=collection,
                    vectors_config=VectorParams(size=embedding_dimension, distance=Distance.COSINE),
                )
                vector_size = embedding_dimension
                print(f"DEBUG: Created collection '{collection}' with dimension: {vector_size}")
            
            # Verify embedding dimension matches collection dimension
            try:
                test_embedding = self.embeddings.embed_query("test")
                embedding_dimension = len(test_embedding)
                if embedding_dimension != vector_size:
                    print(f"⚠️ ERROR: Embedding dimension mismatch!")
                    print(f"   Collection dimension: {vector_size}")
                    print(f"   Embedding model dimension: {embedding_dimension}")
                    print(f"   This will cause similarity search to fail!")
                    raise ValueError(
                        f"Embedding dimension mismatch: collection expects {vector_size} dimensions, "
                        f"but embedding model produces {embedding_dimension} dimensions. "
                        f"Please recreate the collection with force_recreate=True or use a compatible embedding model."
                    )
            except Exception as e:
                if "mismatch" in str(e).lower():
                    raise
                print(f"WARNING: Could not verify embedding dimension: {e}")
            
            # Create a zero vector for metadata points
            zero_vector = [0.0] * vector_size
            
            # Add a placeholder page_content to metadata points to prevent errors
            # This ensures LangChain Document creation doesn't fail
            metadata["page_content"] = "[METADATA_POINT]"  # Placeholder to prevent None errors
            
            # Upsert the metadata point
            from qdrant_client.models import PointStruct
            client.upsert(
                collection_name=collection,
                points=[PointStruct(
                    id=point_id,
                    vector=zero_vector,
                    payload=metadata,
                )]
            )
            
            return True
        except Exception as e:
            print(f"Error storing document metadata in Qdrant: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def get_document_metadata(
        self,
        doc_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Get document metadata including parser_output and approval status.
        
        Args:
            doc_id: Document ID
            
        Returns:
            Document metadata dictionary or None
        """
        try:
            collection = self.collection_name
            client = self.get_client()
            
            # Try to find metadata point first
            import hashlib
            point_id = int(hashlib.md5(f"metadata_{doc_id}".encode()).hexdigest()[:8], 16)
            
            try:
                result = client.retrieve(
                    collection_name=collection,
                    ids=[point_id],
                )
                if result:
                    payload = result[0].payload
                    if payload and payload.get("is_metadata_point") and payload.get("doc_id") == doc_id:
                        return dict(payload)
            except Exception:
                pass
            
            # Fallback: check in chunks (first chunk)
            results = client.scroll(
                collection_name=collection,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id)
                        ),
                        FieldCondition(
                            key="chunk_index",
                            match=MatchValue(value=0)
                        ),
                    ]
                ),
                limit=1,
            )
            
            if results[0]:
                payload = results[0][0].payload or {}
                # Build metadata from chunk payload
                metadata = {
                    "doc_id": doc_id,
                    "parser_output": payload.get("parser_output"),
                    "status": payload.get("status", "unknown"),
                    "approved": payload.get("approved", False),
                }
                # Add other metadata fields if present
                for key in ["file_path", "file_name", "user_id", "file_hash", "file_size",
                           "project_id", "collection_id", "tags", "approved_at", "approved_by"]:
                    if key in payload:
                        metadata[key] = payload[key]
                return metadata
            
            return None
        except Exception as e:
            print(f"Error retrieving document metadata from Qdrant: {e}")
            return None
    
    def update_approval_status(
        self,
        doc_id: str,
        status: str,
        approved: bool = False,
        approved_by: Optional[str] = None,
        rejection_reason: Optional[str] = None,
        **additional_fields
    ) -> bool:
        """Update approval status in Qdrant.
        
        Args:
            doc_id: Document ID
            status: New status (approved, rejected, pending_approval, etc.)
            approved: Whether document is approved
            approved_by: User ID who approved
            rejection_reason: Reason for rejection
            **additional_fields: Additional fields to update
            
        Returns:
            True if successful
        """
        try:
            collection = self.collection_name
            client = self.get_client()
            
            from datetime import datetime
            
            update_payload = {
                "status": status,
                "approved": approved,
                **additional_fields
            }
            
            if approved and approved_by:
                update_payload["approved_at"] = datetime.utcnow().isoformat()
                update_payload["approved_by"] = approved_by
            elif not approved and rejection_reason:
                update_payload["rejected_at"] = datetime.utcnow().isoformat()
                update_payload["rejection_reason"] = rejection_reason
            
            # Try to update metadata point first
            import hashlib
            point_id = int(hashlib.md5(f"metadata_{doc_id}".encode()).hexdigest()[:8], 16)
            
            try:
                client.set_payload(
                    collection_name=collection,
                    payload=update_payload,
                    points=[point_id],
                )
                return True
            except Exception:
                # Metadata point doesn't exist, update in chunks
                pass
            
            # Update in all chunks for this document
            results = client.scroll(
                collection_name=collection,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id)
                        ),
                    ]
                ),
                limit=100,  # Update all chunks
            )
            
            if results[0]:
                point_ids = [point.id for point in results[0]]
                for pid in point_ids:
                    # Get existing payload and merge
                    try:
                        existing = client.retrieve(collection_name=collection, ids=[pid])
                        if existing:
                            existing_payload = existing[0].payload or {}
                            merged_payload = {**existing_payload, **update_payload}
                            client.set_payload(
                                collection_name=collection,
                                payload=merged_payload,
                                points=[pid],
                            )
                    except Exception:
                        pass
                return True
            
            return False
        except Exception as e:
            print(f"Error updating approval status in Qdrant: {e}")
            return False
    
    def is_approved(self, doc_id: str) -> bool:
        """Check if document is approved.
        
        Args:
            doc_id: Document ID
            
        Returns:
            True if approved, False otherwise
        """
        metadata = self.get_document_metadata(doc_id)
        if metadata:
            return metadata.get("approved", False)
        return False
    
    def delete_document(self, doc_id: str) -> bool:
        """Delete a document and all its associated data from Qdrant.
        
        This deletes:
        - All document chunks/sections
        - Document metadata point
        
        Args:
            doc_id: Document ID to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            collection = self.collection_name
            client = self.get_client()
            
            # Get all points associated with this doc_id
            results = client.scroll(
                collection_name=collection,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id)
                        ),
                    ]
                ),
                limit=10000,  # Get all points
                with_payload=False,
                with_vectors=False,
            )
            
            point_ids = [point.id for point in results[0]]
            
            # Also try to delete metadata point
            import hashlib
            metadata_point_id = int(hashlib.md5(f"metadata_{doc_id}".encode()).hexdigest()[:8], 16)
            if metadata_point_id not in point_ids:
                point_ids.append(metadata_point_id)
            
            if point_ids:
                # Delete in batches
                batch_size = 100
                for i in range(0, len(point_ids), batch_size):
                    batch = point_ids[i:i+batch_size]
                    client.delete(
                        collection_name=collection,
                        points_selector=batch,
                    )
                print(f"DEBUG: Deleted {len(point_ids)} points for document {doc_id}")
                return True
            else:
                print(f"WARNING: No points found to delete for document {doc_id}")
                return False
                
        except Exception as e:
            print(f"Error deleting document from Qdrant: {e}")
            import traceback
            traceback.print_exc()
            return False

