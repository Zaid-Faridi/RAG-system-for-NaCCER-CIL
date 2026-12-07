"""Technical feasibility evaluation node."""

from typing import Dict, Any, List, Optional
import json
import re
import base64
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService


# Sections relevant for technical feasibility evaluation
TECHNICAL_RELEVANT_SECTIONS = ["1", "4", "8", "8.1", "8.2", "8.3"]


def _extract_sections_from_parser_output(parser_output: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Extract relevant sections from parser output."""
    sections = {}
    if not parser_output or "sections" not in parser_output:
        return sections
    
    for section in parser_output["sections"]:
        section_id = section.get("section_id", "")
        if section_id in TECHNICAL_RELEVANT_SECTIONS:
            sections[section_id] = {
                "section_id": section_id,
                "title": section.get("title", ""),
                "text": section.get("text", ""),
                "images": section.get("images", []),
            }
    
    return sections


def _build_section_context(sections: Dict[str, Dict[str, Any]]) -> str:
    """Build context string from relevant sections."""
    context_parts = []
    
    # Section 1: Project Title
    if "1" in sections:
        sec1 = sections["1"]
        context_parts.append(f"Section 1 - {sec1['title']}:\n{sec1['text']}")
    
    # Section 4: Definition of the issue
    if "4" in sections:
        sec4 = sections["4"]
        context_parts.append(f"Section 4 - {sec4['title']}:\n{sec4['text']}")
    
    # Section 8: Work Plan
    if "8" in sections:
        sec8 = sections["8"]
        context_parts.append(f"Section 8 - {sec8['title']}:\n{sec8['text']}")
    
    # Section 8.1: Methodology
    if "8.1" in sections:
        sec81 = sections["8.1"]
        context_parts.append(f"Section 8.1 - {sec81['title']}:\n{sec81['text']}")
    
    # Section 8.2: Organization of work elements
    if "8.2" in sections:
        sec82 = sections["8.2"]
        context_parts.append(f"Section 8.2 - {sec82['title']}:\n{sec82['text']}")
    
    # Section 8.3: Time schedule (text only, images handled separately)
    if "8.3" in sections:
        sec83 = sections["8.3"]
        context_parts.append(f"Section 8.3 - {sec83['title']}:\n{sec83['text']}")
    
    return "\n\n".join(context_parts)


def _prepare_image_messages(images: List[Dict[str, Any]]) -> tuple[List[Dict[str, str]], bool]:
    """Prepare image messages for LLM vision input.
    
    Returns tuple of (image_dicts, use_images_flag).
    Formats images as base64 data URIs in the format expected by LangChain's ChatGoogleGenerativeAI.
    For Gemini models, we use: {"type": "image_url", "image_url": "data:image/{format};base64,{data}"}
    """
    image_dicts = []
    for img in images:
        base64_data = img.get("base64_data", "")
        image_format = img.get("format", "png")
        
        if not base64_data:
            continue
        
        # Create data URI in the format expected by LangChain/Gemini
        data_uri = f"data:image/{image_format};base64,{base64_data}"
        
        # Format as dict expected by LangChain's multimodal message format
        image_dict = {
            "type": "image_url",
            "image_url": data_uri
        }
        image_dicts.append(image_dict)
    
    return image_dicts, len(image_dicts) > 0


def technical_node(state: EvaluationState) -> EvaluationState:
    """Technical feasibility analysis node.
    
    Uses sections 1, 4, 8, 8.1, 8.2, and 8.3 (including images from 8.3)
    to evaluate technical feasibility of the project.
    """
    try:
        llm_service = VertexAIService()
        llm = llm_service.get_llm()
        
        # Get parser output to extract sections
        parser_output = state.get("parser_output", {})
        if not parser_output or "sections" not in parser_output:
            # Try to get from Qdrant
            try:
                from services.vectorstore import QdrantManager
                proposal_id = state.get("proposal_id", "")
                if proposal_id:
                    qdrant_manager = QdrantManager(collection_name="proposals")
                    parser_data = qdrant_manager.get_document_metadata(proposal_id)
                    if parser_data and parser_data.get("parser_output"):
                        parser_output = parser_data["parser_output"]
                        print(f"DEBUG technical: Retrieved parser_output from Qdrant for doc_id: {proposal_id}")
            except Exception as e:
                print(f"WARNING: Could not retrieve parser_output: {e}")
        
        # Extract relevant sections
        sections = _extract_sections_from_parser_output(parser_output)
        
        # Initialize variables for decision data
        section_context = ""
        section_83_images = []
        
        if not sections:
            print(f"WARNING: No relevant sections found. Using fallback method.")
            # Fallback to old method
            proposal_text = state.get("proposal_text", "")
            if not proposal_text:
                raise ValueError("No proposal text or sections available")
            
            section_context = proposal_text[:3000]  # Use proposal text as context
            
            prompt = f"""Evaluate the technical feasibility of this proposal based on S&T-FIRST criteria.

Proposal:
{proposal_text[:3000]}

Evaluate according to S&T-FIRST Technical Feasibility criteria:
1. Feasibility & reasonability of the technical claims
2. Methodology used/to be used for validation
3. Roadmap for technology development
4. Resource requirements (equipment, personnel, infrastructure)
5. Timeline realism and achievability

Return a JSON object with:
- feasibility_score: float (0.0-1.0) - overall technical feasibility
- technical_claims_assessment: string - assessment of technical claims
- methodology_validation: string - evaluation of methodology
- technology_roadmap: string - assessment of development roadmap
- resource_requirements: dict
- timeline_assessment: string (realistic/optimistic/unrealistic)
- strengths: list of strings
- weaknesses: list of strings
- explanation: string (2-3 sentences explaining the score)"""

            response = llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
        else:
            # Build context from sections
            section_context = _build_section_context(sections)
            
            # Get images from section 8.3
            section_83_images = sections.get("8.3", {}).get("images", [])
            image_messages, has_images = _prepare_image_messages(section_83_images)
            
            # Build image instruction part separately (to avoid backslash in f-string)
            image_instruction = ""
            if section_83_images:
                image_instruction = """

IMPORTANT: Section 8.3 contains a time schedule chart (Bar Chart or PERT Chart) as an image. Analyze this image carefully to assess:
- Timeline realism and achievability
- Milestone alignment with project objectives
- Resource allocation over time
- Critical path and dependencies
"""
            
            # Build prompt
            prompt = f"""You are an expert evaluator for S&T-FIRST proposals. Analyze the technical feasibility of this proposal.

Use the following sections to understand the issue and evaluate technical feasibility:

{section_context}
{image_instruction}
Evaluate according to S&T-FIRST Technical Feasibility criteria:
1. Feasibility & reasonability of the technical claims (from Section 1 and 4)
2. Methodology used/to be used for validation (from Section 8.1)
3. Roadmap for technology development (from Section 8 and 8.2)
4. Resource requirements (equipment, personnel, infrastructure) - from Section 8.2
5. Timeline realism and achievability (from Section 8.3 text and chart image)

Return a JSON object with:
- feasibility_score: float (0.0-1.0) - overall technical feasibility score
- criterion_scores: dict with individual scores (0.0-1.0) for each criterion:
    - technical_claims_score: float - score for feasibility & reasonability of technical claims
    - validation_methodology_score: float - score for methodology validation approach
    - technology_roadmap_score: float - score for technology development roadmap
    - technical_soundness_score: float - score for overall technical soundness and robustness
    - resource_adequacy_score: float - score for resource requirements adequacy
    - timeline_realism_score: float - score for timeline realism (0.0=unrealistic, 0.5=optimistic, 1.0=realistic)
- technical_claims_assessment: string - detailed assessment of technical claims based on Sections 1 and 4
- methodology_validation: string - evaluation of methodology from Section 8.1
- technology_roadmap: string - assessment of development roadmap from Sections 8 and 8.2
- resource_requirements: dict with keys: equipment, personnel, infrastructure (from Section 8.2)
- resource_adequacy: dict with scores (0.0-1.0) for each resource type:
    - equipment_score: float - adequacy of equipment requirements
    - personnel_score: float - adequacy of personnel requirements
    - infrastructure_score: float - adequacy of infrastructure requirements
- timeline_assessment: string (realistic/optimistic/unrealistic) - based on Section 8.3 chart and text
- timeline_metrics: dict with numerical timeline analysis:
    - duration_months: int - total project duration in months (extract from Section 8.3 chart)
    - milestones_count: int - number of milestones identified
    - phases_count: int - number of development phases
    - has_parallel_activities: boolean - whether timeline shows parallel activities
    - buffer_percentage: float - estimated buffer time as percentage of total duration
- timeline_details: string - detailed analysis of timeline from Section 8.3 chart
- risk_assessment: dict with risk scores (0.0-1.0, where 1.0=high risk):
    - technical_risk_score: float - risk in technical implementation
    - timeline_risk_score: float - risk of timeline delays
    - resource_risk_score: float - risk in resource availability
    - overall_risk_score: float - overall project risk
- section_completeness: dict with completeness scores (0.0-1.0) for each section:
    - section_1_completeness: float - how complete is Section 1
    - section_4_completeness: float - how complete is Section 4
    - section_8_completeness: float - how complete is Section 8
    - section_8_1_completeness: float - how complete is Section 8.1
    - section_8_2_completeness: float - how complete is Section 8.2
    - section_8_3_completeness: float - how complete is Section 8.3 (including chart)
- methodology_robustness_score: float (0.0-1.0) - how robust is the validation methodology
- technology_readiness_level: int (1-9) - estimated Technology Readiness Level (TRL)
- strengths: list of strings - technical strengths identified
- weaknesses: list of strings - technical weaknesses or concerns
- explanation: string (2-3 sentences explaining the overall feasibility score)"""

            # Invoke LLM with images if available
            if has_images and image_messages:
                # For Gemini via LangChain ChatGoogleGenerativeAI, try multiple formats
                response = None
                last_error = None
                
                # Method 1: Use HumanMessage with dict format (standard LangChain multimodal)
                try:
                    from langchain_core.messages import HumanMessage
                    
                    # Content as list: [text_string, {"type": "image_url", "image_url": "data:..."}, ...]
                    content = [prompt] + image_messages
                    messages = [HumanMessage(content=content)]
                    
                    print(f"DEBUG: Method 1 - Invoking LLM with {len(image_messages)} image(s) using HumanMessage dict format")
                    response = llm.invoke(messages)
                    print("DEBUG: Successfully used Method 1 (HumanMessage with dict format)")
                except Exception as e1:
                    last_error = e1
                    print(f"DEBUG: Method 1 failed: {str(e1)[:200]}")
                
                # Method 2: Try using PIL Images directly (some LangChain versions support this)
                if response is None:
                    try:
                        from langchain_core.messages import HumanMessage
                        from PIL import Image
                        import io
                        
                        # Convert base64 back to PIL Images
                        pil_images = []
                        for img_dict in image_messages:
                            data_uri = img_dict.get("image_url", "")
                            if data_uri.startswith("data:image/"):
                                # Extract base64 data
                                base64_data = data_uri.split(",")[1]
                                image_bytes = base64.b64decode(base64_data)
                                pil_image = Image.open(io.BytesIO(image_bytes))
                                if pil_image.mode != 'RGB':
                                    pil_image = pil_image.convert('RGB')
                                pil_images.append(pil_image)
                        
                        if pil_images:
                            # Try passing PIL Images directly
                            content = [prompt] + pil_images
                            messages = [HumanMessage(content=content)]
                            
                            print(f"DEBUG: Method 2 - Trying PIL Images directly")
                            response = llm.invoke(messages)
                            print("DEBUG: Successfully used Method 2 (PIL Images)")
                    except Exception as e2:
                        last_error = e2
                        print(f"DEBUG: Method 2 failed: {str(e2)[:200]}")
                
                # Method 3: Try passing content directly to invoke (some versions support this)
                if response is None:
                    try:
                        # Try passing as list directly
                        content = [prompt] + image_messages
                        print(f"DEBUG: Method 3 - Trying direct invoke with content list")
                        response = llm.invoke(content)
                        print("DEBUG: Successfully used Method 3 (direct invoke)")
                    except Exception as e3:
                        last_error = e3
                        print(f"DEBUG: Method 3 failed: {str(e3)[:200]}")
                
                # Fallback: Text-only analysis
                if response is None:
                    print(f"WARNING: All image methods failed. Last error: {str(last_error)[:300] if last_error else 'Unknown'}")
                    print(f"Falling back to text-only analysis (images will be described in prompt)")
                    response = llm.invoke(prompt)
            else:
                response = llm.invoke(prompt)
            
            content = response.content if hasattr(response, "content") else str(response)
        
        # Extract JSON from response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            try:
                result = json.loads(json_match.group())
            except json.JSONDecodeError:
                # Try to extract JSON from code blocks
                json_match = re.search(r'```json\s*(\{.*?\})\s*```', content, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group(1))
                else:
                    result = {
                        "feasibility_score": 0.7,
                        "criterion_scores": {},
                        "resource_requirements": {},
                        "resource_adequacy": {},
                        "timeline_assessment": "realistic",
                        "timeline_metrics": {},
                        "risk_assessment": {},
                        "section_completeness": {},
                        "strengths": [],
                        "weaknesses": [],
                        "explanation": content[:500],
                    }
        else:
            result = {
                "feasibility_score": 0.7,
                "criterion_scores": {},
                "resource_requirements": {},
                "resource_adequacy": {},
                "timeline_assessment": "realistic",
                "timeline_metrics": {},
                "risk_assessment": {},
                "section_completeness": {},
                "strengths": [],
                "weaknesses": [],
                "explanation": content[:500],
            }
        
        # Build decision data
        sections_used = list(sections.keys()) if sections else []
        decision_data = {
            "sections_used": sections_used,
            "section_context_preview": section_context[:500] + "..." if sections else state.get("proposal_text", "")[:500],
            "has_section_83_images": len(section_83_images) > 0 if sections else False,
            "image_count": len(section_83_images) if sections else 0,
            "prompt_preview": prompt[:300] + "..." if len(prompt) > 300 else prompt,
        }
        
        # Extract and validate numerical metrics
        criterion_scores = result.get("criterion_scores", {})
        resource_adequacy = result.get("resource_adequacy", {})
        timeline_metrics = result.get("timeline_metrics", {})
        risk_assessment = result.get("risk_assessment", {})
        section_completeness = result.get("section_completeness", {})
        
        # Ensure all scores are valid numbers between 0 and 1
        def validate_score(score, default=0.7):
            if score is None or not isinstance(score, (int, float)):
                return default
            return max(0.0, min(1.0, float(score)))
        
        # Validate other numerical fields first (needed for criterion_scores)
        methodology_robustness = validate_score(result.get("methodology_robustness_score"), 0.7)
        
        # Validate criterion scores - map to expected format
        # Support both old format (methodology_score, roadmap_score) and new format
        raw_criterion_scores = criterion_scores  # Keep original for reference
        criterion_scores = {
            "technical_claims_score": validate_score(
                raw_criterion_scores.get("technical_claims_score"), 0.7
            ),
            "validation_methodology_score": validate_score(
                raw_criterion_scores.get("validation_methodology_score") or raw_criterion_scores.get("methodology_score"), 
                0.7
            ),
            "technology_roadmap_score": validate_score(
                raw_criterion_scores.get("technology_roadmap_score") or raw_criterion_scores.get("roadmap_score"), 
                0.7
            ),
            "technical_soundness_score": validate_score(
                raw_criterion_scores.get("technical_soundness_score") or methodology_robustness, 
                0.7
            ),
            "resource_adequacy_score": validate_score(
                raw_criterion_scores.get("resource_adequacy_score"), 0.7
            ),
            "timeline_realism_score": validate_score(
                raw_criterion_scores.get("timeline_realism_score"), 0.7
            ),
        }
        
        # Validate resource adequacy scores
        resource_adequacy = {
            "equipment_score": validate_score(resource_adequacy.get("equipment_score"), 0.7),
            "personnel_score": validate_score(resource_adequacy.get("personnel_score"), 0.7),
            "infrastructure_score": validate_score(resource_adequacy.get("infrastructure_score"), 0.7),
        }
        
        # Validate risk scores
        risk_assessment = {
            "technical_risk_score": validate_score(risk_assessment.get("technical_risk_score"), 0.5),
            "timeline_risk_score": validate_score(risk_assessment.get("timeline_risk_score"), 0.5),
            "resource_risk_score": validate_score(risk_assessment.get("resource_risk_score"), 0.5),
            "overall_risk_score": validate_score(risk_assessment.get("overall_risk_score"), 0.5),
        }
        
        # Validate section completeness scores
        section_completeness = {
            "section_1_completeness": validate_score(section_completeness.get("section_1_completeness"), 0.8),
            "section_4_completeness": validate_score(section_completeness.get("section_4_completeness"), 0.8),
            "section_8_completeness": validate_score(section_completeness.get("section_8_completeness"), 0.8),
            "section_8_1_completeness": validate_score(section_completeness.get("section_8_1_completeness"), 0.8),
            "section_8_2_completeness": validate_score(section_completeness.get("section_8_2_completeness"), 0.8),
            "section_8_3_completeness": validate_score(section_completeness.get("section_8_3_completeness"), 0.8),
        }
        
        # Validate technology readiness level
        technology_readiness_level = result.get("technology_readiness_level")
        if technology_readiness_level is None or not isinstance(technology_readiness_level, int):
            technology_readiness_level = 4  # Default to TRL 4 (Technology validated in lab)
        else:
            technology_readiness_level = max(1, min(9, int(technology_readiness_level)))
        
        # Validate timeline metrics
        timeline_metrics = {
            "duration_months": timeline_metrics.get("duration_months") if isinstance(timeline_metrics.get("duration_months"), int) else None,
            "milestones_count": timeline_metrics.get("milestones_count") if isinstance(timeline_metrics.get("milestones_count"), int) else None,
            "phases_count": timeline_metrics.get("phases_count") if isinstance(timeline_metrics.get("phases_count"), int) else None,
            "has_parallel_activities": timeline_metrics.get("has_parallel_activities", False) if isinstance(timeline_metrics.get("has_parallel_activities"), bool) else False,
            "buffer_percentage": validate_score(timeline_metrics.get("buffer_percentage"), 0.15) if timeline_metrics.get("buffer_percentage") is not None else None,
        }
        
        # Build resource assessment text from resource_requirements
        resource_assessment_parts = []
        resource_reqs = result.get("resource_requirements", {})
        if resource_reqs.get("equipment"):
            resource_assessment_parts.append(f"Equipment: {resource_reqs['equipment']}")
        if resource_reqs.get("personnel"):
            resource_assessment_parts.append(f"Personnel: {resource_reqs['personnel']}")
        if resource_reqs.get("infrastructure"):
            resource_assessment_parts.append(f"Infrastructure: {resource_reqs['infrastructure']}")
        resource_assessment = " ".join(resource_assessment_parts) if resource_assessment_parts else ""
        
        # Build timeline assessment text
        timeline_assessment_text = result.get("timeline_details", "")
        if not timeline_assessment_text:
            timeline_assessment_text = f"Timeline assessment: {result.get('timeline_assessment', 'realistic')}"
        
        # Structure output to match the expected format
        feasibility_score = validate_score(result.get("feasibility_score"), 0.7)
        
        state["technical_result"] = {
            # Overall score
            "score": feasibility_score,
            "feasibility_score": feasibility_score,  # Keep for backward compatibility
            
            # Subscores matching the expected structure
            "subscores": {
                "technical_claims_score": criterion_scores["technical_claims_score"],
                "validation_methodology_score": criterion_scores["validation_methodology_score"],
                "technology_roadmap_score": criterion_scores["technology_roadmap_score"],
                "technical_soundness_score": criterion_scores["technical_soundness_score"],
                "resource_adequacy_score": criterion_scores["resource_adequacy_score"],
                "timeline_realism_score": criterion_scores["timeline_realism_score"],
            },
            
            # Guideline mapping
            "guideline_mapping": {
                "feasibility_of_technical_claims": "technical_claims_score",
                "validation_methodology": "validation_methodology_score",
                "roadmap_for_technology_development": "technology_roadmap_score",
                "technical_soundness": "technical_soundness_score",
                "resource_adequacy": "resource_adequacy_score",
            },
            
            # Analysis section
            "analysis": {
                "technical_claims_assessment": result.get("technical_claims_assessment", ""),
                "validation_methodology_assessment": result.get("methodology_validation", ""),
                "roadmap_assessment": result.get("technology_roadmap", ""),
                "resource_assessment": resource_assessment,
                "timeline_assessment": timeline_assessment_text,
                "technology_readiness_level": str(technology_readiness_level),
                "risk_assessment": risk_assessment,
                "section_completeness": section_completeness,
            },
            
            # Keep original fields for backward compatibility
            "criterion_scores": criterion_scores,
            "technical_claims_assessment": result.get("technical_claims_assessment", ""),
            "methodology_validation": result.get("methodology_validation", ""),
            "methodology_robustness_score": methodology_robustness,
            "technology_roadmap": result.get("technology_roadmap", ""),
            "technology_readiness_level": technology_readiness_level,
            "resource_requirements": resource_reqs,
            "resource_adequacy": resource_adequacy,
            "timeline_assessment": result.get("timeline_assessment", "realistic"),
            "timeline_metrics": timeline_metrics,
            "timeline_details": result.get("timeline_details", ""),
            "risk_assessment": risk_assessment,
            "section_completeness": section_completeness,
            "strengths": result.get("strengths", []),
            "weaknesses": result.get("weaknesses", []),
            "explanation": result.get("explanation", "Technical analysis completed."),
            "confidence": 0.85,
            "decision_data": decision_data,
            "llm_raw_response": content,
        }
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"ERROR in technical_node: {e}")
        print(error_trace)
        
        state["technical_result"] = {
            "score": 0.5,
            "feasibility_score": 0.5,
            "subscores": {
                "technical_claims_score": 0.5,
                "validation_methodology_score": 0.5,
                "technology_roadmap_score": 0.5,
                "technical_soundness_score": 0.5,
                "resource_adequacy_score": 0.5,
                "timeline_realism_score": 0.5,
            },
            "guideline_mapping": {
                "feasibility_of_technical_claims": "technical_claims_score",
                "validation_methodology": "validation_methodology_score",
                "roadmap_for_technology_development": "technology_roadmap_score",
                "technical_soundness": "technical_soundness_score",
                "resource_adequacy": "resource_adequacy_score",
            },
            "analysis": {
                "technical_claims_assessment": "",
                "validation_methodology_assessment": "",
                "roadmap_assessment": "",
                "resource_assessment": "",
                "timeline_assessment": "",
                "technology_readiness_level": "4",
                "risk_assessment": {
                    "technical_risk_score": 0.5,
                    "timeline_risk_score": 0.5,
                    "resource_risk_score": 0.5,
                    "overall_risk_score": 0.5,
                },
                "section_completeness": {
                    "section_1_completeness": 0.5,
                    "section_4_completeness": 0.5,
                    "section_8_completeness": 0.5,
                    "section_8_1_completeness": 0.5,
                    "section_8_2_completeness": 0.5,
                    "section_8_3_completeness": 0.5,
                },
            },
            "criterion_scores": {
                "technical_claims_score": 0.5,
                "validation_methodology_score": 0.5,
                "technology_roadmap_score": 0.5,
                "technical_soundness_score": 0.5,
                "resource_adequacy_score": 0.5,
                "timeline_realism_score": 0.5,
            },
            "technical_claims_assessment": "",
            "methodology_validation": "",
            "methodology_robustness_score": 0.5,
            "technology_roadmap": "",
            "technology_readiness_level": 4,
            "resource_requirements": {},
            "resource_adequacy": {
                "equipment_score": 0.5,
                "personnel_score": 0.5,
                "infrastructure_score": 0.5,
            },
            "timeline_assessment": "unknown",
            "timeline_metrics": {},
            "timeline_details": "",
            "risk_assessment": {
                "technical_risk_score": 0.5,
                "timeline_risk_score": 0.5,
                "resource_risk_score": 0.5,
                "overall_risk_score": 0.5,
            },
            "section_completeness": {
                "section_1_completeness": 0.5,
                "section_4_completeness": 0.5,
                "section_8_completeness": 0.5,
                "section_8_1_completeness": 0.5,
                "section_8_2_completeness": 0.5,
                "section_8_3_completeness": 0.5,
            },
            "strengths": [],
            "weaknesses": [],
            "explanation": f"Error during technical analysis: {str(e)}",
            "confidence": 0.0,
        }
    
    return state

