"""Policy knowledge base for MoC/CIL/S&T guidelines."""

from typing import List, Dict, Any, Optional
from pathlib import Path
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from services.vectorstore.qdrant_manager import QdrantManager
from config.settings import Settings
import os


class PolicyKnowledgeBase:
    """Knowledge base for storing and retrieving policy documents."""
    
    def __init__(self, collection_name: str = "policy_guidelines"):
        """Initialize the policy knowledge base.
        
        Args:
            collection_name: Qdrant collection name for policy documents
        """
        self.collection_name = collection_name
        self.qdrant_manager = QdrantManager(
            collection_name=collection_name,
        )
        self._vectorstore = None
    
    def _get_vectorstore(self):
        """Get or create vectorstore for policy documents."""
        if self._vectorstore is None:
            try:
                self._vectorstore = self.qdrant_manager.get_existing_vectorstore()
            except Exception as e:
                # Collection doesn't exist yet, will be created when documents are added
                # Silently handle this expected case - don't log 404 errors
                error_str = str(e).lower()
                if not any(phrase in error_str for phrase in ["doesn't exist", "404", "not found", "collection", "policy_guidelines"]):
                    # Only log unexpected errors
                    print(f"Warning: Could not get policy vectorstore: {e}")
                self._vectorstore = None
        return self._vectorstore
    
    def add_policy_document(self, text: str, metadata: Dict[str, Any]) -> bool:
        """Add a policy document to the knowledge base.
        
        Args:
            text: Policy document text
            metadata: Metadata dict with keys like:
                - source: "MoC", "CIL", "S&T"
                - document_type: "guideline", "regulation", "rule"
                - title: Document title
                - version: Document version
                - effective_date: When the policy is effective
                
        Returns:
            True if successful
        """
        try:
            # Create document
            doc = Document(
                page_content=text,
                metadata={
                    **metadata,
                    "collection": "policy",
                }
            )
            
            # Add to vectorstore (will create collection if it doesn't exist)
            if self._vectorstore is None:
                self._vectorstore = self.qdrant_manager.create_vectorstore([doc])
            else:
                self._vectorstore.add_documents([doc])
            
            return True
        except Exception as e:
            print(f"Error adding policy document: {e}")
            return False
    
    def search_policy(self, query: str, k: int = 5, source: Optional[str] = None) -> List[Document]:
        """Search for relevant policy documents.
        
        Args:
            query: Search query
            k: Number of results to return
            source: Filter by source (e.g., "MoC", "CIL", "S&T")
            
        Returns:
            List of relevant policy documents
        """
        try:
            vectorstore = self._get_vectorstore()
            if vectorstore is None:
                # Collection doesn't exist yet - return empty (policy docs not loaded)
                return []
            
            # Build filter if source is specified
            search_filter = None
            if source:
                search_filter = {
                    "must": [{"key": "source", "match": {"value": source}}]
                }
            
            # Search
            if search_filter:
                results = vectorstore.similarity_search(query, k=k, filter=search_filter)
            else:
                results = vectorstore.similarity_search(query, k=k)
            
            return results
        except Exception as e:
            # Silently handle missing collection (expected when policy docs not loaded)
            error_str = str(e).lower()
            if any(phrase in error_str for phrase in ["doesn't exist", "404", "not found", "collection", "policy_guidelines"]):
                # Collection doesn't exist - this is expected, don't log
                return []
            # Log other unexpected errors
            print(f"Error searching policy: {e}")
            return []
    
    def get_compliance_context(self, query: str, sources: Optional[List[str]] = None) -> str:
        """Get relevant policy context for compliance checking.
        
        Args:
            query: Query about compliance requirement
            sources: List of sources to search (e.g., ["MoC", "CIL", "S&T"])
            
        Returns:
            Combined context from relevant policy documents
        """
        all_results = []
        
        try:
            if sources:
                for source in sources:
                    results = self.search_policy(query, k=3, source=source)
                    all_results.extend(results)
            else:
                all_results = self.search_policy(query, k=5)
        except Exception:
            # Silently handle errors (collection doesn't exist yet)
            return ""
        
        # Combine results
        context_parts = []
        seen_content = set()
        
        for doc in all_results:
            content = doc.page_content[:500]  # Limit each document
            if content not in seen_content:
                context_parts.append(f"[{doc.metadata.get('source', 'Unknown')}] {doc.metadata.get('title', 'Policy')}\n{content}")
                seen_content.add(content)
        
        return "\n\n".join(context_parts)


def load_policy_documents(directory: str) -> List[Dict[str, Any]]:
    """Load policy documents from a directory.
    
    Args:
        directory: Directory path containing policy documents (PDF, TXT, MD files)
        
    Returns:
        List of document dictionaries with text and metadata
    """
    documents = []
    dir_path = Path(directory)
    
    if not dir_path.exists():
        print(f"Policy directory not found: {directory}")
        return documents
    
    # Supported file extensions
    extensions = {".pdf", ".txt", ".md", ".docx"}
    
    for file_path in dir_path.rglob("*"):
        if file_path.suffix.lower() in extensions:
            try:
                # Read file content
                if file_path.suffix.lower() == ".pdf":
                    # Use PDF loader
                    from services.ingestion.pdf_loader import load_pdf
                    docs = load_pdf(str(file_path))
                    text = "\n\n".join([doc.page_content for doc in docs])
                else:
                    # Read text file
                    with open(file_path, "r", encoding="utf-8") as f:
                        text = f.read()
                
                # Extract metadata from filename or directory structure
                # Assume structure: directory/source/document_type/title.ext
                parts = file_path.parts
                source = "Unknown"
                doc_type = "guideline"
                
                # Try to infer source from directory structure
                if "moc" in file_path.parent.name.lower():
                    source = "MoC"
                elif "cil" in file_path.parent.name.lower():
                    source = "CIL"
                elif "st" in file_path.parent.name.lower() or "s&t" in file_path.parent.name.lower():
                    source = "S&T"
                
                # Extract document type
                if "regulation" in file_path.name.lower():
                    doc_type = "regulation"
                elif "rule" in file_path.name.lower():
                    doc_type = "rule"
                elif "guideline" in file_path.name.lower():
                    doc_type = "guideline"
                
                documents.append({
                    "text": text,
                    "metadata": {
                        "source": source,
                        "document_type": doc_type,
                        "title": file_path.stem,
                        "file_path": str(file_path),
                    }
                })
                
            except Exception as e:
                print(f"Error loading policy document {file_path}: {e}")
    
    return documents

