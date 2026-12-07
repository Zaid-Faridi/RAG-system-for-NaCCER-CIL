"""LLM service wrapper."""

from langchain_google_genai import ChatGoogleGenerativeAI
from config.settings import Settings


class LLMService:
    """Simple LLM service wrapper."""
    
    def __init__(self, model: str = None, temperature: float = None):
        self.model = model or Settings.LLM_MODEL
        self.temperature = temperature or Settings.LLM_TEMPERATURE
        self._llm = None
    
    def get_llm(self):
        """Get LLM instance."""
        if self._llm is None:
            self._llm = ChatGoogleGenerativeAI(
                model=self.model,
                temperature=self.temperature,
            )
        return self._llm
    
    def invoke(self, prompt: str):
        """Invoke LLM with a prompt."""
        llm = self.get_llm()
        return llm.invoke(prompt)

