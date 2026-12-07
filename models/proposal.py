"""Proposal data models."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class ProposalMetadata:
    """Metadata for a proposal document."""
    doc_id: str
    user_id: str
    file_name: str
    file_hash: str
    file_size: int
    uploaded_at: datetime
    processed_at: Optional[datetime] = None
    version: int = 1
    num_pages: int = 0
    num_chunks: int = 0
    total_chars: int = 0
    language: Optional[str] = None
    project_id: Optional[str] = None
    collection_id: Optional[str] = None
    tags: List[str] = None
    category: Optional[str] = None
    status: str = "processing"  # processing, completed, failed, rejected
    error_message: Optional[str] = None


@dataclass
class Proposal:
    """Complete proposal document with content and metadata."""
    metadata: ProposalMetadata
    text: str
    chunks: List[Dict[str, Any]]  # List of chunk dictionaries with text and metadata
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert proposal to dictionary."""
        return {
            "metadata": {
                "doc_id": self.metadata.doc_id,
                "user_id": self.metadata.user_id,
                "file_name": self.metadata.file_name,
                "file_hash": self.metadata.file_hash,
                "file_size": self.metadata.file_size,
                "uploaded_at": self.metadata.uploaded_at.isoformat(),
                "processed_at": self.metadata.processed_at.isoformat() if self.metadata.processed_at else None,
                "version": self.metadata.version,
                "num_pages": self.metadata.num_pages,
                "num_chunks": self.metadata.num_chunks,
                "total_chars": self.metadata.total_chars,
                "language": self.metadata.language,
                "project_id": self.metadata.project_id,
                "collection_id": self.metadata.collection_id,
                "tags": self.metadata.tags or [],
                "category": self.metadata.category,
                "status": self.metadata.status,
                "error_message": self.metadata.error_message,
            },
            "text": self.text,
            "chunks": self.chunks,
        }

