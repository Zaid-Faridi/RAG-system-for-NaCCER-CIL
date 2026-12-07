"""Team evaluation node - S&T-FIRST criteria."""

from typing import Dict, Any, List, Optional
import json
import re
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService


def extract_team_from_sections(parser_output: Dict[str, Any]) -> Dict[str, Any]:
    """Extract team information from sections 2, 3, and 16.
    
    Args:
        parser_output: Full parser output dictionary
        
    Returns:
        Dictionary containing team sections and extracted data
    """
    if not parser_output or "sections" not in parser_output:
        return {}
    
    sections = parser_output.get("sections", [])
    
    team_sections = {
        "section_2": None,  # Principal implementing agency
        "section_3": None,  # Sub-implementing agency
        "section_16": None,  # CV of project proponents
    }
    
    for section in sections:
        section_id = section.get("section_id", "")
        normalized_id = normalize_section_id(section_id)
        
        if normalized_id == "2":
            team_sections["section_2"] = section
        elif normalized_id == "3":
            team_sections["section_3"] = section
        elif normalized_id in ["16", "16.0"]:
            team_sections["section_16"] = section
    
    return team_sections


def normalize_section_id(section_id: str) -> str:
    """Normalize section ID to standard format."""
    if not section_id:
        return ""
    if section_id.endswith(".0"):
        return section_id[:-2]
    return section_id


