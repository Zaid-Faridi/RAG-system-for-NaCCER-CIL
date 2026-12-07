"""Application settings."""

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application settings from environment variables."""
    
    # GCP Configuration
    GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "")
    GCP_REGION = os.getenv("GCP_REGION", "us-central1")
    
    # Vertex AI
    VERTEX_AI_LOCATION = os.getenv("VERTEX_AI_LOCATION", "us-central1")
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "models/embedding-001")
    # Use gemini-2.5-flash-lite for vision support (lightweight and fast)
    # Other options: gemini-1.5-pro, gemini-2.0-flash, gemini-1.5-flash
    LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash-lite")
    LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))
    
    # Cloud Storage
    STORAGE_BUCKET = os.getenv("STORAGE_BUCKET", f"{GCP_PROJECT_ID}-proposals")
    
    # Qdrant
    QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
    QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
    QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "proposals")
    QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
    
    # MongoDB
    MONGODB_URI = os.getenv("MONGODB_URI", "")
    MONGODB_DB = os.getenv("MONGODB_DB", "proposal_evaluation")
    
    # Firebase
    FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID", GCP_PROJECT_ID)
    
    # Google API Key (for Gemini)
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
    
    # OpenAI (for web search)
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    # Default to a generally available model; env var can override
    OPENAI_SEARCH_MODEL = os.getenv("OPENAI_SEARCH_MODEL", "gpt-4o-mini")
    
    # Chunking
    DEFAULT_CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
    DEFAULT_CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))
    
    # Gemini Web Search Grounding
    GEMINI_WEB_SEARCH_ENABLED = os.getenv("GEMINI_WEB_SEARCH_ENABLED", "true").lower() == "true"

