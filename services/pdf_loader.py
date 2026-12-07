"""PDF loader utilities - refactored to use modular services.

This module maintains backward compatibility while using the new modular structure.
"""

from typing import List, Optional
from services.ingestion import load_pdf, split_documents
from services.vectorstore import QdrantManager


def create_qdrant_vectorstore(
    chunks: List,
    collection_name: str = "pdf_embeddings",
    host: Optional[str] = None,
    port: Optional[int] = None,
    api_key: Optional[str] = None,
):
    """Create (or upsert into) a Qdrant collection from document chunks.
    
    Maintains backward compatibility with existing code.
    """
    qdrant_manager = QdrantManager(
        host=host,
        port=port,
        api_key=api_key,
        collection_name=collection_name,
    )
    return qdrant_manager.create_vectorstore(chunks)


def get_qdrant_vectorstore(
    collection_name: str = "pdf_embeddings",
    host: Optional[str] = None,
    port: Optional[int] = None,
    api_key: Optional[str] = None,
):
    """Connect to an existing Qdrant collection and return it as a vectorstore.
    
    Maintains backward compatibility with existing code.
    """
    qdrant_manager = QdrantManager(
        host=host,
        port=port,
        api_key=api_key,
        collection_name=collection_name,
    )
    return qdrant_manager.get_existing_vectorstore()


def process_pdf_to_qdrant(
    file_path: str,
    collection_name: str = "pdf_embeddings",
    host: Optional[str] = None,
    port: Optional[int] = None,
    api_key: Optional[str] = None,
):
    """End-to-end helper: load a PDF, split it, and store its embeddings in Qdrant.
    
    Maintains backward compatibility with existing code.
    """
    docs = load_pdf(file_path)
    chunks = split_documents(docs)
    return create_qdrant_vectorstore(
        chunks=chunks,
        collection_name=collection_name,
        host=host,
        port=port,
        api_key=api_key,
    )
