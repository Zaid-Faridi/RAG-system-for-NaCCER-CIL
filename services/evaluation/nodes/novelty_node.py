"""Novelty evaluation node - section-by-section comparison."""

from typing import Dict, Any, List
import json as json_lib
import re
from services.evaluation.state import EvaluationState
from services.llm.vertex_ai_service import VertexAIService
from services.vectorstore.qdrant_client import QdrantClient
from services.web_search.openai_search import perform_web_search
from config.settings import Settings
from config.thresholds import NOVELTY_THRESHOLD, SIMILARITY_THRESHOLD


# Sections relevant for novelty evaluation
NOVELTY_RELEVANT_SECTIONS = ["1", "4", "5", "6", "7", "8", "8.1", "8.2", "8.3"]


def novelty_node(state: EvaluationState) -> EvaluationState:
    """Novelty analysis node using section-by-section comparison.
    
    Compares specific sections (1, 4, 5, 6, 7, 8, 8.1) across documents
    to determine novelty more accurately.
    """
    try:
        # Initialize services
        qdrant_client = QdrantClient(collection_name="proposals")
        llm_service = VertexAIService()
        # LLM without built-in web search; external search handled via OpenAI search model
        llm = llm_service.get_llm()
        
        proposal_id = state.get("proposal_id", "")
        
        # Get parser output to extract sections
        parser_output = state.get("parser_output", {})
        if not parser_output or "sections" not in parser_output:
            # Try to get from Qdrant
            try:
                from services.vectorstore import QdrantManager
                qdrant_manager = QdrantManager(collection_name="proposals")
                parser_data = qdrant_manager.get_document_metadata(proposal_id)
                if parser_data and parser_data.get("parser_output"):
                    parser_output = parser_data["parser_output"]
                    print(f"DEBUG novelty: Retrieved parser_output from Qdrant for doc_id: {proposal_id}")
            except Exception as e:
                print(f"WARNING: Could not retrieve parser_output: {e}")
        
        # Extract relevant sections from current proposal
        current_sections = {}
        if parser_output and "sections" in parser_output:
            for section in parser_output["sections"]:
                section_id = section.get("section_id", "")
                if section_id in NOVELTY_RELEVANT_SECTIONS:
                    current_sections[section_id] = {
                        "section_id": section_id,
                        "title": section.get("title", ""),
                        "text": section.get("text", ""),
                    }
        
        if not current_sections:
            print(f"WARNING: No relevant sections found for novelty comparison. Falling back to whole document.")
            # Fallback to old method
            return _fallback_novelty_analysis(state, qdrant_client, llm)
        
        print(f"DEBUG novelty: Found {len(current_sections)} relevant sections: {list(current_sections.keys())}")
        
        # Initialize variables before try block to ensure they're always defined
        similar_proposals_sections = {}
        similar_docs_details = []
        similar_doc_ids = []
        max_similarity = 0.0
        weighted_avg_similarity = 0.0
        overall_similarity = 0.0
        database_based_novelty_score = 1.0
        web_search_links: List[Dict[str, str]] = []
        
        # OPTIMIZED APPROACH: Combine sections into one query, find top 11 similar proposals
        # Step 1: Combine current proposal's relevant sections into one search query
        combined_sections_text = "\n\n".join([
            f"Section {sid}: {data['title']}\n{data['text']}"
            for sid, data in sorted(current_sections.items())
            if len(data.get("text", "")) >= 50  # Skip too short sections
        ])
        
        # Extract project title and a short description (prefer problem/justification sections)
        project_title = ""
        if "1" in current_sections:
            project_title = (current_sections["1"].get("text") or "").strip() or (current_sections["1"].get("title") or "").strip()
        
        description_candidates = ["4", "5", "6", "7", "8"]
        project_description = ""
        for sid in description_candidates:
            section = current_sections.get(sid, {})
            text_val = (section.get("text") or "").strip()
            if text_val and len(text_val) > 80:  # pick a reasonably descriptive section
                project_description = text_val
                break
        if not project_description:
            # Fallback: use the combined text (truncated) as a description
            project_description = combined_sections_text[:1000]
        
        if not combined_sections_text or len(combined_sections_text) < 100:
            print(f"WARNING: Combined sections text too short. Falling back to old method.")
            return _fallback_novelty_analysis(state, qdrant_client, llm)
        
        print(f"DEBUG novelty: Combined sections into search query ({len(combined_sections_text)} chars)")
        
        # Step 2: External web search using OpenAI search model (mandatory source)
        try:
            web_search_links = perform_web_search(
                combined_sections_text,
                max_results=5,
                project_title=project_title,
                project_description=project_description,
            )
            
            # Ensure each link has a short relevance line pointing to the current proposal
            short_title = (project_title or "").strip()
            for link in web_search_links:
                why_text = (link.get("why_relevant") or "").strip()
                if not why_text and short_title:
                    link["why_relevant"] = f"Useful for '{short_title}' proposal."
                elif short_title and short_title.lower() not in why_text.lower():
                    link["why_relevant"] = f"{why_text} | Relevance to '{short_title}'."
            
            if not web_search_links:
                print("WARNING: OpenAI web search returned no links.")
            elif len(web_search_links) < 5:
                print(f"WARNING: OpenAI web search returned {len(web_search_links)} links (<5).")
            else:
                print(f"DEBUG novelty: OpenAI web search returned {len(web_search_links)} links.")
        except Exception as e:
            print(f"ERROR: OpenAI web search failed: {e}")
            web_search_links = []
        
        # Step 3: Search for top 11 similar proposals (using combined sections as query)
        try:
            from qdrant_client import QdrantClient as NativeQdrantClient
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            
            native_client = NativeQdrantClient(
                url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
                api_key=Settings.QDRANT_API_KEY,
            )
            
            # Get embeddings model for query vector generation
            from services.vectorstore import QdrantManager
            qdrant_manager = QdrantManager(collection_name="proposals")
            embeddings_model = qdrant_manager.embeddings
            
            # Generate embedding for combined sections
            search_text = combined_sections_text[:10000]  # Use up to 10000 chars
            query_vector = embeddings_model.embed_query(search_text)
            
            # Search across ALL sections (no section_id filter) to find similar proposals
            # We search sections but aggregate by doc_id to find top 11 proposals
            search_filter = Filter(
                must=[
                    FieldCondition(key="metadata.is_section", match=MatchValue(value=True)),
                ],
                must_not=[
                    FieldCondition(key="metadata.doc_id", match=MatchValue(value=proposal_id)),
                ]
            )
            
            # Search - get more results to ensure we have top 11 unique proposals
            print(f"DEBUG novelty: Searching for top 11 similar proposals...")
            
            # Use query_points() method (confirmed to work with qdrant-client>=1.7.0)
            # This is the correct method for vector similarity search
            search_response = native_client.query_points(
                collection_name="proposals",
                query=query_vector,
                query_filter=search_filter,
                limit=50,  # Get more results to find top 11 unique proposals
                with_payload=True,
                with_vectors=False,
            )
            
            # query_points returns QueryResponse with .points attribute containing list of ScoredPoint objects
            results_list = search_response.points if hasattr(search_response, 'points') else search_response
            print(f"DEBUG novelty: query_points() returned {len(results_list) if results_list else 0} results")
            
            # Step 3: Extract top 11 unique proposals (deduplicate by doc_id)
            proposals_by_doc_id = {}  # {doc_id: {best_similarity, file_name, section_results}}
            
            # Ensure results_list is a list (query_points returns a list of ScoredPoint objects)
            if not isinstance(results_list, list):
                results_list = list(results_list) if results_list else []
            
            for result in results_list:
                payload = result.payload or {}
                metadata = payload.get("metadata", {})
                doc_id = metadata.get("doc_id", "") or payload.get("doc_id", "")
                
                if not doc_id or doc_id == proposal_id:
                    continue
                
                similarity = max(0.0, result.score)
                file_name = metadata.get("file_name", "Unknown") or payload.get("file_name", "Unknown")
                
                # Track best similarity per proposal
                if doc_id not in proposals_by_doc_id:
                    proposals_by_doc_id[doc_id] = {
                        "doc_id": doc_id,
                        "best_similarity": similarity,
                        "file_name": file_name,
                    }
                else:
                    # Keep track of best similarity across all sections from this proposal
                    if similarity > proposals_by_doc_id[doc_id]["best_similarity"]:
                        proposals_by_doc_id[doc_id]["best_similarity"] = similarity
            
            # Sort by similarity and get top 11
            top_proposals = sorted(
                proposals_by_doc_id.values(),
                key=lambda x: x["best_similarity"],
                reverse=True
            )[:11]
            
            top_11_doc_ids = [p["doc_id"] for p in top_proposals]
            print(f"DEBUG novelty: Found {len(top_11_doc_ids)} unique similar proposals")
            
            if not top_11_doc_ids:
                print(f"DEBUG novelty: No similar proposals found")
            else:
                max_similarity = top_proposals[0]["best_similarity"]
                weighted_avg_similarity = sum(p["best_similarity"] for p in top_proposals) / len(top_proposals)
                overall_similarity = max_similarity
                similar_doc_ids = top_11_doc_ids
                
                # Step 4: Retrieve ONLY relevant sections from top 11 proposals
                print(f"DEBUG novelty: Retrieving relevant sections from top {len(top_11_doc_ids)} proposals...")
                similar_proposals_sections = {}
                
                for proposal in top_proposals:
                    doc_id = proposal["doc_id"]
                    
                    # Retrieve parser output for this proposal
                    parser_output = qdrant_manager.get_parser_output(doc_id)
                    
                    if parser_output and "sections" in parser_output:
                        # Extract only relevant sections
                        relevant_sections = {}
                        for section in parser_output["sections"]:
                            section_id = section.get("section_id", "")
                            if section_id in NOVELTY_RELEVANT_SECTIONS:
                                relevant_sections[section_id] = {
                                    "section_id": section_id,
                                    "title": section.get("title", ""),
                                    "text": section.get("text", ""),
                                }
                        
                        if relevant_sections:
                            similar_proposals_sections[doc_id] = {
                                "doc_id": doc_id,
                                "file_name": proposal["file_name"],
                                "similarity": proposal["best_similarity"],
                                "sections": relevant_sections,
                            }
                    else:
                        print(f"DEBUG novelty: Could not retrieve parser output for doc_id: {doc_id}")
                
                # Build similar_docs_details for backward compatibility
                similar_docs_details = []
                for doc_id, proposal_data in similar_proposals_sections.items():
                    sections_matched = list(proposal_data["sections"].keys())
                    similar_docs_details.append({
                        "doc_id": doc_id,
                        "similarity": proposal_data["similarity"],
                        "similarity_percent": proposal_data["similarity"] * 100,
                        "file_name": proposal_data["file_name"],
                        "sections_matched": sections_matched,
                        "section_comparisons": [
                            {
                                "section_id": sid,
                                "similarity": proposal_data["similarity"],  # Use proposal-level similarity
                                "section_text_preview": proposal_data["sections"][sid]["text"][:500],
                            }
                            for sid in sections_matched
                        ],
                    })
                
                # Sort by similarity
                similar_docs_details.sort(key=lambda x: x["similarity"], reverse=True)
            
            database_based_novelty_score = 1.0 - overall_similarity
            print(f"DEBUG novelty: max_similarity={max_similarity:.3f}, overall={overall_similarity:.3f}")
            print(f"DEBUG novelty: Retrieved sections from {len(similar_proposals_sections)} proposals")
            
        except Exception as e:
            print(f"ERROR in novelty search: {e}")
            import traceback
            traceback.print_exc()
            # Variables are already initialized, so we can continue with empty results
            print(f"WARNING: Continuing with empty similarity results due to error")
        
        # Always use LLM for deep content comparison
        # High semantic similarity alone doesn't mean duplicate - could be same topic (e.g., all MOC proposals)
        # LLM will compare actual content, methodology, objectives to determine true novelty
        
        # Build comprehensive context for LLM - include relevant sections from top 11 proposals
        # Compute multi-dimensional similarity metrics for robust novelty assessment
        similar_proposals_context = ""
        section_text_similarities = {}  # Track text-level similarity per section
        aspect_comparisons = {}  # Track similarity by aspect (problem, approach, methodology, outcomes)
        
        # Define key aspects to compare for R&D proposals
        aspect_sections = {
            "problem_statement": ["1", "4"],  # Title and problem statement
            "objectives": ["5"],  # Objectives
            "methodology": ["8", "8.1", "8.2"],  # Work plan and methodology
            "expected_outcomes": ["7"],  # Expected outcomes/impact
        }
        
        for i, (doc_id, proposal_data) in enumerate(similar_proposals_sections.items(), 1):
            similar_proposals_context += f"\n\n=== Similar Proposal {i}/{len(similar_proposals_sections)} (Overall Similarity: {proposal_data['similarity']:.2%}) ===\n"
            similar_proposals_context += f"Document ID: {doc_id[:16]}...\n"
            similar_proposals_context += f"File: {proposal_data['file_name']}\n"
            
            # Compute aspect-level similarities for structured comparison
            aspect_similarities = {}
            for aspect_name, section_ids in aspect_sections.items():
                aspect_texts_current = []
                aspect_texts_similar = []
                
                for section_id in section_ids:
                    if section_id in current_sections:
                        aspect_texts_current.append(current_sections[section_id].get("text", ""))
                    if section_id in proposal_data.get("sections", {}):
                        aspect_texts_similar.append(proposal_data["sections"][section_id].get("text", ""))
                
                if aspect_texts_current and aspect_texts_similar:
                    current_combined = " ".join(aspect_texts_current).lower()
                    similar_combined = " ".join(aspect_texts_similar).lower()
                    
                    # Compute Jaccard similarity for this aspect
                    current_words = set(current_combined.split())
                    similar_words = set(similar_combined.split())
                    if current_words or similar_words:
                        word_overlap = len(current_words & similar_words)
                        word_union = len(current_words | similar_words)
                        aspect_sim = word_overlap / word_union if word_union > 0 else 0.0
                        aspect_similarities[aspect_name] = aspect_sim
            
            # Store aspect similarities for this proposal
            if aspect_similarities:
                for aspect, sim in aspect_similarities.items():
                    if aspect not in aspect_comparisons:
                        aspect_comparisons[aspect] = []
                    aspect_comparisons[aspect].append({
                        "doc_id": doc_id,
                        "similarity": sim,
                        "file_name": proposal_data['file_name']
                    })
            
            # Compute text-level similarity for each section
            for section_id in sorted(proposal_data["sections"].keys()):
                section = proposal_data["sections"][section_id]
                current_section_text = current_sections.get(section_id, {}).get("text", "")
                similar_section_text = section.get("text", "")
                
                if current_section_text and similar_section_text:
                    # Normalize texts
                    current_normalized = " ".join(current_section_text.lower().split())
                    similar_normalized = " ".join(similar_section_text.lower().split())
                    
                    # Compute Jaccard similarity on words
                    current_words = set(current_normalized.split())
                    similar_words = set(similar_normalized.split())
                    if current_words or similar_words:
                        word_overlap = len(current_words & similar_words)
                        word_union = len(current_words | similar_words)
                        text_similarity = word_overlap / word_union if word_union > 0 else 0.0
                        
                        if section_id not in section_text_similarities:
                            section_text_similarities[section_id] = []
                        section_text_similarities[section_id].append({
                            "doc_id": doc_id,
                            "text_similarity": text_similarity,
                            "file_name": proposal_data['file_name']
                        })
                
                similar_proposals_context += f"\nSection {section_id}: {section['title']}\n"
                similar_proposals_context += f"{section['text'][:1500]}...\n"
            
            # Add aspect similarity summary for this proposal
            if aspect_similarities:
                similar_proposals_context += f"\n--- Aspect Similarities for this proposal ---\n"
                for aspect, sim in aspect_similarities.items():
                    aspect_label = aspect.replace("_", " ").title()
                    similar_proposals_context += f"{aspect_label}: {sim:.1%}\n"
        
        # Build comprehensive summary of similarities
        similarity_analysis_summary = ""
        
        # Section-level text similarity
        if section_text_similarities:
            similarity_analysis_summary += "\n\nSECTION-LEVEL TEXT SIMILARITY ANALYSIS:\n"
            similarity_analysis_summary += "Word-level overlap between sections (higher = more similar content):\n"
            for section_id, similarities in section_text_similarities.items():
                max_text_sim = max(s["text_similarity"] for s in similarities)
                avg_text_sim = sum(s["text_similarity"] for s in similarities) / len(similarities)
                similarity_analysis_summary += f"- Section {section_id}: Max = {max_text_sim:.1%}, Avg = {avg_text_sim:.1%}\n"
                if max_text_sim > 0.90:
                    matching_docs = [s for s in similarities if s["text_similarity"] > 0.90]
                    similarity_analysis_summary += f"  ⚠️ HIGH SIMILARITY: Section {section_id} has >90% text overlap with {len(matching_docs)} document(s)\n"
        
        # Aspect-level similarity (more important for R&D novelty)
        if aspect_comparisons:
            similarity_analysis_summary += "\n\nASPECT-LEVEL SIMILARITY ANALYSIS (Critical for R&D Novelty):\n"
            similarity_analysis_summary += "This shows how similar the proposals are in key R&D aspects:\n"
            for aspect, similarities in aspect_comparisons.items():
                aspect_label = aspect.replace("_", " ").title()
                max_aspect_sim = max(s["similarity"] for s in similarities)
                avg_aspect_sim = sum(s["similarity"] for s in similarities) / len(similarities)
                similarity_analysis_summary += f"- {aspect_label}: Max = {max_aspect_sim:.1%}, Avg = {avg_aspect_sim:.1%}\n"
                
                # Critical warnings for high aspect similarity
                if max_aspect_sim > 0.85:
                    matching_docs = [s for s in similarities if s["similarity"] > 0.85]
                    similarity_analysis_summary += f"  ⚠️ VERY HIGH {aspect_label.upper()} SIMILARITY: {max_aspect_sim:.1%} with {len(matching_docs)} document(s)\n"
                    if aspect == "problem_statement" and max_aspect_sim > 0.85:
                        similarity_analysis_summary += f"  ❌ CRITICAL: Same problem being solved - likely NOT NOVEL\n"
                    elif aspect == "methodology" and max_aspect_sim > 0.85:
                        similarity_analysis_summary += f"  ❌ CRITICAL: Same approach/methodology - likely NOT NOVEL\n"
        
        # Overall novelty risk assessment
        if aspect_comparisons:
            high_similarity_aspects = []
            for aspect, similarities in aspect_comparisons.items():
                max_sim = max(s["similarity"] for s in similarities)
                if max_sim > 0.85:
                    high_similarity_aspects.append((aspect.replace("_", " ").title(), max_sim))
            
            if high_similarity_aspects:
                similarity_analysis_summary += f"\n⚠️ NOVELTY RISK ASSESSMENT:\n"
                similarity_analysis_summary += f"The current proposal shows HIGH similarity (>85%) in these critical aspects:\n"
                for aspect_name, sim in high_similarity_aspects:
                    similarity_analysis_summary += f"  - {aspect_name}: {sim:.1%}\n"
                similarity_analysis_summary += f"This suggests the proposal may NOT be novel if these aspects are the same.\n"
        
        text_similarity_summary = similarity_analysis_summary
        
        # Initialize LLM variables
        llm_score = None
        llm_is_novel = None
        llm_is_duplicate = None
        llm_confidence = None
        llm_reasoning = ""
        llm_key_differences = []
        llm_usps = []
        llm_national_importance = ""
        llm_content = ""
        
        # Prepare web search context from OpenAI search results
        web_search_model = Settings.OPENAI_SEARCH_MODEL
        web_search_section = (
            f"\nWEB SEARCH RESULTS (OpenAI search model: {web_search_model}):\n"
        )
        
        # Build a brief 3-line overview of the search results to explain theme vs proposal
        def _summarize_web_search(links: List[Dict[str, str]]) -> str:
            if not links:
                return "No web search results available."
            titles = [l.get("title") or "" for l in links if l.get("title")]
            sample_titles = ", ".join(titles[:3])
            rel_focus = "Links focus on related projects/risks and operational practices."
            if project_title:
                rel_focus = f"Links relate to '{project_title}' domain or similar problems."
            differentiation = "Use them to compare approaches, risks, and overlaps with the current proposal."
            return f"{rel_focus}\nExamples: {sample_titles}\n{differentiation}"
        
        web_search_summary = _summarize_web_search(web_search_links)
        web_search_section += f"{web_search_summary}\n"
        
        if web_search_links:
            web_search_section += "\n".join([
                # Show short contextual line with the link next to it
                f"- {link.get('why_relevant', link.get('title') or '').strip()} | {link.get('url')}"
                for link in web_search_links
            ])
            if len(web_search_links) < 5:
                web_search_section += f"\nNOTE: Only {len(web_search_links)} links were returned by the OpenAI search model (minimum expected: 5)."
        else:
            web_search_section += "No links returned from the OpenAI search model."
        
        # Prepare a user-friendly summary of top web links (top 3 with 3-line match notes)
        web_links_summary = []
        if web_search_links:
            try:
                summary_prompt = f"""You are helping an evaluator. Given the project title/description and the list of web links, pick the top 3 most relevant links. For each, return JSON with: url, title (<=80 chars), why_relevant (one line), match_summary (exactly 3 bullet lines describing how it relates to the proposal).

Project title: {project_title or "N/A"}
Project description: {(project_description or "").strip()[:1200]}

Links:
{json_lib.dumps(web_search_links, ensure_ascii=False)}

Return JSON as:
[
  {{"url": "...", "title": "...", "why_relevant": "...", "match_summary": ["line1","line2","line3"]}},
  ...
] (max 3 items)"""
                summary_response = llm.invoke(summary_prompt)
                summary_text = summary_response.content if hasattr(summary_response, "content") else str(summary_response)
                summary_match = re.search(r'\[.*\]', summary_text, re.DOTALL)
                if summary_match:
                    parsed = json_lib.loads(summary_match.group())
                    if isinstance(parsed, list):
                        # Validate shape and limit to 3
                        cleaned = []
                        for item in parsed[:3]:
                            if not isinstance(item, dict):
                                continue
                            url = item.get("url")
                            if not url:
                                continue
                            cleaned.append({
                                "url": url,
                                "title": item.get("title", "")[:200],
                                "why_relevant": item.get("why_relevant", "")[:500],
                                "match_summary": item.get("match_summary", [])[:3],
                            })
                        web_links_summary = cleaned[:3]
                if not web_links_summary:
                    # Fallback: take first three links with simple summary
                    web_links_summary = [{
                        "url": link.get("url"),
                        "title": link.get("title", "")[:200],
                        "why_relevant": link.get("why_relevant", "")[:500],
                        "match_summary": [
                            "Relevant to project domain",
                            "Appears in initial web search results",
                            "Review for overlap with proposal goals",
                        ],
                    } for link in web_search_links[:3] if link.get("url")]
            except Exception as e:
                print(f"WARNING: Failed to summarize web links: {e}")
                # Safe fallback
                web_links_summary = [{
                    "url": link.get("url"),
                    "title": link.get("title", "")[:200],
                    "why_relevant": link.get("why_relevant", "")[:500],
                    "match_summary": [
                        "Relevant to project domain",
                        "Appears in initial web search results",
                        "Review for overlap with proposal goals",
                    ],
                } for link in web_search_links[:3] if link.get("url")]
        
        # Always call LLM for deep content analysis using provided web search results
        prompt = f"""You are an expert evaluator for S&T-FIRST R&D proposals. Analyze the novelty of this proposal.

External web search has ALREADY been performed using the OpenAI model {web_search_model}. Use ONLY the provided web search results below; do NOT run additional web searches. If fewer than 5 links are provided, use whatever is available and mention the shortfall in your reasoning.

MANDATORY: In the output JSON field "web_search_links", include the provided links (deduplicate if needed). The format is a list of objects: {{ "url": "<url>", "title": "<one-line description/title>", "why_relevant": "<one-line explanation>" }}. Keep to the top 5 links only.

DATABASE MATCHING METRICS (for reference only):
- Overall Similarity: {overall_similarity:.2%}
- Max Similarity Found: {max_similarity:.2%}
- Similar Proposals Found: {len(similar_doc_ids)}
- Sections Analyzed: {', '.join(sorted(current_sections.keys()))}

PROPOSAL ID: {proposal_id[:8]}...

RELEVANT SECTIONS FROM CURRENT PROPOSAL:
{chr(10).join([f"Section {sid}: {data['title']}{chr(10)}{data['text'][:1500]}..." for sid, data in sorted(current_sections.items())])}

TOP {len(similar_proposals_sections)} MOST SIMILAR PROPOSALS (Relevant Sections Only):
{similar_proposals_context if similar_proposals_context else "No similar proposals found in database."}

{text_similarity_summary if text_similarity_summary else ""}

{web_search_section}

CRITICAL: Evaluate according to S&T-FIRST Novelty criteria:

1. **USP(s) of the technology** - What are the unique selling points compared to similar proposals?
2. **National importance** - Does this have significance for India's development? (Check Section 6)
3. **Key differences from similar proposals** - Based on the section comparisons above, how is this proposal different?
4. **Novelty assessment** - Is this proposal truly novel or a duplicate?

CRITICAL: R&D PROPOSAL NOVELTY ASSESSMENT - IDEA-LEVEL COMPARISON

For an R&D proposal to be NOVEL, it must introduce a UNIQUE RESEARCH IDEA that is SUBSTANTIALLY DIFFERENT from existing proposals in the database.

**NOVELTY = UNIQUE RESEARCH CONTRIBUTION**

**A proposal is NOT NOVEL (mark as duplicate) if ANY of these are TRUE:**

1. **Same Problem Statement (Problem Similarity >85%):**
   - Both proposals address the EXACT SAME research problem or gap
   - Both identify the same issue/challenge in the same domain
   - Both target the same research question
   - Example: Both about "improving coking coal quality assessment" → NOT NOVEL

2. **Same Research Objectives (Objectives Similarity >85%):**
   - Both have the same research goals/aims
   - Both seek to achieve the same outcomes
   - Both target the same deliverables
   - Example: Both aim to "develop quality index for coal" → NOT NOVEL

3. **Same Methodology/Approach (Methodology Similarity >85%):**
   - Both use the SAME research methodology or approach
   - Both follow the same experimental/analytical path
   - Both use the same techniques/tools/methods
   - Example: Both use "active component analysis via petrography" → NOT NOVEL

4. **Same Expected Outcomes (Outcomes Similarity >85%):**
   - Both expect to deliver the same type of results
   - Both target the same impact/application
   - Both have the same innovation angle

**A proposal IS NOVEL only if it has SUBSTANTIAL DIFFERENCES in:**
- The RESEARCH PROBLEM being addressed (different gap/issue)
- AND/OR the RESEARCH APPROACH/METHODOLOGY (different way to solve it)
- AND/OR the INNOVATION ANGLE (different contribution/outcome)

**Key Principle for R&D Proposals:**
Novelty is about UNIQUE RESEARCH CONTRIBUTION, not just different wording or minor variations.

If two proposals:
- Solve the SAME problem
- Use the SAME approach
- Target the SAME outcomes
- Have the SAME core research idea

Then they are NOT NOVEL, regardless of wording differences.

**Use the Aspect Similarity Analysis above to guide your assessment:**
- If Problem Statement similarity >85%: Check if it's the same problem
- If Methodology similarity >85%: Check if it's the same approach
- If Objectives similarity >85%: Check if goals are the same
- If Expected Outcomes similarity >85%: Check if outcomes are the same

**If MULTIPLE aspects show >85% similarity, the proposal is likely NOT NOVEL.**

**Examples:**
- ❌ NOT NOVEL: 
  - Proposal A: "Develop ACQI index using petrography for coking coal quality"
  - Proposal B: "Create Active Component Quality Index via petrographic analysis for coal"
  - Reason: Same problem (coal quality), same approach (petrography), same outcome (quality index)

- ❌ NOT NOVEL:
  - Proposal A: "Use ML to predict coal quality"
  - Proposal B: "Apply machine learning for coal quality prediction"
  - Reason: Same problem, same approach, same outcome

- ✅ NOVEL:
  - Proposal A: "Develop quality index for coking coal using petrography"
  - Proposal B: "Improve safety in coal mining using IoT sensors"
  - Reason: Different problems (quality vs safety), different approaches

- ✅ NOVEL:
  - Proposal A: "Use ML for coal quality prediction"
  - Proposal B: "Use traditional chemical analysis for coal quality"
  - Reason: Same problem, but DIFFERENT approaches (ML vs traditional)

**Assessment Guidelines:**
1. Check the Aspect Similarity scores - if any critical aspect (problem, methodology) is >85%, investigate carefully
2. Compare the CORE RESEARCH IDEA, not just the wording
3. Look for SUBSTANTIAL differences, not minor variations
4. If the proposal solves the same problem with the same approach, it's NOT NOVEL
5. Consider the overall research contribution - is it truly unique or just a variation?

**Your task:** Analyze the current proposal against the similar proposals above. Determine if the CURRENT PROPOSAL introduces a UNIQUE RESEARCH IDEA that is SUBSTANTIALLY DIFFERENT from existing proposals.

Return a JSON object with this EXACT structure:
{{
    "novelty_score": <float between 0.0 and 1.0, where 1.0 = completely novel, 0.0 = exact duplicate>,
    "is_novel": <true or false>,
    "is_duplicate": <true or false>,
    "confidence": <float between 0.0 and 1.0>,
    "reasoning": "<detailed explanation covering USPs, national importance, key differences from similar proposals, and final novelty assessment>",
    "key_differences": [
        "<difference 1>",
        "<difference 2>",
        ...
    ],
    "usps": [
        "<USP 1>",
        "<USP 2>",
        ...
    ],
    "national_importance": "<assessment of national importance>",
    "web_search_links": [
        {{ "url": "<url>", "title": "<one-line description>", "why_relevant": "<one-line why relevant (what the proposal/link is about + relation to current proposal)>" }},
        {{ "url": "<url>", "title": "<one-line description>", "why_relevant": "<one-line why relevant>" }},
        ... (minimum 5 links required; include provided links and note if fewer are available; keep only top 5)
    ]
}}

Provide ONLY valid JSON. Do not include any text before or after the JSON object."""

        response = llm.invoke(prompt)
        llm_content = response.content if hasattr(response, "content") else str(response)
        
        # Web search is performed externally via OpenAI search model
        grounding_citations = []
        web_search_used = bool(web_search_links)
        
        # Parse LLM JSON response
        llm_score = None
        llm_is_novel = None
        llm_is_duplicate = None
        llm_confidence = None
        llm_reasoning = ""
        llm_key_differences = []
        llm_usps = []
        llm_national_importance = ""
        
        # Try to extract JSON from response
        json_match = re.search(r'\{.*\}', llm_content, re.DOTALL)
        if json_match:
            try:
                llm_result = json_lib.loads(json_match.group())
                llm_score = llm_result.get("novelty_score")
                llm_is_novel = llm_result.get("is_novel")
                llm_is_duplicate = llm_result.get("is_duplicate")
                llm_confidence = llm_result.get("confidence", 0.8)
                llm_reasoning = llm_result.get("reasoning", "")
                llm_key_differences = llm_result.get("key_differences", [])
                llm_usps = llm_result.get("usps", [])
                llm_national_importance = llm_result.get("national_importance", "")
                # Collect links the LLM returned explicitly
                llm_links = llm_result.get("web_search_links", [])
                if isinstance(llm_links, list):
                    for link in llm_links:
                        if not isinstance(link, dict):
                            continue
                        url = link.get("url") or link.get("link")
                        title = link.get("title") or ""
                        why = link.get("why_relevant") or link.get("summary") or ""
                        if url:
                            web_search_links.append({
                                "url": url,
                                "title": title,
                                "why_relevant": why,
                            })
            except json_lib.JSONDecodeError as e:
                print(f"WARNING: Failed to parse LLM JSON response: {e}")
                print(f"LLM response: {llm_content[:500]}...")
        
        # If LLM didn't provide valid JSON, use fallback but still extract reasoning
        if llm_score is None:
            print(f"WARNING: LLM did not return valid JSON. Using database metrics as fallback.")
            llm_reasoning = llm_content  # Use full response as explanation
            llm_score = database_based_novelty_score  # Fallback to database score
            llm_is_novel = database_based_novelty_score > NOVELTY_THRESHOLD
            llm_is_duplicate = overall_similarity > SIMILARITY_THRESHOLD
            llm_confidence = 0.6  # Lower confidence if LLM parsing failed
        
        # Ensure LLM score is valid
        if llm_score is None or not isinstance(llm_score, (int, float)):
            llm_score = database_based_novelty_score  # Fallback to database score
        
        # Deduplicate links and limit to top 5
        deduped_links = []
        seen_urls = set()
        for link in web_search_links:
            url = link.get("url")
            if url and url not in seen_urls:
                seen_urls.add(url)
                deduped_links.append(link)
        
        web_search_links = deduped_links[:5]
        
        # Web search is expected to provide at least 5 links; log if short
        if len(web_search_links) < 5:
            print(f"WARNING: Only {len(web_search_links)} web search links available from OpenAI search (expected >=5).")
        
        llm_score = max(0.0, min(1.0, float(llm_score)))  # Clamp between 0 and 1
        
        # Trust LLM's deep content analysis - no overrides based on similarity alone
        # High similarity can occur for same-topic proposals (e.g., all MOC coal proposals)
        # LLM has analyzed the actual content differences to make the final decision
        
        # Use LLM's assessment as final decision
        is_novel = llm_is_novel if llm_is_novel is not None else (llm_score > NOVELTY_THRESHOLD)
        is_duplicate = llm_is_duplicate if llm_is_duplicate is not None else (llm_score < 0.3)
        
        # Build explanation from LLM reasoning
        explanation_parts = []
        if llm_reasoning:
            explanation_parts.append(llm_reasoning)
        elif llm_content:
            explanation_parts.append(llm_content)
        else:
            explanation_parts.append("Novelty analysis completed based on section-by-section comparison.")
        
        # Add database metrics summary for transparency
        explanation_parts.append(f"\n\n[DATABASE MATCHING METRICS - For Reference Only]\n")
        explanation_parts.append(f"- Overall Similarity: {overall_similarity:.2%}")
        explanation_parts.append(f"- Max Similarity: {max_similarity:.2%}")
        explanation_parts.append(f"- Similar Documents Found: {len(similar_doc_ids)}")
        explanation_parts.append(f"- Sections Compared: {', '.join(sorted(current_sections.keys()))}")
        if overall_similarity > SIMILARITY_THRESHOLD:
            explanation_parts.append(f"\n⚠️ Note: High database similarity ({overall_similarity:.2%}) was detected, but LLM analysis determined the final novelty assessment based on actual content differences.")
        
        explanation = "\n".join(explanation_parts)
        
        print(f"Novelty analysis:")
        print(f"  - Database Metrics: overall_similarity={overall_similarity:.3f}, max_similarity={max_similarity:.3f}")
        print(f"  - LLM Score: {llm_score:.3f}, is_novel={is_novel}, is_duplicate={is_duplicate}")
        print(f"  - Found {len(similar_doc_ids)} similar proposals")
        
        # Build decision data with clear separation of database metrics vs LLM decision
        # Include aspect-level comparisons for robust novelty assessment
        aspect_metrics = {}
        if aspect_comparisons:
            for aspect, similarities in aspect_comparisons.items():
                max_sim = max(s["similarity"] for s in similarities) if similarities else 0.0
                avg_sim = sum(s["similarity"] for s in similarities) / len(similarities) if similarities else 0.0
                aspect_metrics[aspect] = {
                    "max_similarity": max_sim,
                    "avg_similarity": avg_sim,
                    "high_similarity_count": len([s for s in similarities if s["similarity"] > 0.85]),
                    "critical": max_sim > 0.85,  # Flag if this aspect shows high similarity
                }
        
        # Extract web search analysis from LLM response
        web_search_analysis = {
            "source_model": Settings.OPENAI_SEARCH_MODEL,
            "grounding_used": web_search_used,
            "citations_found": len(grounding_citations),
            "citations": grounding_citations,
            "links_found": len(web_search_links),
            "top_links": web_search_links,
        }
        
        # Try to extract web novelty assessment from LLM reasoning
        web_novelty_mentioned = False
        web_similarity_mentioned = False
        if llm_reasoning:
            reasoning_lower = llm_reasoning.lower()
            if "web" in reasoning_lower or "internet" in reasoning_lower or "online" in reasoning_lower or "search" in reasoning_lower:
                web_novelty_mentioned = True
            if "similar research found" in reasoning_lower or "existing work" in reasoning_lower or "found similar" in reasoning_lower:
                web_similarity_mentioned = True
        
        decision_data = {
            "comparison_method": "top_11_proposals_with_aspect_analysis_and_web_search",
            "sections_compared": list(current_sections.keys()),
            "database_metrics": {
                "max_similarity": max_similarity,
                "weighted_avg_similarity": weighted_avg_similarity,
                "overall_similarity": overall_similarity,
                "similar_docs_count": len(similar_doc_ids),
                "similar_doc_ids": similar_doc_ids,
                "top_proposals_count": len(similar_proposals_sections) if similar_proposals_sections else 0,
            },
            "aspect_metrics": aspect_metrics,  # R&D-specific aspect comparisons
            "web_search_analysis": web_search_analysis,  # Web search results
            "llm_analysis": {
                "novelty_score": llm_score,
                "is_novel": is_novel,
                "is_duplicate": is_duplicate,
                "confidence": llm_confidence,
                "key_differences": llm_key_differences,
                "usps": llm_usps,
                "national_importance": llm_national_importance,
                "web_search_mentioned": web_novelty_mentioned,
                "web_similarity_detected": web_similarity_mentioned,
            },
            "similar_docs_details": similar_docs_details,
            "web_search_links": web_search_links,
            "web_links_summary": web_links_summary,
        }
        
        # Store results - USE LLM SCORE AND DECISION AS FINAL
        state["novelty_result"] = {
            "novelty_score": llm_score,  # LLM score is final
            "max_similarity": max_similarity,  # Keep database metric for reference
            "similar_doc_ids": similar_doc_ids,
            "similar_docs_details": similar_docs_details,
            "is_novel": is_novel,  # LLM decision is final
            "is_duplicate": is_duplicate,  # LLM decision is final
            "explanation": explanation,
            "confidence": llm_confidence,  # LLM confidence
            "score": llm_score,  # Final score from LLM
            "decision_data": decision_data,
            "llm_raw_response": llm_content,  # Store full LLM response
            "web_search_analysis": web_search_analysis,  # Web search results and citations
            "web_search_links": web_search_links,
            "web_links_summary": web_links_summary,
            "database_metrics": {  # Store database metrics separately
                "max_similarity": max_similarity,
                "weighted_avg_similarity": weighted_avg_similarity,
                "overall_similarity": overall_similarity,
                "similar_docs_count": len(similar_doc_ids),
            },
        }
        
    except Exception as e:
        print(f"ERROR in novelty_node: {e}")
        import traceback
        traceback.print_exc()
        # Fallback to old method on error
        state["novelty_result"] = {
            "novelty_score": 0.5,
            "max_similarity": 0.0,
            "similar_doc_ids": [],
            "is_novel": True,
            "is_duplicate": False,
            "explanation": f"Error during novelty analysis: {str(e)}",
            "confidence": 0.0,
            "score": 0.5,
            "decision_data": {"error": str(e)},
            "llm_raw_response": "",
            "web_search_links": [],  # Always include, even if empty
        }
    
    return state


def _fallback_novelty_analysis(state: EvaluationState, qdrant_client: QdrantClient, llm) -> EvaluationState:
    """Fallback method using whole document comparison (old approach)."""
    # This is a simplified version - you can implement the old logic here if needed
    proposal_text = state.get("proposal_text", "")
    
    state["novelty_result"] = {
        "novelty_score": 0.5,
        "max_similarity": 0.0,
        "similar_doc_ids": [],
        "similar_docs_details": [],
        "is_novel": True,
        "is_duplicate": False,
        "explanation": "Could not perform section-by-section comparison. No parser output available.",
        "confidence": 0.3,
        "score": 0.5,
        "decision_data": {"method": "fallback", "reason": "no_parser_output"},
        "llm_raw_response": "",
        "web_search_links": [],  # Always include, even if empty
    }
    
    return state
