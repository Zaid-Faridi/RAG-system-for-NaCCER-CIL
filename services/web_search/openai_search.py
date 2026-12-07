"""Utility for performing web search via OpenAI search model."""

from typing import Dict, List, Optional
import json
import re

from openai import OpenAI

from config.settings import Settings


_openai_client: Optional[OpenAI] = None


def _get_client() -> OpenAI:
    """Return a cached OpenAI client."""
    global _openai_client
    if _openai_client is None:
        if not Settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not configured.")
        _openai_client = OpenAI(api_key=Settings.OPENAI_API_KEY)
    return _openai_client


def _extract_text(response) -> str:
    """Best-effort extraction of text content from an OpenAI response object."""
    if hasattr(response, "output_text") and response.output_text:
        return response.output_text
    
    parts: List[str] = []
    if hasattr(response, "output") and response.output:
        for item in response.output:
            content = getattr(item, "content", None)
            if not content:
                continue
            for fragment in content:
                text = getattr(fragment, "text", None)
                if text:
                    parts.append(text)
    if parts:
        return "\n".join(parts)
    
    # Fallback to string conversion
    return str(response)


def perform_web_search(
    query: str,
    max_results: int = 10,
    project_title: str = "",
    project_description: str = "",
) -> List[Dict[str, str]]:
    """Run web search using the OpenAI search-preview model.
    
    Args:
        query: Search query text (e.g., combined sections or summary).
        max_results: Maximum number of links to return.
        project_title: Title of the project/proposal to target the search.
        project_description: Short description/abstract of the proposal.
        
    Returns:
        List of dicts with url, title, why_relevant.
    """
    if not query:
        return []
    
    if not Settings.OPENAI_API_KEY:
        print("WARNING: OPENAI_API_KEY missing; skipping web search.")
        return []
    
    client = _get_client()
    
    search_prompt = (
        "You are a web research assistant. Find relevant external links "
        f"(at least {max_results}) related to this R&D proposal. "
        "Return ONLY a JSON array where each item has keys: url, title, why_relevant. "
        "Keep titles short and why_relevant to one line. Do not include any prose outside the JSON.\n\n"
        f"Project title: {project_title or 'Unknown'}\n"
        f"Project description: {(project_description or 'Not provided')[:1000]}\n\n"
        "In why_relevant, give a one-line summary of what the linked work is about AND how it relates to this proposal (comparison/support/overlap).\n\n"
        f"Proposal summary:\n{query[:6000]}"
    )
    
    def _run_search(model_name: str):
        return client.responses.create(
            model=model_name,
            input=search_prompt,
            max_output_tokens=1200,
        )
    
    primary_model = Settings.OPENAI_SEARCH_MODEL
    fallback_model = "gpt-4o-mini"
    
    try:
        response = _run_search(primary_model)
        
        text_content = _extract_text(response)
        json_match = re.search(r"\[.*\]", text_content, re.DOTALL)
        if not json_match:
            print("WARNING: Could not locate JSON array in OpenAI search response.")
            return []
        
        data = json.loads(json_match.group())
        links: List[Dict[str, str]] = []
        seen = set()
        if isinstance(data, list):
            for item in data:
                if not isinstance(item, dict):
                    continue
                url = item.get("url") or item.get("link")
                title = item.get("title") or ""
                why = item.get("why_relevant") or item.get("reason") or ""
                if url and url not in seen:
                    seen.add(url)
                    links.append({
                        "url": url,
                        "title": title,
                        "why_relevant": why,
                    })
                if len(links) >= max_results:
                    break
        if not links:
            print("WARNING: OpenAI search returned no usable links.")
        return links[:max_results]
    except Exception as exc:
        # If the configured model is not found, try a safe fallback once
        error_text = str(exc)
        if "model not found" in error_text.lower() and primary_model != fallback_model:
            print(f"WARNING: Model '{primary_model}' unavailable, falling back to '{fallback_model}'.")
            try:
                response = _run_search(fallback_model)
                text_content = _extract_text(response)
                json_match = re.search(r"\[.*\]", text_content, re.DOTALL)
                if not json_match:
                    print("WARNING: Could not locate JSON array in OpenAI fallback search response.")
                    return []
                
                data = json.loads(json_match.group())
                links: List[Dict[str, str]] = []
                seen = set()
                if isinstance(data, list):
                    for item in data:
                        if not isinstance(item, dict):
                            continue
                        url = item.get("url") or item.get("link")
                        title = item.get("title") or ""
                        why = item.get("why_relevant") or item.get("reason") or ""
                        if url and url not in seen:
                            seen.add(url)
                            links.append({
                                "url": url,
                                "title": title,
                                "why_relevant": why,
                            })
                        if len(links) >= max_results:
                            break
                if not links:
                    print("WARNING: OpenAI fallback search returned no usable links.")
                return links[:max_results]
            except Exception as fallback_exc:
                print(f"ERROR: OpenAI fallback web search failed: {fallback_exc}")
                return []
        
        print(f"ERROR: OpenAI web search failed: {exc}")
        return []

