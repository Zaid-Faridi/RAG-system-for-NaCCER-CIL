"""Test script to verify Qdrant search and get top 10 matching documents."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from qdrant_client import QdrantClient as NativeQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
from services.vectorstore import QdrantManager
from config.settings import Settings

def test_qdrant_search(proposal_id: str):
    """Test Qdrant search for similar documents."""
    print(f"\n{'='*60}")
    print(f"Testing Qdrant Search for Proposal: {proposal_id}")
    print(f"{'='*60}\n")
    
    # Initialize clients
    native_client = NativeQdrantClient(
        url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
        api_key=Settings.QDRANT_API_KEY,
    )
    
    qdrant_manager = QdrantManager(collection_name="proposals")
    embeddings_model = qdrant_manager.embeddings
    
    # Step 1: Get the proposal's parser output
    print("Step 1: Retrieving proposal data...")
    parser_output = qdrant_manager.get_parser_output(proposal_id)
    
    if not parser_output or "sections" not in parser_output:
        print(f"ERROR: Could not retrieve parser output for proposal {proposal_id}")
        return
    
    print(f"✅ Retrieved parser output with {len(parser_output.get('sections', []))} sections")
    
    # Step 2: Extract relevant sections and combine them
    print("\nStep 2: Extracting relevant sections...")
    NOVELTY_RELEVANT_SECTIONS = ["1", "4", "5", "6", "7", "8", "8.1", "8.2", "8.3"]
    
    current_sections = {}
    for section in parser_output["sections"]:
        section_id = section.get("section_id", "")
        if section_id in NOVELTY_RELEVANT_SECTIONS:
            current_sections[section_id] = {
                "section_id": section_id,
                "title": section.get("title", ""),
                "text": section.get("text", ""),
            }
    
    if not current_sections:
        print("ERROR: No relevant sections found")
        return
    
    print(f"✅ Found {len(current_sections)} relevant sections: {list(current_sections.keys())}")
    
    # Step 3: Combine sections into search query
    print("\nStep 3: Combining sections into search query...")
    combined_sections_text = "\n\n".join([
        f"Section {sid}: {data['title']}\n{data['text']}"
        for sid, data in sorted(current_sections.items())
        if len(data.get("text", "")) >= 50
    ])
    
    print(f"✅ Combined text length: {len(combined_sections_text)} chars")
    
    # Step 4: Generate embedding
    print("\nStep 4: Generating embedding vector...")
    search_text = combined_sections_text[:10000]  # Use up to 10000 chars
    query_vector = embeddings_model.embed_query(search_text)
    print(f"✅ Generated embedding vector (length: {len(query_vector)})")
    
    # Step 5: Build search filter
    print("\nStep 5: Building search filter...")
    search_filter = Filter(
        must=[
            FieldCondition(key="metadata.is_section", match=MatchValue(value=True)),
        ],
        must_not=[
            FieldCondition(key="metadata.doc_id", match=MatchValue(value=proposal_id)),
        ]
    )
    print("✅ Filter created (is_section=True, exclude current proposal)")
    
    # Step 6: Perform search
    print("\nStep 6: Performing Qdrant search...")
    print("Checking available methods...")
    
    # Check what methods are available
    query_points_method = getattr(native_client, 'query_points', None)
    search_method = getattr(native_client, 'search', None)
    
    print(f"  - query_points method: {'✅ Available' if query_points_method else '❌ Not available'}")
    print(f"  - search method: {'✅ Available' if search_method else '❌ Not available'}")
    
    results_list = None
    
    # Try query_points() first
    if query_points_method:
        print("\nTrying query_points() method...")
        try:
            search_response = query_points_method(
                collection_name="proposals",
                query=query_vector,
                query_filter=search_filter,
                limit=50,  # Get more to find top 10 unique proposals
                with_payload=True,
                with_vectors=False,
            )
            results_list = search_response.points if hasattr(search_response, 'points') else search_response
            print(f"✅ query_points() succeeded! Got {len(results_list) if results_list else 0} results")
        except Exception as e:
            print(f"❌ query_points() failed: {e}")
            results_list = None
    
    # Fallback to search() method
    if results_list is None and search_method:
        print("\nTrying search() method...")
        try:
            search_results = search_method(
                collection_name="proposals",
                query_vector=query_vector,
                query_filter=search_filter,
                limit=50,
                with_payload=True,
                with_vectors=False,
            )
            results_list = search_results
            print(f"✅ search() succeeded! Got {len(search_results) if search_results else 0} results")
        except Exception as e:
            print(f"❌ search() failed: {e}")
            results_list = None
    
    if results_list is None:
        print("\n❌ ERROR: Both methods failed!")
        available_methods = [m for m in dir(native_client) if not m.startswith('_')]
        search_methods = [m for m in available_methods if 'search' in m.lower() or 'query' in m.lower()]
        print(f"Available search/query methods: {search_methods}")
        print(f"All methods (first 30): {available_methods[:30]}")
        return
    
    # Step 7: Extract top 10 unique proposals
    print(f"\nStep 7: Extracting top 10 unique proposals from {len(results_list)} results...")
    proposals_by_doc_id = {}
    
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
    
    # Sort by similarity and get top 10
    top_proposals = sorted(
        proposals_by_doc_id.values(),
        key=lambda x: x["best_similarity"],
        reverse=True
    )[:10]
    
    print(f"✅ Found {len(top_proposals)} unique proposals")
    
    # Step 8: Display results
    print(f"\n{'='*60}")
    print("TOP 10 MATCHING DOCUMENTS:")
    print(f"{'='*60}\n")
    
    for i, proposal in enumerate(top_proposals, 1):
        print(f"{i}. Document ID: {proposal['doc_id']}")
        print(f"   File Name: {proposal['file_name']}")
        print(f"   Similarity Score: {proposal['best_similarity']:.4f} ({proposal['best_similarity']*100:.2f}%)")
        print()
    
    return top_proposals

if __name__ == "__main__":
    proposal_id = "b8f32ba2-94eb-4d9a-b616-1dd7381d122b"
    test_qdrant_search(proposal_id)

