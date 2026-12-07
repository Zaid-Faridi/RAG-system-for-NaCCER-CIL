"""Vertex AI service for Gemini LLM."""

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from config.settings import Settings


class VertexAIService:
    """Service for interacting with Vertex AI / Gemini."""
    
    def __init__(self, project_id: str = None, location: str = None):
        self.project_id = project_id or Settings.GCP_PROJECT_ID
        self.location = location or Settings.VERTEX_AI_LOCATION
    
    def get_llm(self, model_name: str = None, temperature: float = None, enable_web_search: bool = False):
        """Get LLM instance.
        
        Args:
            model_name: Model name (defaults to settings)
            temperature: Temperature (defaults to settings)
            enable_web_search: Enable Google Search grounding (defaults to False)
            
        Returns:
            ChatGoogleGenerativeAI instance
        """
        llm_kwargs = {
            "model": model_name or Settings.LLM_MODEL,
            "temperature": temperature or Settings.LLM_TEMPERATURE,
        }
        
        # Enable Google Search grounding if requested
        # Web search is ALWAYS enabled for novelty evaluation
        if enable_web_search and Settings.GEMINI_WEB_SEARCH_ENABLED:
            # Pass google_search_retrieval through model_kwargs as per LangChain requirements
            # The warning says it was transferred to model_kwargs, so we pass it there
            if "model_kwargs" not in llm_kwargs:
                llm_kwargs["model_kwargs"] = {}
            llm_kwargs["model_kwargs"]["google_search_retrieval"] = {
                "mode": "GROUNDING_MODE_WEB_SEARCH"
            }
        
        return ChatGoogleGenerativeAI(**llm_kwargs)
    
    def get_embeddings(self):
        """Get embeddings model instance.
        
        Returns:
            GoogleGenerativeAIEmbeddings instance
        """
        return GoogleGenerativeAIEmbeddings(
            model=Settings.EMBEDDING_MODEL,
        )

