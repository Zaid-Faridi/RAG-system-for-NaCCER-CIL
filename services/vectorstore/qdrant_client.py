"""Qdrant client for evaluation service."""

from typing import List, Optional, Dict, Any
from langchain_community.vectorstores import Qdrant
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.documents import Document
from config.settings import Settings


class QdrantClient:
    """Client for Qdrant vector database operations."""
    
    def __init__(self, collection_name: Optional[str] = None):
        self.collection_name = collection_name or Settings.QDRANT_COLLECTION
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model=Settings.EMBEDDING_MODEL,
        )
        self._vectorstore = None
    
    def _get_vectorstore(self) -> Qdrant:
        """Get or create vectorstore connection."""
        if self._vectorstore is None:
            # Check if collection exists first
            try:
                from qdrant_client import QdrantClient as NativeQdrantClient
                
                native_client = NativeQdrantClient(
                    url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
                    api_key=Settings.QDRANT_API_KEY,
                )
                
                # Check if collection exists
                try:
                    collection_info = native_client.get_collection(self.collection_name)
                    collection_dimension = collection_info.config.params.vectors.size
                    print(f"DEBUG: Collection '{self.collection_name}' exists with dimension: {collection_dimension}")
                except Exception as e:
                    error_msg = str(e)
                    if "doesn't exist" in error_msg.lower() or "404" in error_msg or "not found" in error_msg.lower():
                        # Collection doesn't exist - return None and let caller handle it
                        print(f"WARNING: Collection '{self.collection_name}' does not exist in Qdrant.")
                        # Don't raise - return None vectorstore so similarity search returns empty results
                        return None
                    raise
                
                # Verify embedding dimension matches collection dimension
                from services.vectorstore import QdrantManager
                qdrant_manager = QdrantManager(collection_name=self.collection_name)
                test_embedding = qdrant_manager.embeddings.embed_query("test")
                embedding_dimension = len(test_embedding)
                
                if collection_dimension != embedding_dimension:
                    error_msg = (
                        f"\n❌ CRITICAL: Embedding Dimension Mismatch!\n"
                        f"   Collection '{self.collection_name}' expects: {collection_dimension} dimensions\n"
                        f"   Embedding model '{Settings.EMBEDDING_MODEL}' produces: {embedding_dimension} dimensions\n"
                        f"\n"
                        f"   This will cause all similarity searches to fail!\n"
                        f"\n"
                        f"   Solutions:\n"
                        f"   1. Delete and recreate the collection (WARNING: all data will be lost)\n"
                        f"   2. Change EMBEDDING_MODEL to one that produces {collection_dimension} dimensions\n"
                        f"   3. Contact admin to migrate the collection to {embedding_dimension} dimensions\n"
                    )
                    print(error_msg)
                    raise ValueError(error_msg)
                else:
                    print(f"DEBUG: Verified dimension match - collection: {collection_dimension}, embedding: {embedding_dimension}")
            except ValueError:
                raise  # Re-raise dimension mismatch errors
            except Exception as e:
                error_msg = str(e)
                if "doesn't exist" in error_msg.lower() or "404" in error_msg:
                    # Collection doesn't exist - return None
                    print(f"WARNING: Collection '{self.collection_name}' does not exist: {e}")
                    return None
                print(f"WARNING: Could not verify dimensions: {e}")
            
            try:
                self._vectorstore = Qdrant.from_existing_collection(
                    collection_name=self.collection_name,
                    embedding=self.embeddings,
                    path=None,
                    url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
                    api_key=Settings.QDRANT_API_KEY,
                )
            except Exception as e:
                error_msg = str(e)
                if "doesn't exist" in error_msg.lower() or "404" in error_msg:
                    print(f"WARNING: Collection '{self.collection_name}' does not exist. Similarity search will return empty results.")
                    return None
                raise
        return self._vectorstore
    
    def similarity_search(
        self,
        query: str,
        k: int = 10,
        filter: Optional[Dict[str, Any]] = None,
    ) -> List[Document]:
        """Search for similar documents.
        
        Args:
            query: Query text
            k: Number of results
            filter: Metadata filter
            
        Returns:
            List of similar documents (excluding metadata-only points)
        """
        vectorstore = self._get_vectorstore()
        
        # If collection doesn't exist, return empty results
        if vectorstore is None:
            print(f"WARNING: Collection '{self.collection_name}' does not exist. Returning empty similarity search results.")
            return []
        
        # Build filter to exclude metadata-only points
        search_filter = filter.copy() if filter else {}
        if "must_not" not in search_filter:
            search_filter["must_not"] = []
        
        # Add filter to exclude metadata points
        search_filter["must_not"].append({
            "key": "is_metadata_point",
            "match": {"value": True}
        })
        
        try:
            if search_filter:
                # Qdrant filter format
                results = vectorstore.similarity_search(
                    query=query,
                    k=k * 2,  # Get more to account for filtering
                    filter=search_filter,
                )
            else:
                # Try to filter results after retrieval
                results = vectorstore.similarity_search(query=query, k=k * 2)
        except Exception as e:
            error_msg = str(e)
            if "doesn't exist" in error_msg.lower() or "404" in error_msg or "not found" in error_msg.lower():
                print(f"WARNING: Collection '{self.collection_name}' does not exist during search. Returning empty results.")
                return []
            raise
        
        # Filter out metadata points and None page_content
        filtered_results = []
        for doc in results:
            # Skip documents with None or invalid page_content
            if not doc.page_content or doc.page_content == "[METADATA_POINT]":
                continue
            # Skip if marked as metadata point
            if doc.metadata.get("is_metadata_point", False):
                continue
            filtered_results.append(doc)
            if len(filtered_results) >= k:
                break
        
        return filtered_results
    
    def similarity_search_with_scores(
        self,
        query: str,
        k: int = 10,
        filter: Optional[Dict[str, Any]] = None,
        exclude_doc_id: Optional[str] = None,
    ) -> List[tuple]:
        """Search for similar documents with similarity scores.
        
        Args:
            query: Query text
            k: Number of results
            filter: Metadata filter
            exclude_doc_id: Document ID to exclude from results
            
        Returns:
            List of tuples (Document, score) where score is distance (lower = more similar)
            Note: Qdrant returns distance, we'll convert to similarity in the novelty node
        """
        vectorstore = self._get_vectorstore()
        
        # If collection doesn't exist, return empty results
        if vectorstore is None:
            print(f"WARNING: Collection '{self.collection_name}' does not exist. Returning empty similarity search results.")
            return []
        
        # Build filter (we'll exclude doc_id manually, not via Qdrant filter)
        # Qdrant's must_not filter might not work correctly, so we filter manually
        search_filter = filter.copy() if filter else {}
        # Don't add must_not here - we'll filter manually after getting results
        
        # Try to use similarity_search_with_score (LangChain method)
        try:
            if hasattr(vectorstore, 'similarity_search_with_score'):
                # First, try without exclude filter to see if we get results
                # We'll filter manually after
                base_filter = search_filter.copy() if search_filter else {}
                # Remove must_not if it exists (we'll filter manually)
                if "must_not" in base_filter:
                    base_filter.pop("must_not")
                
                # Increase k to get more results, then filter
                print(f"DEBUG qdrant_client: Trying similarity_search_with_score, k={k * 3}")
                
                # Wrap in try-except to handle validation errors from metadata points
                try:
                    results_with_scores = vectorstore.similarity_search_with_score(
                        query=query,
                        k=k * 3,  # Get more results to account for filtering
                        filter=base_filter if base_filter else None,
                    )
                    print(f"DEBUG qdrant_client: Got {len(results_with_scores)} results from similarity_search_with_score")
                except Exception as e:
                    error_msg = str(e)
                    # Check if collection doesn't exist
                    if "doesn't exist" in error_msg.lower() or "404" in error_msg or "not found" in error_msg.lower():
                        print(f"WARNING: Collection '{self.collection_name}' does not exist. Returning empty similarity search results.")
                        return []
                    # If we get a validation error (metadata points with None page_content),
                    # try to retrieve using native client and filter manually
                    if "ValidationError" in str(type(e).__name__) or "page_content" in str(e).lower():
                        print(f"DEBUG qdrant_client: Validation error detected (likely metadata points): {e}")
                        print(f"DEBUG qdrant_client: Attempting to retrieve using native client...")
                        # Fall through to native client retrieval below
                        raise e
                    else:
                        raise
                
                # Filter out excluded doc_id, metadata points, and invalid documents
                filtered_results = []
                for doc, score in results_with_scores:
                    # Skip documents with None or invalid page_content (metadata points)
                    if not doc.page_content or doc.page_content == "[METADATA_POINT]":
                        continue
                    # Skip if marked as metadata point
                    if doc.metadata.get("is_metadata_point", False):
                        continue
                    
                    doc_id = doc.metadata.get("doc_id", "")
                    if exclude_doc_id and doc_id == exclude_doc_id:
                        print(f"DEBUG qdrant_client: Skipping excluded doc_id: {doc_id}")
                        continue
                    filtered_results.append((doc, score))
                    print(f"DEBUG qdrant_client: Added doc {doc_id[:8]}... with score {score:.3f}")
                    if len(filtered_results) >= k:
                        break
                
                print(f"DEBUG qdrant_client: Returning {len(filtered_results)} filtered results")
                return filtered_results
        except Exception as e:
            error_msg = str(e)
            # Check if collection doesn't exist
            if "doesn't exist" in error_msg.lower() or "404" in error_msg or "not found" in error_msg.lower():
                print(f"WARNING: Collection '{self.collection_name}' does not exist. Returning empty similarity search results.")
                return []
            print(f"DEBUG qdrant_client: Error in similarity_search_with_score: {e}, falling back to basic search")
            import traceback
            traceback.print_exc()
        
        # Fallback: use similarity_search and manually filter
        try:
            base_filter = search_filter.copy() if search_filter else {}
            # Remove must_not if it exists (we'll filter manually)
            if "must_not" in base_filter:
                base_filter.pop("must_not")
            
            print(f"DEBUG qdrant_client: Fallback - using similarity_search, k={k * 3}")
            try:
                if base_filter:
                    results = vectorstore.similarity_search(
                        query=query,
                        k=k * 3,  # Get more to account for filtering
                        filter=base_filter,
                    )
                else:
                    results = vectorstore.similarity_search(query=query, k=k * 3)
                
                print(f"DEBUG qdrant_client: Fallback got {len(results)} results")
            except Exception as e:
                error_msg = str(e)
                if "doesn't exist" in error_msg.lower() or "404" in error_msg or "not found" in error_msg.lower():
                    print(f"WARNING: Collection '{self.collection_name}' does not exist. Returning empty similarity search results.")
                    return []
                raise
            
            # Filter out excluded doc_id, metadata points, and invalid documents
            filtered_results = []
            valid_index = 0  # Track valid document index for distance estimation
            for doc in results:
                # Skip documents with None or invalid page_content (metadata points)
                if not doc.page_content or doc.page_content == "[METADATA_POINT]":
                    continue
                # Skip if marked as metadata point
                if doc.metadata.get("is_metadata_point", False):
                    continue
                
                doc_id = doc.metadata.get("doc_id", "")
                if exclude_doc_id and doc_id == exclude_doc_id:
                    print(f"DEBUG qdrant_client: Fallback skipping excluded doc_id: {doc_id}")
                    continue
                # Estimate similarity based on position (rough approximation)
                # Documents earlier in results are more similar
                # Use a small distance for top results (they're more similar)
                estimated_distance = min(0.3, valid_index * 0.05)  # Top result = 0.0, second = 0.05, etc.
                filtered_results.append((doc, estimated_distance))
                print(f"DEBUG qdrant_client: Fallback added doc {doc_id[:8]}... with estimated distance {estimated_distance:.3f}")
                valid_index += 1
                if len(filtered_results) >= k:
                    break
            
            print(f"DEBUG qdrant_client: Fallback returning {len(filtered_results)} filtered results")
            return filtered_results
        except Exception as e:
            print(f"DEBUG qdrant_client: Error in fallback similarity search: {e}")
            import traceback
            traceback.print_exc()
            return []

