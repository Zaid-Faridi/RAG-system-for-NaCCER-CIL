"""Metadata schemas for documents and chunks."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class DocumentMetadata:
    """Document-level metadata (shared across all chunks)."""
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
    is_novel: Optional[bool] = None
    novelty_score: Optional[float] = None
    max_similarity: Optional[float] = None
    similar_doc_ids: List[str] = field(default_factory=list)
    is_duplicate: Optional[bool] = None
    status: str = "processing"
    error_message: Optional[str] = None
    project_id: Optional[str] = None
    collection_id: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    category: Optional[str] = None
    embedding_model: str = "models/embedding-001"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Qdrant payload."""
        return {
            "doc_id": self.doc_id,
            "user_id": self.user_id,
            "file_name": self.file_name,
            "file_hash": self.file_hash,
            "file_size": self.file_size,
            "uploaded_at": self.uploaded_at.isoformat(),
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
            "version": self.version,
            "num_pages": self.num_pages,
            "num_chunks": self.num_chunks,
            "total_chars": self.total_chars,
            "language": self.language,
            "is_novel": self.is_novel,
            "novelty_score": self.novelty_score,
            "max_similarity": self.max_similarity,
            "similar_doc_ids": self.similar_doc_ids,
            "is_duplicate": self.is_duplicate,
            "status": self.status,
            "error_message": self.error_message,
            "project_id": self.project_id,
            "collection_id": self.collection_id,
            "tags": self.tags,
            "category": self.category,
            "embedding_model": self.embedding_model,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
        }


@dataclass
class ChunkMetadata:
    """Chunk-level metadata (specific to each text chunk)."""
    chunk_index: int
    page_number: int
    chunk_size: int
    start_char: Optional[int] = None
    end_char: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "chunk_index": self.chunk_index,
            "page_number": self.page_number,
            "chunk_size": self.chunk_size,
            "start_char": self.start_char,
            "end_char": self.end_char,
        }

