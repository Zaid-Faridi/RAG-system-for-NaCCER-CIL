"""Embedding generation service."""

from typing import List
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from config.settings import Settings


class EmbeddingService:
    """Service for generating embeddings."""
    
    def __init__(self):
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model=Settings.EMBEDDING_MODEL,
        )
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a list of texts.
        
        Args:
            texts: List of text strings
            
        Returns:
            List of embedding vectors
        """
        return self.embeddings.embed_documents(texts)
    
    def embed_query(self, text: str) -> List[float]:
        """Generate embedding for a single query text.
        
        Args:
            text: Query text
            
        Returns:
            Embedding vector
        """
        return self.embeddings.embed_query(text)
    
    def get_embeddings_model(self):
        """Get the embeddings model instance."""
        return self.embeddings

