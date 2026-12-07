"""Text cleaning and normalization utilities."""

import re
from typing import List
from langchain_core.documents import Document


def clean_text(text: str) -> str:
    """Clean and normalize text.
    
    Args:
        text: Raw text to clean
        
    Returns:
        Cleaned text
    """
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove special characters that might cause issues
    text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f]', '', text)
    
    # Normalize line breaks
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def clean_documents(docs: List[Document]) -> List[Document]:
    """Clean text in a list of documents.
    
    Args:
        docs: List of Document objects
        
    Returns:
        List of Document objects with cleaned text
    """
    for doc in docs:
        doc.page_content = clean_text(doc.page_content)
    return docs

