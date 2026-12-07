"""Structured section extraction from proposal documents."""

from typing import Dict, Any, List, Optional
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field
from config.settings import Settings
import json
import re


class ProposalSection(BaseModel):
    """Structured proposal section model."""
    objectives: List[str] = Field(default_factory=list, description="List of research objectives")
    methodology: str = Field(default="", description="Research methodology description")
    budget_total: float = Field(default=0.0, description="Total budget requested")
    budget_breakdown: Dict[str, float] = Field(default_factory=dict, description="Budget breakdown by category")
    deliverables: List[str] = Field(default_factory=list, description="Expected deliverables")
    principal_investigator: Dict[str, Optional[str]] = Field(default_factory=lambda: {"name": "", "affiliation": "", "contact": ""}, description="PI information (name, affiliation, contact)")
    timeline: Dict[str, Any] = Field(default_factory=dict, description="Project timeline (duration, milestones)")
    equipment_requirements: List[str] = Field(default_factory=list, description="Equipment and infrastructure requirements")
    manpower_requirements: Dict[str, int] = Field(default_factory=dict, description="Manpower requirements by role")


def extract_sections(docs: List[Document]) -> ProposalSection:
    """Extract structured sections from proposal documents.
    
    Args:
        docs: List of Document objects from PDF
        
    Returns:
        ProposalSection object with extracted structured data
    """
    # Combine all text for analysis (use more pages for better extraction)
    full_text = "\n\n".join([doc.page_content for doc in docs])
    
    # Limit text to avoid token limits (keep first 8000 chars for better context)
    text_for_extraction = full_text[:8000]
    
    llm = ChatGoogleGenerativeAI(
        model=Settings.LLM_MODEL,
        temperature=0.1,  # Lower temperature for more consistent extraction
    )
    
    prompt = f"""Extract structured information from this R&D proposal document. 
    
The document may contain:
- Research objectives and goals
- Methodology and approach
- Budget information (total and breakdown by categories like equipment, manpower, overhead, etc.)
- Expected deliverables
- Principal Investigator (PI) information (name, affiliation, contact details)
- Project timeline and milestones
- Equipment and infrastructure requirements
- Manpower requirements (researchers, technicians, etc.)

Document text:
{text_for_extraction}

Extract the information and return a JSON object with the following structure:
{{
    "objectives": ["objective1", "objective2", ...],
    "methodology": "detailed methodology description",
    "budget_total": 0.0,
    "budget_breakdown": {{
        "equipment": 0.0,
        "manpower": 0.0,
        "overhead": 0.0,
        "travel": 0.0,
        "consumables": 0.0,
        "other": 0.0
    }},
    "deliverables": ["deliverable1", "deliverable2", ...],
    "principal_investigator": {{
        "name": "PI Name",
        "affiliation": "Organization/University",
        "contact": "email or phone"
    }},
    "timeline": {{
        "duration_months": 0,
        "start_date": "YYYY-MM-DD or description",
        "milestones": ["milestone1", "milestone2", ...]
    }},
    "equipment_requirements": ["equipment1", "equipment2", ...],
    "manpower_requirements": {{
        "researchers": 0,
        "technicians": 0,
        "students": 0,
        "other": 0
    }}
}}

If information is not found, use empty values (empty list [], empty string "", 0.0, empty dict {{}}).
Return only valid JSON, no markdown formatting or explanations."""

    try:
        response = llm.invoke(prompt)
        content = response.content if hasattr(response, "content") else str(response)
        
        # Clean JSON response
        content = content.strip()
        # Remove markdown code blocks if present
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        
        # Try to extract JSON from response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            json_str = json_match.group()
        else:
            json_str = content
        
        # Parse JSON
        extracted_data = json.loads(json_str)
        
        # Create ProposalSection object
        section = ProposalSection(**extracted_data)
        return section
        
    except Exception as e:
        # Return empty section if extraction fails
        print(f"Error extracting sections: {e}")
        return ProposalSection()


def get_section_text(docs: List[Document], section_name: str) -> str:
    """Extract text for a specific section by searching for section headers.
    
    Args:
        docs: List of Document objects
        section_name: Name of section to extract (e.g., "objectives", "methodology", "budget")
        
    Returns:
        Text content of the section
    """
    # Common section header patterns
    section_patterns = {
        "objectives": [r"objectives?", r"goals?", r"aims?", r"purpose"],
        "methodology": [r"methodology", r"approach", r"methods?", r"research\s+design"],
        "budget": [r"budget", r"cost", r"financial", r"funding", r"expenditure"],
        "deliverables": [r"deliverables?", r"outputs?", r"outcomes?", r"results?"],
        "timeline": [r"timeline", r"schedule", r"duration", r"milestones?", r"work\s+plan"],
        "equipment": [r"equipment", r"infrastructure", r"facilities?", r"resources?"],
        "manpower": [r"manpower", r"personnel", r"staff", r"team", r"human\s+resources"],
    }
    
    patterns = section_patterns.get(section_name.lower(), [])
    if not patterns:
        return ""
    
    full_text = "\n\n".join([doc.page_content for doc in docs])
    
    # Search for section headers
    for pattern in patterns:
        regex = re.compile(pattern, re.IGNORECASE)
        matches = list(regex.finditer(full_text))
        
        if matches:
            # Get text after the first match (up to next section or end)
            start_pos = matches[0].end()
            # Try to find next section (look for common headers)
            next_section_pattern = r"(?:\n\s*(?:[0-9]+\.?\s+)?(?:objectives?|methodology|budget|deliverables?|timeline|conclusion|references?))"
            next_match = re.search(next_section_pattern, full_text[start_pos:], re.IGNORECASE)
            
            if next_match:
                end_pos = start_pos + next_match.start()
                return full_text[start_pos:end_pos].strip()
            else:
                # Return remaining text
                return full_text[start_pos:start_pos+2000].strip()  # Limit to 2000 chars
    
    return ""

