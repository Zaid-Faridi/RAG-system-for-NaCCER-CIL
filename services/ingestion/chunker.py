"""Text chunking utilities."""

from typing import List, Optional
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from config.settings import Settings


def split_documents(
    docs: List[Document],
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
) -> List[Document]:
    """Split documents into smaller overlapping chunks.
    
    Args:
        docs: List of Document objects to split
        chunk_size: Size of each chunk (defaults to settings)
        chunk_overlap: Overlap between chunks (defaults to settings)
        
    Returns:
        List of Document objects (chunks)
    """
    if chunk_size is None:
        chunk_size = Settings.DEFAULT_CHUNK_SIZE
    if chunk_overlap is None:
        chunk_overlap = Settings.DEFAULT_CHUNK_OVERLAP
    
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    chunks = text_splitter.split_documents(docs)
    return chunks

