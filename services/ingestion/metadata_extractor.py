"""Metadata extraction from documents using LLM."""

from typing import Dict, Any, List
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI
from config.settings import Settings
import json


def extract_metadata(docs: List[Document]) -> Dict[str, Any]:
    """Extract structured metadata from documents using LLM.
    
    Args:
        docs: List of Document objects
        
    Returns:
        Dictionary with extracted metadata (title, org, PI, budget, domain, etc.)
    """
    # Combine all text for analysis
    full_text = "\n\n".join([doc.page_content for doc in docs[:5]])  # First 5 pages
    
    llm = ChatGoogleGenerativeAI(
        model=Settings.LLM_MODEL,
        temperature=Settings.LLM_TEMPERATURE,
    )
    
    prompt = f"""Extract structured metadata from this proposal document. Return a JSON object with the following fields:
- title: Proposal title
- organization: Organization name
- principal_investigator: Principal investigator name
- budget_total: Total budget (number)
- domain: Research domain/category
- summary: Brief summary (2-3 sentences)

Document text:
{full_text[:5000]}  # Limit to first 5000 chars

Return only valid JSON, no markdown formatting."""

    try:
        response = llm.invoke(prompt)
        content = response.content if hasattr(response, "content") else str(response)
        
        # Clean JSON response
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        
        metadata = json.loads(content)
        return metadata
    except Exception as e:
        # Return default metadata if extraction fails
        return {
            "title": "Unknown",
            "organization": "Unknown",
            "principal_investigator": "Unknown",
            "budget_total": 0,
            "domain": "Unknown",
            "summary": "Metadata extraction failed",
        }