def extract_team_members_from_section_16(section_16: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract team member information from section 16 CV.
    
    Args:
        section_16: Section 16 dictionary with CV text
        
    Returns:
        List of team member dictionaries
    """
    if not section_16:
        return []
    
    text = section_16.get("text", "")
    if not text:
        return []
    
    team_members = []
    
    # Look for Principal Investigator and Co-Investigator sections
    # Pattern: "Principal Investigator" followed by optional text, then "Name:" or content
    pi_match = re.search(r'Principal Investigator[^:]*?(?:Name:|Designation:)(.*?)(?:Co-Investigator|$)', text, re.DOTALL | re.IGNORECASE)
    if not pi_match:
        # Fallback: look for any Principal Investigator section
        pi_match = re.search(r'Principal Investigator.*?(?:Name:|Designation:)(.*?)(?:Co-Investigator|$)', text, re.DOTALL | re.IGNORECASE)
    
    # Pattern: "Co-Investigator" followed by optional text, then "Name:" or content
    coi_match = re.search(r'Co-Investigator[^:]*?(?:Name:|Designation:)(.*?)$', text, re.DOTALL | re.IGNORECASE)
    if not coi_match:
        # Fallback: look for any Co-Investigator section
        coi_match = re.search(r'Co-Investigator.*?(?:Name:|Designation:)(.*?)$', text, re.DOTALL | re.IGNORECASE)
    
    if pi_match:
        pi_text = pi_match.group(1).strip()
        member = extract_member_details(pi_text, "Principal Investigator")
        if member:
            team_members.append(member)
    
    if coi_match:
        coi_text = coi_match.group(1).strip()
        member = extract_member_details(coi_text, "Co-Investigator")
        if member:
            team_members.append(member)
    
    return team_members


def infer_team_from_extracted_data(
    team_members: List[Dict[str, Any]],
    team_sections: Dict[str, Any],
    llm_text: str = ""
) -> Dict[str, Any]:
    """Infer team assessment from extracted data when LLM JSON parsing fails.
    
    Args:
        team_members: List of extracted team member dictionaries
        team_sections: Dictionary of team sections
        llm_text: Raw LLM response text for explanation
        
    Returns:
        Result dictionary with team assessment
    """
    if not team_members:
        return {
            "team_score": 0.6,
            "technical_expertise": {
                "assessment": "Team information not available in document sections.",
                "key_skills": [],
                "experience_level": "Unknown",
                "years_experience": 0,
                "project_count": 0,
                "publication_count": 0,
                "qualifications": [],
                "score": 0.6,
            },
            "business_expertise": {
                "assessment": "Business expertise information not available.",
                "commercial_experience": "Not mentioned",
                "market_understanding": "Not mentioned",
                "has_commercial_background": False,
                "score": 0.6,
            },
            "mentors_advisors": {
                "mentors_list": [],
                "relevance": "Not mentioned",
                "contribution": "Not mentioned",
                "has_institutional_support": False,
                "score": 0.6,
            },
            "strengths": [],
            "weaknesses": ["Team details not available in document"],
            "recommendations": ["Provide detailed CV information in Section 16"],
            "explanation": "Team assessment based on available information. " + (llm_text[:200] if llm_text else ""),
        }
    
    # Aggregate team statistics
    total_experience = sum(m.get("years_experience", 0) for m in team_members)
    total_projects = sum(m.get("project_count", 0) for m in team_members)
    total_publications = sum(m.get("publication_count", 0) for m in team_members)
    all_qualifications = []
    for member in team_members:
        all_qualifications.extend(member.get("qualifications", []))
    
    # Check for commercial experience
    section_16_text = ""
    if team_sections.get("section_16"):
        section_16_text = team_sections["section_16"].get("text", "")
    
    has_commercial = any(
        keyword in section_16_text.lower()
        for keyword in ["commercial", "consultancy", "industry", "transfer", "application"]
    )
    
    # Calculate technical expertise score
    tech_score = 0.5
    if total_experience > 20:
        tech_score = 0.85
    elif total_experience > 10:
        tech_score = 0.75
    elif total_experience > 5:
        tech_score = 0.65
    
    if any("Ph.D" in q or "Ph.D" in str(q) for q in all_qualifications):
        tech_score = min(tech_score + 0.1, 1.0)
    
    if total_projects > 10:
        tech_score = min(tech_score + 0.1, 1.0)
    
    # Calculate business expertise score
    business_score = 0.5
    if has_commercial:
        business_score = 0.7
    
    # Check for institutional support
    section_2_text = ""
    if team_sections.get("section_2"):
        section_2_text = team_sections["section_2"].get("text", "")
    
    has_institutional = any(
        org in section_2_text
        for org in ["CSIR", "IIT", "NML", "CMPDI", "Institute", "Laboratory"]
    )
    
    mentors_score = 0.6
    if has_institutional:
        mentors_score = 0.75
    
    # Build assessment strings
    tech_assessment = f"Team has {total_experience} years of combined experience, {total_projects} projects, and {total_publications} publications."
    if all_qualifications:
        tech_assessment += f" Qualifications include: {', '.join(set(all_qualifications[:3]))}."
    
    business_assessment = "Commercial experience mentioned in CV." if has_commercial else "Limited explicit commercial experience mentioned."
    
    mentors_assessment = "Strong institutional backing from recognized organizations." if has_institutional else "Institutional support information available."
    
    # Determine experience level
    avg_experience = total_experience / len(team_members) if team_members else 0
    if avg_experience > 15:
        exp_level = "Senior"
    elif avg_experience > 8:
        exp_level = "Mid-level"
    else:
        exp_level = "Junior"
    
    # Build strengths and weaknesses
    strengths = []
    if total_experience > 15:
        strengths.append(f"Extensive combined experience ({total_experience} years)")
    if total_projects > 5:
        strengths.append(f"Strong project track record ({total_projects} projects)")
    if total_publications > 20:
        strengths.append(f"Strong research output ({total_publications} publications)")
    if has_institutional:
        strengths.append("Strong institutional backing")
    
    weaknesses = []
    if not has_commercial:
        weaknesses.append("Limited explicit commercial/business experience")
    if total_experience < 10:
        weaknesses.append("Limited combined experience")
    
    if not strengths:
        strengths.append("Team information extracted from document")
    
    overall_score = (tech_score * 0.5 + business_score * 0.3 + mentors_score * 0.2)
    
    return {
        "team_score": round(overall_score, 2),
        "technical_expertise": {
            "assessment": tech_assessment,
            "key_skills": list(set(all_qualifications[:5])),
            "experience_level": exp_level,
            "years_experience": total_experience,
            "project_count": total_projects,
            "publication_count": total_publications,
            "qualifications": list(set(all_qualifications[:5])),
            "score": round(tech_score, 2),
        },
        "business_expertise": {
            "assessment": business_assessment,
            "commercial_experience": "Mentioned in CV" if has_commercial else "Not explicitly mentioned",
            "market_understanding": "Inferred from industry work" if has_commercial else "Not clear",
            "has_commercial_background": has_commercial,
            "score": round(business_score, 2),
        },
        "mentors_advisors": {
            "mentors_list": [
                {
                    "name": m.get("name", "Unknown"),
                    "designation": m.get("designation", "N/A"),
                    "qualifications": m.get("qualifications", []),
                    "years_experience": m.get("years_experience", 0),
                    "expertise": m.get("text_summary", "")[:100] if m.get("text_summary") else "N/A",
                    "role": m.get("role", "Team Member"),
                    "institutional_affiliation": "See Section 2" if has_institutional else "N/A",
                }
                for m in team_members  # Include all team members as potential mentors
            ],
            "relevance": "High - Senior team members from recognized institutions" if has_institutional else "Moderate",
            "contribution": "Technical guidance and institutional support" if has_institutional else "Not explicitly mentioned",
            "has_institutional_support": has_institutional,
            "score": round(mentors_score, 2),
        },
        "strengths": strengths,
        "weaknesses": weaknesses if weaknesses else ["No major weaknesses identified"],
        "recommendations": ["Continue leveraging institutional expertise", "Document commercial applications more explicitly"] if has_institutional else ["Build stronger industry connections"],
        "explanation": f"Team assessment based on extracted CV data from Section 16. {tech_assessment} {business_assessment} {mentors_assessment}" + (f" LLM insights: {llm_text[:150]}" if llm_text else ""),
    }


def extract_member_details(text: str, role: str) -> Optional[Dict[str, Any]]:
    """Extract details of a team member from text.
    
    Args:
        text: Text containing member information
        role: Role of the member
        
    Returns:
        Dictionary with member details
    """
    if not text or len(text) < 50:
        return None
    
    # Extract name
    name_match = re.search(r'Name:\s*([^\n]+)', text, re.IGNORECASE)
    name = name_match.group(1).strip() if name_match else ""
    
    # Extract designation
    designation_match = re.search(r'Designation:\s*([^\n]+)', text, re.IGNORECASE)
    designation = designation_match.group(1).strip() if designation_match else ""
    
    # Extract qualifications - look for patterns like "B.Tech (Metallurgical Engineering), IIT-BHU"
    qualifications = []
    # Pattern 1: Full qualification with degree and specialization
    qual_pattern1 = r'(?:B\.Tech|M\.Tech|Ph\.D|B\.Sc|M\.Sc|Ph\.D)\s*\([^)]+\)[^●\n]*'
    matches1 = re.findall(qual_pattern1, text, re.IGNORECASE)
    qualifications.extend([m.strip() for m in matches1 if m.strip()])
    
    # Pattern 2: Just the degree type if pattern 1 didn't match
    if not qualifications:
        qual_pattern2 = r'(?:B\.Tech|M\.Tech|Ph\.D|B\.Sc|M\.Sc)\s+\([^)]+\)'
        matches2 = re.findall(qual_pattern2, text, re.IGNORECASE)
        qualifications.extend([m.strip() for m in matches2 if m.strip()])
    
    # Remove duplicates while preserving order
    seen = set()
    unique_quals = []
    for q in qualifications:
        q_clean = q.strip()
        if q_clean and q_clean not in seen:
            seen.add(q_clean)
            unique_quals.append(q_clean)
    qualifications = unique_quals[:5]
    
    # Extract experience - look for patterns like "~17 years", "14 years"
    experience_matches = re.findall(r'~?\s*(\d+)\s*(?:years?|yrs?)\s+of', text, re.IGNORECASE)
    if experience_matches:
        years_experience = int(experience_matches[0])
    else:
        # Fallback: any number followed by years
        experience_match = re.search(r'(\d+)\s*(?:years?|yrs?)', text, re.IGNORECASE)
        years_experience = int(experience_match.group(1)) if experience_match else 0
    
    # Extract project count - look for "As PI: X completed" or "As Co-PI: X completed" or "X projects"
    project_matches = re.findall(r'(?:As\s+(?:PI|Co-PI|Co-PI/Co-ordinator)):.*?(\d+)\s*(?:completed|ongoing|projects?)', text, re.IGNORECASE)
    if project_matches:
        # Sum all project counts
        project_count = sum(int(m) for m in project_matches)
    else:
        # Fallback: look for "X projects"
        projects_match = re.search(r'(\d+)\s*(?:projects?|completed|ongoing)', text, re.IGNORECASE)
        project_count = int(projects_match.group(1)) if projects_match else 0
    
    # Extract publications - look for "~45 publications" or "X publications"
    pubs_match = re.search(r'~?\s*(\d+).*?(?:publications?|papers?)', text, re.IGNORECASE)
    publication_count = int(pubs_match.group(1)) if pubs_match else 0
    
    return {
        "name": name,
        "role": role,
        "designation": designation,
        "qualifications": qualifications[:3],
        "years_experience": years_experience,
        "project_count": project_count,
        "publication_count": publication_count,
        "text_summary": text[:500],
    }


def team_node(state: EvaluationState) -> EvaluationState:
    """Team analysis node - S&T-FIRST criteria (15% weightage).
    
    Evaluates:
    - Technical expertise
    - Business expertise
    - Mentors/advisors
    """
    try:
        llm_service = VertexAIService()
        llm = llm_service.get_llm()
        
        proposal_text = state["proposal_text"]
        
        # Extract team sections from parser output
        parser_output = state.get("parser_output", {})
        team_sections = {}
        sections_processed = {}
        team_members = []
        
        if parser_output:
            team_sections = extract_team_from_sections(parser_output)
            
            # Track which sections were found
            sections_processed["section_2"] = {
                "found": team_sections.get("section_2") is not None,
                "title": team_sections.get("section_2", {}).get("title", "") if team_sections.get("section_2") else None,
            }
            sections_processed["section_3"] = {
                "found": team_sections.get("section_3") is not None,
                "title": team_sections.get("section_3", {}).get("title", "") if team_sections.get("section_3") else None,
            }
            sections_processed["section_16"] = {
                "found": team_sections.get("section_16") is not None,
                "title": team_sections.get("section_16", {}).get("title", "") if team_sections.get("section_16") else None,
            }
            
            # Extract team members from section 16
            if team_sections.get("section_16"):
                team_members = extract_team_members_from_section_16(team_sections["section_16"])
                sections_processed["section_16"]["team_members_count"] = len(team_members)
        
        # Build comprehensive context
        context_text = ""
        team_summary = ""
        
        if team_sections or team_members:
            section_2_text = team_sections.get("section_2", {}).get("text", "") if team_sections.get("section_2") else ""
            section_3_text = team_sections.get("section_3", {}).get("text", "") if team_sections.get("section_3") else ""
            section_16_text = team_sections.get("section_16", {}).get("text", "") if team_sections.get("section_16") else ""
            
            # Build team members summary
            if team_members:
                team_summary = "\n=== EXTRACTED TEAM MEMBERS ===\n"
                for i, member in enumerate(team_members, 1):
                    team_summary += f"""
Member {i}: {member.get('name', 'N/A')} ({member.get('role', 'N/A')})
- Designation: {member.get('designation', 'N/A')}
- Qualifications: {', '.join(member.get('qualifications', [])[:3])}
- Years of Experience: {member.get('years_experience', 0)}
- Projects Handled: {member.get('project_count', 0)}
- Publications: {member.get('publication_count', 0)}
"""
            
            context_text = f"""
=== COMPREHENSIVE TEAM CONTEXT FROM DOCUMENT ===

Principal Implementing Agency (Section 2):
{section_2_text[:500]}

Sub-Implementing Agency (Section 3):
{section_3_text[:500]}

CV of Project Proponents (Section 16):
{section_16_text[:2000]}

{team_summary}

=== END TEAM CONTEXT ===
"""
        
        prompt = f"""Evaluate the team behind this proposal based on S&T-FIRST criteria.

Proposal Context:
{proposal_text[:1500]}
{context_text}

Evaluate according to S&T-FIRST Team criteria (15% weightage):

1. Technical expertise
   - Analyze the qualifications, experience, and technical background from Section 16 CV
   - Look for: Educational qualifications, years of experience, relevant domain expertise
   - Look for: Number of projects handled, publications, technical achievements
   - INFER: Technical skills from qualifications and past work
   - Example: Ph.D in relevant field + years of experience + projects = strong technical expertise

2. Business expertise
   - INFER from: Commercial applications mentioned, consultancy experience, industry collaborations
   - Look for: Mentions of "commercial application", "consultancy", "industry", "transfer"
   - INFER: Business/commercial understanding from past commercial work
   - Check if team has worked with industry or commercialized research

3. Mentors/advisors
   - EXTRACT from Section 16 CV: All team members (Principal Investigator, Co-Investigator) who can serve as mentors
   - For each mentor, extract: Name, Designation, Qualifications, Years of Experience, Expertise
   - INFER: Mentorship from organizational structure (CSIR-NML, CMPDI = institutional backing)
   - INFER: Senior members with high experience/qualifications are potential mentors
   - Look for: Chief Scientist, Senior positions, extensive experience (>10 years), Ph.D holders

IMPORTANT: Extract and infer from Section 16 CV details. Look for:
- Educational qualifications (B.Tech, M.Tech, Ph.D)
- Years of experience in research/industry
- Number of projects completed (as PI, Co-PI)
- Publications count
- Commercial applications/consultancy experience
- Domain-specific expertise mentioned
- Senior designations (Chief Scientist, Senior Geologist, etc.)

Return a JSON object with:
- team_score: float (0.0-1.0) - overall team score based on expertise
- technical_expertise: dict with:
    - assessment: string (detailed assessment based on CV)
    - key_skills: list of strings (inferred from qualifications and experience)
    - experience_level: string (senior/mid-level/junior based on years and projects)
    - years_experience: int (extracted from CV)
    - project_count: int (total projects handled)
    - publication_count: int (if mentioned)
    - qualifications: list of strings (extracted qualifications)
    - score: float (0.0-1.0)
- business_expertise: dict with:
    - assessment: string (infer from commercial applications, consultancy)
    - commercial_experience: string (extracted from CV mentions)
    - market_understanding: string (inferred from industry work)
    - has_commercial_background: boolean
    - score: float (0.0-1.0)
- mentors_advisors: dict with:
    - mentors_list: list of objects, each with:
        - name: string (full name from Section 16 CV)
        - designation: string (e.g., "Chief Scientist", "Senior Geologist")
        - qualifications: list of strings (e.g., ["Ph.D (Carbonisation & Coke Quality)", "M.Tech (Metallurgy)"])
        - years_experience: int (extracted from CV)
        - expertise: string (domain/area of expertise)
        - role: string (e.g., "Principal Investigator", "Co-Investigator")
        - institutional_affiliation: string (e.g., "CSIR-NML", "CMPDI")
    - relevance: string (how relevant their guidance is)
    - contribution: string (what they can contribute)
    - has_institutional_support: boolean
    - score: float (0.0-1.0)
- strengths: list of strings (team strengths)
- weaknesses: list of strings (team gaps)
- recommendations: list of strings
- explanation: string (3-4 sentences explaining the score and team capabilities)

Return ONLY valid JSON."""

        response = llm.invoke(prompt)
        content = response.content if hasattr(response, "content") else str(response)
        
        # Extract JSON from response
        result = None
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            try:
                result = json.loads(json_match.group())
            except json.JSONDecodeError:
                result = None
        
        # Fallback: Use extracted team members data if JSON parsing failed
        if not result:
            result = infer_team_from_extracted_data(team_members, team_sections, content)
        
        # Ensure all required fields exist with defaults
        technical_exp = result.get("technical_expertise", {})
        if not isinstance(technical_exp, dict):
            technical_exp = {}
        technical_exp.setdefault("assessment", "Technical expertise assessed from team CV.")
        technical_exp.setdefault("key_skills", [])
        technical_exp.setdefault("experience_level", "Unknown")
        technical_exp.setdefault("years_experience", 0)
        technical_exp.setdefault("project_count", 0)
        technical_exp.setdefault("publication_count", 0)
        technical_exp.setdefault("qualifications", [])
        technical_exp.setdefault("score", 0.7)
        
        business_exp = result.get("business_expertise", {})
        if not isinstance(business_exp, dict):
            business_exp = {}
        business_exp.setdefault("assessment", "Business expertise assessed from team background.")
        business_exp.setdefault("commercial_experience", "Not explicitly mentioned")
        business_exp.setdefault("market_understanding", "Not explicitly mentioned")
        business_exp.setdefault("has_commercial_background", False)
        business_exp.setdefault("score", 0.7)
        
        mentors = result.get("mentors_advisors", {})
        if not isinstance(mentors, dict):
            mentors = {}
        # Ensure mentors_list is a list of objects
        if "mentors_list" not in mentors or not isinstance(mentors["mentors_list"], list):
            mentors["mentors_list"] = []
        # If mentors_list has strings instead of objects, convert using team_members data
        if mentors["mentors_list"] and isinstance(mentors["mentors_list"][0], str):
            # Convert string names to detailed objects using extracted team_members
            detailed_mentors = []
            for mentor_name in mentors["mentors_list"]:
                # Find matching team member
                matching_member = next(
                    (m for m in team_members if mentor_name.lower() in m.get("name", "").lower() or m.get("name", "").lower() in mentor_name.lower()),
                    None
                )
                if matching_member:
                    detailed_mentors.append({
                        "name": matching_member.get("name", mentor_name),
                        "designation": matching_member.get("designation", "N/A"),
                        "qualifications": matching_member.get("qualifications", []),
                        "years_experience": matching_member.get("years_experience", 0),
                        "expertise": matching_member.get("text_summary", "")[:100] if matching_member.get("text_summary") else "N/A",
                        "role": matching_member.get("role", "Team Member"),
                        "institutional_affiliation": "See Section 2" if team_sections.get("section_2") else "N/A",
                    })
                else:
                    detailed_mentors.append({
                        "name": mentor_name,
                        "designation": "N/A",
                        "qualifications": [],
                        "years_experience": 0,
                        "expertise": "N/A",
                        "role": "Team Member",
                        "institutional_affiliation": "N/A",
                    })
            mentors["mentors_list"] = detailed_mentors
        # If no mentors_list but we have team_members, use them as mentors
        elif not mentors["mentors_list"] and team_members:
            mentors["mentors_list"] = [
                {
                    "name": m.get("name", "Unknown"),
                    "designation": m.get("designation", "N/A"),
                    "qualifications": m.get("qualifications", []),
                    "years_experience": m.get("years_experience", 0),
                    "expertise": m.get("text_summary", "")[:100] if m.get("text_summary") else "N/A",
                    "role": m.get("role", "Team Member"),
                    "institutional_affiliation": "See Section 2" if team_sections.get("section_2") else "N/A",
                }
                for m in team_members
            ]
        mentors.setdefault("relevance", "Not explicitly mentioned")
        mentors.setdefault("contribution", "Not explicitly mentioned")
        mentors.setdefault("has_institutional_support", False)
        mentors.setdefault("score", 0.7)
        
        # Build sections processing summary
        sections_processing_summary = {
            "sections_found": [sid for sid, data in sections_processed.items() if data.get("found")],
            "sections_missing": [sid for sid, data in sections_processed.items() if not data.get("found")],
            "section_details": sections_processed,
            "team_members_extracted": team_members,
        }
        
        # Build data used for decision
        decision_data = {
            "sections_used": {
                "section_2": {
                    "title": sections_processed.get("section_2", {}).get("title"),
                    "found": sections_processed.get("section_2", {}).get("found", False),
                    "text_preview": (team_sections.get("section_2", {}).get("text", "")[:300] + "...") if team_sections.get("section_2") else None,
                },
                "section_3": {
                    "title": sections_processed.get("section_3", {}).get("title"),
                    "found": sections_processed.get("section_3", {}).get("found", False),
                    "text_preview": (team_sections.get("section_3", {}).get("text", "")[:300] + "...") if team_sections.get("section_3") else None,
                },
                "section_16": {
                    "title": sections_processed.get("section_16", {}).get("title"),
                    "found": sections_processed.get("section_16", {}).get("found", False),
                    "team_members_extracted": len(team_members),
                    "text_preview": (team_sections.get("section_16", {}).get("text", "")[:500] + "...") if team_sections.get("section_16") else None,
                },
            },
            "team_members_extracted": team_members,
            "extracted_summary": team_summary,
        }
        
        state["team_result"] = {
            "team_score": result.get("team_score", 0.7),
            "sections_processed": sections_processing_summary,  # Show which sections were processed
            "technical_expertise": technical_exp,
            "business_expertise": business_exp,
            "mentors_advisors": mentors,
            "strengths": result.get("strengths", []),
            "weaknesses": result.get("weaknesses", []),
            "recommendations": result.get("recommendations", []),
            "explanation": result.get("explanation", "Team analysis completed.") or "Team analysis completed.",
            "confidence": 0.85,
            "score": result.get("team_score", 0.7),  # For scoring service
            "decision_data": decision_data,  # Data used for decision
            "llm_raw_response": content,  # Raw LLM response
        }
        
    except Exception as e:
        state["team_result"] = {
            "team_score": 0.5,
            "technical_expertise": {"assessment": "", "key_skills": [], "experience_level": "", "score": 0.5},
            "business_expertise": {"assessment": "", "commercial_experience": "", "market_understanding": "", "score": 0.5},
            "mentors_advisors": {"mentors_list": [], "relevance": "", "contribution": "", "score": 0.5},
            "strengths": [],
            "weaknesses": [],
            "recommendations": [],
            "explanation": f"Error during team analysis: {str(e)}",
            "confidence": 0.0,
            "score": 0.5,
        }
    
    return state

