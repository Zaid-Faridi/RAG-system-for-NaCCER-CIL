"""Test script to debug novelty section-by-section comparison."""

import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from qdrant_client import QdrantClient as NativeQdrantClient
    from qdrant_client.models import Filter, FieldCondition, MatchValue, Match
except ImportError:
    print("ERROR: qdrant-client not installed. Install with: pip install qdrant-client")
    sys.exit(1)
from services.vectorstore import QdrantManager
from langchain_core.documents import Document
from config.settings import Settings


def test_collection_exists():
    """Test if collection exists."""
    print("\n" + "="*60)
    print("TEST 1: Check if collection exists")
    print("="*60)
    
    native_client = NativeQdrantClient(
        url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
        api_key=Settings.QDRANT_API_KEY,
    )
    
    try:
        collection_info = native_client.get_collection("proposals")
        print(f"[OK] Collection 'proposals' exists")
        print(f"   Dimension: {collection_info.config.params.vectors.size}")
        print(f"   Points count: {collection_info.points_count}")
        return True
    except Exception as e:
        print(f"[ERROR] Collection 'proposals' does not exist: {e}")
        return False


def test_list_all_points():
    """List all points in collection to see what's stored."""
    print("\n" + "="*60)
    print("TEST 2: List all points in collection")
    print("="*60)
    
    native_client = NativeQdrantClient(
        url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
        api_key=Settings.QDRANT_API_KEY,
    )
    
    try:
        # Scroll through all points
        scroll_result = native_client.scroll(
            collection_name="proposals",
            limit=100,
            with_payload=True,
            with_vectors=False,
        )
        
        points = scroll_result[0]
        print(f"Found {len(points)} points in collection")
        
        # Categorize points
        sections = []
        chunks = []
        metadata_points = []
        other = []
        
        for point in points:
            payload = point.payload or {}
            
            if payload.get("is_section"):
                sections.append(point)
            elif payload.get("is_metadata_point"):
                metadata_points.append(point)
            elif payload.get("chunk_index") is not None:
                chunks.append(point)
            else:
                other.append(point)
        
        print(f"\nBreakdown:")
        print(f"  - Sections: {len(sections)}")
        print(f"  - Chunks: {len(chunks)}")
        print(f"  - Metadata points: {len(metadata_points)}")
        print(f"  - Other: {len(other)}")
        
        # Inspect "other" points to see what they are
        if other:
            print(f"\nInspecting 'other' points (first 3):")
            for i, point in enumerate(other[:3], 1):
                payload = point.payload or {}
                print(f"\n  Point {i}:")
                print(f"    All keys: {list(payload.keys())}")
                # Check for section-related keys
                if 'section_id' in payload:
                    print(f"    HAS section_id: {payload.get('section_id')}")
                if 'is_section' in payload:
                    print(f"    HAS is_section: {payload.get('is_section')}")
                if 'doc_id' in payload:
                    print(f"    doc_id: {payload.get('doc_id')[:8]}...")
                if 'page_content' in payload:
                    content_preview = str(payload.get('page_content', ''))[:100]
                    print(f"    page_content preview: {content_preview}...")
        
        # Show sample sections
        if sections:
            print(f"\nSample Sections (first 5):")
            for i, point in enumerate(sections[:5], 1):
                payload = point.payload
                print(f"  {i}. doc_id: {payload.get('doc_id', 'N/A')[:8]}...")
                print(f"     section_id: {payload.get('section_id', 'N/A')}")
                print(f"     section_name: {payload.get('section_name', 'N/A')[:50]}")
                print(f"     is_section: {payload.get('is_section', False)}")
                page_content = payload.get('page_content', '')[:100]
                print(f"     content preview: {page_content}...")
                print()
        
        return sections, chunks
        
    except Exception as e:
        print(f"[ERROR] Error listing points: {e}")
        import traceback
        traceback.print_exc()
        return [], []


