"""Test file for debugging section-by-section novelty checking."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.vectorstore import QdrantManager
from services.document_parser import DocumentParserService
from langchain_core.documents import Document
from qdrant_client import QdrantClient as NativeQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
from config.settings import Settings
import json

def test_section_storage_and_search():
    """Test storing sections and searching for them."""
    
    print("=" * 60)
    print("TEST: Section Storage and Search")
    print("=" * 60)
    
    # Initialize services
    qdrant_manager = QdrantManager(collection_name="proposals")
    native_client = NativeQdrantClient(
        url=f"http://{Settings.QDRANT_HOST}:{Settings.QDRANT_PORT}",
        api_key=Settings.QDRANT_API_KEY,
    )
    
    # Test 1: Check if collection exists
    print("\n[Test 1] Checking if collection exists...")
    try:
        collection_info = native_client.get_collection("proposals")
        print(f"[OK] Collection 'proposals' exists")
        print(f"   - Points count: {collection_info.points_count}")
        print(f"   - Vector dimension: {collection_info.config.params.vectors.size}")
    except Exception as e:
        print(f"[ERROR] Collection doesn't exist: {e}")
        return
    
    # Test 2: Create test sections
    print("\n[Test 2] Creating test sections...")
    test_doc_id_1 = "test-doc-1"
    test_doc_id_2 = "test-doc-2"
    
    test_sections_1 = [
        {
            "section_id": "1",
            "title": "PROJECT TITLE",
            "text": "Test Project 1: Advanced Coal Quality Assessment",
        },
        {
            "section_id": "4",
            "title": "DEFINITION OF THE ISSUE",
            "text": "This project addresses critical issues in coal quality assessment using novel analytical techniques.",
        },
        {
            "section_id": "6",
            "title": "JUSTIFICATION",
            "text": "This project is of national importance for India's coal industry development.",
        },
    ]
    
    test_sections_2 = [
        {
            "section_id": "1",
            "title": "PROJECT TITLE",
            "text": "Test Project 2: Advanced Coal Quality Assessment",  # Similar title
        },
        {
            "section_id": "4",
            "title": "DEFINITION OF THE ISSUE",
            "text": "This project addresses critical issues in coal quality assessment using novel analytical techniques.",  # SAME text
        },
        {
            "section_id": "6",
            "title": "JUSTIFICATION",
            "text": "This project focuses on different aspects of coal industry.",  # Different
        },
    ]
    
    print(f"   Created {len(test_sections_1)} sections for doc_id: {test_doc_id_1}")
    print(f"   Created {len(test_sections_2)} sections for doc_id: {test_doc_id_2}")
    
    # Test 3: Store sections
    print("\n[Test 3] Storing sections in Qdrant...")
    section_docs_1 = []
    for section in test_sections_1:
        section_doc = Document(
            page_content=section["text"],
            metadata={
                "doc_id": test_doc_id_1,
                "section_id": section["section_id"],
                "section_name": section["title"],
                "section_text": section["text"],
                "is_section": True,
                "file_name": "test_file_1.pdf",
                "file_hash": "test-hash-1",
            }
        )
        section_docs_1.append(section_doc)
    
    try:
        qdrant_manager.create_vectorstore(section_docs_1)
        print(f"[OK] Stored {len(section_docs_1)} sections for doc_id: {test_doc_id_1}")
    except Exception as e:
        print(f"[ERROR] Error storing sections: {e}")
        import traceback
        traceback.print_exc()
        return
    
    section_docs_2 = []
    for section in test_sections_2:
        section_doc = Document(
            page_content=section["text"],
            metadata={
                "doc_id": test_doc_id_2,
                "section_id": section["section_id"],
                "section_name": section["title"],
                "section_text": section["text"],
                "is_section": True,
                "file_name": "test_file_2.pdf",
                "file_hash": "test-hash-2",
            }
        )
        section_docs_2.append(section_doc)
    
    try:
        qdrant_manager.create_vectorstore(section_docs_2)
        print(f"[OK] Stored {len(section_docs_2)} sections for doc_id: {test_doc_id_2}")
    except Exception as e:
        print(f"[ERROR] Error storing sections: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Test 4: Verify sections are in Qdrant
    print("\n[Test 4] Verifying sections are in Qdrant...")
    try:
        # Scroll to see what's actually stored
        # Try nested metadata path
        scroll_result = native_client.scroll(
            collection_name="proposals",
            scroll_filter=Filter(
                must=[
                    FieldCondition(key="metadata.is_section", match=MatchValue(value=True)),
                ]
            ),
            limit=100,
            with_payload=True,
            with_vectors=False,
        )
        
        points = scroll_result[0]
        print(f"   Found {len(points)} section points in Qdrant")
        
        for i, point in enumerate(points[:5]):  # Show first 5
            payload = point.payload or {}
            metadata = payload.get('metadata', {})
            print(f"   Point {i+1}:")
            print(f"      - doc_id: {metadata.get('doc_id', 'N/A')}")
            print(f"      - section_id: {metadata.get('section_id', 'N/A')}")
            print(f"      - is_section: {metadata.get('is_section', 'N/A')}")
            print(f"      - has page_content: {'page_content' in payload}")
            print(f"      - page_content length: {len(payload.get('page_content', ''))}")
            print(f"      - All payload keys: {list(payload.keys())[:10]}")
            
        # Also check ALL points (not just sections)
        print(f"\n   [Debug] Checking ALL points in collection (not filtered)...")
        all_points_result = native_client.scroll(
            collection_name="proposals",
            limit=10,
            with_payload=True,
            with_vectors=False,
        )
        all_points = all_points_result[0]
        print(f"   Found {len(all_points)} total points (first 10)")
        
        for i, point in enumerate(all_points[:3]):
            payload = point.payload or {}
            print(f"   Point {i+1} - Keys: {list(payload.keys())[:10]}")
            if 'doc_id' in payload:
                print(f"      doc_id: {payload.get('doc_id')}")
            if 'is_section' in payload:
                print(f"      is_section: {payload.get('is_section')}")
            if 'section_id' in payload:
                print(f"      section_id: {payload.get('section_id')}")
            
    except Exception as e:
        print(f"[ERROR] Error verifying sections: {e}")
        import traceback
        traceback.print_exc()
    
    # Test 5: Search for similar sections
    print("\n[Test 5] Searching for similar sections...")
    
    # Get embeddings model
    embeddings_model = qdrant_manager.embeddings
    
    # Search for section 4 from doc 2 (should find section 4 from doc 1 - same text)
    search_section = test_sections_2[1]  # Section 4 from doc 2
    search_text = search_section["text"]
    section_id = search_section["section_id"]
    
    print(f"   Searching for section_id={section_id} with text: '{search_text[:50]}...'")
    print(f"   Should find section 4 from doc 1 (same text)")
    
    try:
        # Generate embedding
        query_vector = embeddings_model.embed_query(search_text)
        print(f"   [OK] Generated embedding vector (length: {len(query_vector)})")
        
        # Build filter - use nested metadata paths
        search_filter = Filter(
            must=[
                FieldCondition(key="metadata.section_id", match=MatchValue(value=section_id)),
                FieldCondition(key="metadata.is_section", match=MatchValue(value=True)),
            ],
            must_not=[
                FieldCondition(key="metadata.doc_id", match=MatchValue(value=test_doc_id_2)),
            ]
        )
        
        print(f"   Filter: section_id={section_id}, is_section=True, NOT doc_id={test_doc_id_2}")
        
        # Search
        search_results = native_client.search(
            collection_name="proposals",
            query_vector=query_vector,
            query_filter=search_filter,
            limit=10,
            with_payload=True,
            with_vectors=False,
        )
        
        print(f"   [OK] Search completed")
        print(f"   Found {len(search_results)} results")
        
        if search_results:
            print(f"\n   Top results:")
            for i, result in enumerate(search_results[:3], 1):
                payload = result.payload or {}
                metadata = payload.get('metadata', {})
                
                # Extract from nested metadata
                doc_id = metadata.get('doc_id', '') or payload.get('doc_id', '')
                section_id_val = metadata.get('section_id', '') or payload.get('section_id', '')
                
                distance = result.score
                similarity = max(0.0, 1.0 - distance) if distance <= 1.0 else 0.0
                
                print(f"\n   Result {i}:")
                print(f"      - doc_id: {doc_id}")
                print(f"      - section_id: {section_id_val}")
                print(f"      - distance: {distance:.4f}")
                print(f"      - similarity: {similarity:.4f} ({similarity*100:.1f}%)")
                print(f"      - text preview: {payload.get('page_content', '')[:100]}...")
        else:
            print(f"   [ERROR] No results found!")
            
            # Debug: Try search without filter
            print(f"\n   [Debug] Trying search WITHOUT filter...")
            search_results_no_filter = native_client.search(
                collection_name="proposals",
                query_vector=query_vector,
                limit=10,
                with_payload=True,
                with_vectors=False,
            )
            print(f"   Found {len(search_results_no_filter)} results without filter")
            
            if search_results_no_filter:
                print(f"   Top result without filter:")
                result = search_results_no_filter[0]
                payload = result.payload or {}
                print(f"      - doc_id: {payload.get('doc_id', 'N/A')}")
                print(f"      - section_id: {payload.get('section_id', 'N/A')}")
                print(f"      - is_section: {payload.get('is_section', 'N/A')}")
                print(f"      - All payload keys: {list(payload.keys())}")
                print(f"      - Full payload: {json.dumps(payload, indent=2, default=str)[:500]}")
                
    except Exception as e:
        print(f"[ERROR] Error searching: {e}")
        import traceback
        traceback.print_exc()
    
    # Test 6: Check all sections with section_id=4
    print("\n[Test 6] Checking all sections with section_id='4'...")
    try:
        scroll_result = native_client.scroll(
            collection_name="proposals",
            scroll_filter=Filter(
                must=[
                    FieldCondition(key="metadata.section_id", match=MatchValue(value="4")),
                    FieldCondition(key="metadata.is_section", match=MatchValue(value=True)),
                ]
            ),
            limit=100,
            with_payload=True,
            with_vectors=False,
        )
        
        points = scroll_result[0]
        print(f"   Found {len(points)} points with section_id='4' and is_section=True")
        
        for i, point in enumerate(points):
            payload = point.payload or {}
            metadata = payload.get('metadata', {})
            print(f"   Point {i+1}: doc_id={metadata.get('doc_id')}, section_id={metadata.get('section_id')}")
            
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    test_section_storage_and_search()

