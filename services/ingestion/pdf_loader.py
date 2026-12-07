"""PDF loading utilities."""

from typing import List
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document


def load_pdf(file_path: str) -> List[Document]:
    """Load a PDF into a list of LangChain Document objects.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        List of Document objects with page content and metadata
    """
    loader = PyPDFLoader(file_path)
    docs = loader.load()
    return docs