def test_search_sections(section_id="1", test_text=None):
    """Test searching for sections with specific section_id."""
    print("\n" + "="*60)
    print(f"TEST 3: Search for sections with section_id='{section_id}'")
    print("="*60)
    
    native_client = NativeQdrantClient(
        url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
        api_key=Settings.QDRANT_API_KEY,
    )
    
    # Get embeddings model
    qdrant_manager = QdrantManager(collection_name="proposals")
    embeddings_model = qdrant_manager.embeddings
    
    # Use test text or default
    if not test_text:
        test_text = "Assessment of Coking Coal Quality with Respect to Active Components"
    
    print(f"Search query: {test_text[:100]}...")
    
    # Generate embedding
    print("Generating embedding...")
    query_vector = embeddings_model.embed_query(test_text)
    print(f"[OK] Embedding generated: {len(query_vector)} dimensions")
    
    # Try different filter approaches
    print("\n--- Approach 1: Filter with section_id and is_section ---")
    try:
        search_filter_1 = Filter(
            must=[
                FieldCondition(key="section_id", match=MatchValue(value=section_id)),
                FieldCondition(key="is_section", match=MatchValue(value=True)),
            ]
        )
        
        results_1 = native_client.search(
            collection_name="proposals",
            query_vector=query_vector,
            query_filter=search_filter_1,
            limit=10,
            with_payload=True,
            with_vectors=False,
        )
        
        print(f"[OK] Found {len(results_1)} results")
        
        if results_1:
            for i, result in enumerate(results_1[:3], 1):
                payload = result.payload or {}
                print(f"\n  Result {i}:")
                print(f"    doc_id: {payload.get('doc_id', 'N/A')}")
                print(f"    section_id: {payload.get('section_id', 'N/A')}")
                print(f"    score: {result.score:.4f}")
                print(f"    is_section: {payload.get('is_section', False)}")
        else:
            print("  [WARNING] No results found")
            
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()
    
    # Try without is_section filter
    print("\n--- Approach 2: Filter with only section_id ---")
    try:
        search_filter_2 = Filter(
            must=[
                FieldCondition(key="section_id", match=MatchValue(value=section_id)),
            ]
        )
        
        results_2 = native_client.search(
            collection_name="proposals",
            query_vector=query_vector,
            query_filter=search_filter_2,
            limit=10,
            with_payload=True,
            with_vectors=False,
        )
        
        print(f"[OK] Found {len(results_2)} results")
        
        if results_2:
            for i, result in enumerate(results_2[:3], 1):
                payload = result.payload or {}
                print(f"\n  Result {i}:")
                print(f"    doc_id: {payload.get('doc_id', 'N/A')}")
                print(f"    section_id: {payload.get('section_id', 'N/A')}")
                print(f"    is_section: {payload.get('is_section', 'N/A')}")
                print(f"    score: {result.score:.4f}")
        else:
            print("  [WARNING] No results found")
            
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()
    
    # Try without any filter (search all)
    print("\n--- Approach 3: No filter (search all points) ---")
    try:
        results_3 = native_client.search(
            collection_name="proposals",
            query_vector=query_vector,
            limit=10,
            with_payload=True,
            with_vectors=False,
        )
        
        print(f"[OK] Found {len(results_3)} results")
        
        if results_3:
            for i, result in enumerate(results_3[:5], 1):
                payload = result.payload or {}
                print(f"\n  Result {i}:")
                print(f"    doc_id: {payload.get('doc_id', 'N/A')[:8]}...")
                print(f"    section_id: {payload.get('section_id', 'N/A')}")
                print(f"    is_section: {payload.get('is_section', 'N/A')}")
                print(f"    chunk_index: {payload.get('chunk_index', 'N/A')}")
                print(f"    score: {result.score:.4f}")
                
                # Show all keys in payload
                print(f"    payload keys: {list(payload.keys())[:10]}")
        else:
            print("  [WARNING] No results found")
            
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()


def test_store_sample_section():
    """Test storing a sample section to verify the format."""
    print("\n" + "="*60)
    print("TEST 4: Store a sample section to test format")
    print("="*60)
    
    try:
        qdrant_manager = QdrantManager(collection_name="proposals")
        
        # Create a test section document
        test_section = Document(
            page_content="This is a test section about coking coal quality assessment.",
            metadata={
                "doc_id": "test-doc-123",
                "section_id": "1",
                "section_name": "TEST PROJECT TITLE",
                "is_section": True,
                "file_name": "test.pdf",
                "file_hash": "test-hash-123",
                "user_id": "test-user",
            }
        )
        
        print("Storing test section...")
        vectorstore = qdrant_manager.create_vectorstore([test_section])
        print("[OK] Test section stored")
        
        # Verify it was stored
        native_client = NativeQdrantClient(
            url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
            api_key=Settings.QDRANT_API_KEY,
        )
        
        scroll_result = native_client.scroll(
            collection_name="proposals",
            scroll_filter=Filter(
                must=[
                    FieldCondition(key="doc_id", match=MatchValue(value="test-doc-123")),
                ]
            ),
            limit=1,
            with_payload=True,
            with_vectors=False,
        )
        
        if scroll_result[0]:
            point = scroll_result[0][0]
            payload = point.payload
            print(f"\n[OK] Verified stored section:")
            print(f"   doc_id: {payload.get('doc_id')}")
            print(f"   section_id: {payload.get('section_id')}")
            print(f"   is_section: {payload.get('is_section')}")
            print(f"   page_content present: {'page_content' in payload}")
            print(f"   All payload keys: {list(payload.keys())}")
        else:
            print("[ERROR] Could not find stored test section")
            
    except Exception as e:
        print(f"[ERROR] Error storing test section: {e}")
        import traceback
        traceback.print_exc()


def test_check_section_storage_format():
    """Check how sections are actually stored vs how we're searching."""
    print("\n" + "="*60)
    print("TEST 5: Check section storage format")
    print("="*60)
    
    native_client = NativeQdrantClient(
        url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
        api_key=Settings.QDRANT_API_KEY,
    )
    
    try:
        # Get all sections
        scroll_result = native_client.scroll(
            collection_name="proposals",
            scroll_filter=Filter(
                must=[
                    FieldCondition(key="is_section", match=MatchValue(value=True)),
                ]
            ),
            limit=5,
            with_payload=True,
            with_vectors=False,
        )
        
        sections = scroll_result[0]
        
        if sections:
            print(f"Found {len(sections)} sections with is_section=True")
            
            for i, point in enumerate(sections[:3], 1):
                payload = point.payload
                print(f"\n--- Section {i} ---")
                print(f"doc_id: {payload.get('doc_id', 'N/A')}")
                print(f"section_id: {payload.get('section_id', 'N/A')}")
                print(f"is_section: {payload.get('is_section', 'N/A')}")
                
                # Check what keys exist
                print(f"\nAll payload keys:")
                for key in sorted(payload.keys()):
                    value = payload[key]
                    if isinstance(value, str) and len(value) > 50:
                        print(f"  {key}: {value[:50]}... (truncated)")
                    else:
                        print(f"  {key}: {value}")
        else:
            print("[ERROR] No sections found with is_section=True")
            print("   Trying to find ANY points with section_id...")
            
            # Try to find points with section_id
            scroll_result_2 = native_client.scroll(
                collection_name="proposals",
                limit=10,
                with_payload=True,
                with_vectors=False,
            )
            
            print(f"\nChecking {len(scroll_result_2[0])} random points...")
            for point in scroll_result_2[0]:
                payload = point.payload or {}
                if 'section_id' in payload:
                    print(f"  Found point with section_id={payload.get('section_id')}")
                    print(f"    doc_id: {payload.get('doc_id', 'N/A')}")
                    print(f"    is_section: {payload.get('is_section', 'N/A')}")
                    print(f"    All keys: {list(payload.keys())}")
                    
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("NOVELTY SECTION SEARCH DEBUG TESTS")
    print("="*60)
    
    # Test 1: Collection exists
    if not test_collection_exists():
        print("\n[ERROR] Collection doesn't exist. Cannot continue tests.")
        return
    
    # Test 2: List all points
    sections, chunks = test_list_all_points()
    
    # Test 5: Check storage format
    test_check_section_storage_format()
    
    # Test 4: Store sample section
    test_store_sample_section()
    
    # Test 3: Search for sections
    if sections:
        # Use first section's section_id
        first_section = sections[0]
        section_id = first_section.payload.get('section_id')
        if section_id:
            test_search_sections(section_id=section_id)
    else:
        # Try with default
        test_search_sections(section_id="1")
    
    print("\n" + "="*60)
    print("TESTS COMPLETE")
    print("="*60)


if __name__ == "__main__":
    main()

