"""
CMPDI FORM-I Document Processor
Extracts sections, tables, and images from CMPDI FORM-I proposal PDFs.

Centralized system with uniform processing for all sections.

OPTIMIZATIONS:
- PDF opened once for table extraction (reused across all pages) instead of opening per page
- Optimized table content checking (direct string operations instead of full table conversion)
- Pre-compiled common verb set for faster lookups in section validation
- Efficient string operations in table marker detection
"""

import sys
import json
import base64
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set
from datetime import datetime
import re

try:
    from langchain_community.document_loaders import PyMuPDFLoader
    from langchain_core.documents import Document
except ImportError:
    print("Error: langchain_community is required. Install with: pip install langchain-community")
    sys.exit(1)

try:
    import fitz  # PyMuPDF
except ImportError:
    print("Error: PyMuPDF (pymupdf) is required. Install with: pip install pymupdf")
    sys.exit(1)

try:
    import pdfplumber
except ImportError:
    print("Warning: pdfplumber not available. Table extraction may be limited.")
    pdfplumber = None


# ============================================================================
# CENTRALIZED CONFIGURATION
# ============================================================================

# CMPDI FORM-I Section Definitions
CMPDI_SECTIONS = {
    "1": "PROJECT TITLE",
    "2": "Name and address of principal Implementing Agency(s)",
    "3": "Name and address of Sub-Implementing Agency(s)",
    "4": "Definition of the issue",
    "5": "Objectives",
    "6": "Justification for subject area",
    "7": "How the project is beneficial to coal industry",
    "8": "Work Plan",
    "8.1": "Methodology",
    "8.2": "Organization of work elements",
    "8.3": "Time schedule of activities giving Milestones (Bar Chart/PERT Chart)",
    "9": "Details of proposed outlay",
    "10.0": "Phasing of fund requirement",
    "11.0": "Outlay for land & Building",
    "12.0": "Justification for land & building",
    "13.0": "Outlay for Equipment",
    "14.0": "Justification for Equipment",
    "15.0": "Outlay for consumable materials",
    "16.0": "Curriculum – Vitae of Project Proponents",
    "17.0": "Past experience",
    "18.0": "Others"
}

# Valid section IDs
VALID_SECTION_IDS = set(CMPDI_SECTIONS.keys()) | {"1.0", "2.0", "3.0", "4.0", "5.0", "6.0", "7.0", "8.0", "9.0", "10", "11", "12", "13", "14", "15", "16", "17", "18"}

# Subsections that should NOT be detected as separate sections (table rows/content)
EXCLUDED_SUBSECTIONS = {
    "9.1", "9.2", "9.3", "9.4", "9.5", "9.6", "9.7", "9.8", "9.9", "9.10", "9.11", "9.12"
}

# Section keywords for validation (case-insensitive)
SECTION_KEYWORDS = {
    "1": ["PROJECT TITLE", "TITLE"],
    "2": ["IMPLEMENTING AGENCY", "AGENCY", "PRINCIPAL", "NAME AND ADDRESS", "PRINCIPLE INVESTIGATOR"],
    "3": ["SUB-IMPLEMENTING", "SUB IMPLEMENTING", "CO-INVESTIGATOR", "CO INVESTIGATOR"],
    "4": ["DEFINITION OF THE ISSUE", "DEFINITION", "ISSUE"],
    "5": ["OBJECTIVES", "OBJECTIVE"],
    "6": ["JUSTIFICATION FOR SUBJECT AREA", "JUSTIFICATION", "SUBJECT AREA"],
    "7": ["BENEFICIAL TO COAL INDUSTRY", "BENEFICIAL", "COAL INDUSTRY"],
    "8": ["WORK PLAN", "WORK PLAN"],
    "8.1": ["METHODOLOGY"],
    "8.2": ["ORGANIZATION OF WORK ELEMENTS", "ORGANISATION", "WORK ELEMENTS"],
    "8.3": ["TIME SCHEDULE", "SCHEDULE", "MILESTONES", "BAR CHART", "PERT CHART"],
    "9": ["DETAILS OF PROPOSED OUTLAY", "PROPOSED OUTLAY", "OUTLAY"],
    "10": ["PHASING OF FUND REQUIREMENT", "PHASING", "FUND REQUIREMENT"],
    "11": ["OUTLAY FOR LAND", "LAND & BUILDING"],
    "12": ["JUSTIFICATION FOR LAND", "JUSTIFICATION"],
    "13": ["OUTLAY FOR EQUIPMENT", "EQUIPMENT"],
    "14": ["JUSTIFICATION FOR EQUIPMENT"],
    "15": ["OUTLAY FOR CONSUMABLE", "CONSUMABLE MATERIALS"],
    "16": ["CURRICULUM", "VITAE", "PROJECT PROPONENTS", "PRINCIPAL INVESTIGATOR"],
    "17": ["PAST EXPERIENCE", "EXPERIENCE"],
    "18": ["OTHERS", "OTHER"]
}

# Configuration: Which sections can contain tables
SECTIONS_WITH_TABLES = {"9", "11", "13"}

# Configuration: Which sections can contain images
SECTIONS_WITH_IMAGES = {"8.3"}

# Configuration: Table content markers (for filtering tables to correct sections)
TABLE_CONTENT_MARKERS = {
    "9": ["9.1", "9.2", "9.3", "9.4", "9.5", "9.6", "9.7", "9.8", "9.9", "9.10", "9.11", "9.12", 
          "CAPITAL", "REVENUE", "EXPENDITURE", "TOTAL", "GRAND TOTAL"],
    "11": ["LAND", "BUILDING", "PLINTH", "AREA"],
    "13": ["EQUIPMENT", "IMPORTED", "INDIGENOUS", "SPECIFICATIONS"]
}

# Configuration: Section validation rules (for special cases)
# Format: {section_id: {"min_title_length": int, "allow_short_titles": bool}}
SECTION_VALIDATION_RULES = {
    "18.0": {"min_title_length": 3, "allow_short_titles": True}
}

# Configuration: Section detection patterns (for missed sections)
# Format: {section_id: {"pattern": regex_pattern, "title_extract": regex_pattern}}
SECTION_DETECTION_PATTERNS = {
    "18.0": {
        "pattern": r'^18\.?\s+OTHERS?',
        "title_extract": r'^18\.?\s+(.+)$'
    }
}


# ============================================================================
# CORE FUNCTIONS
# ============================================================================

def load_pdf(pdf_path: str) -> Tuple[List[Document], fitz.Document]:
    """Load PDF using PyMuPDFLoader and also return raw PyMuPDF document."""
    loader = PyMuPDFLoader(pdf_path)
    docs = loader.load()
    fitz_doc = fitz.open(pdf_path)
    return docs, fitz_doc


def normalize_section_id(section_id: str) -> str:
    """Normalize section ID to standard format."""
    if re.match(r'^[1-9]$', section_id):
        return section_id
    if re.match(r'^1[0-8]$', section_id):
        return f"{section_id}.0"
    if re.match(r'^\d+\.\d+$', section_id):
        return section_id
    return section_id


def is_valid_section(section_id: str, title: str) -> bool:
    """Validate if a detected section is a real CMPDI section (not a nested item).
    Uses configuration for validation rules - completely generic.
    """
    normalized_id = normalize_section_id(section_id)
    title_upper = title.upper().strip()
    
    if normalized_id not in VALID_SECTION_IDS and section_id not in VALID_SECTION_IDS:
        return False
    
    # Check for section-specific validation rules
    validation_rule = SECTION_VALIDATION_RULES.get(normalized_id) or SECTION_VALIDATION_RULES.get(section_id)
    min_title_length = validation_rule.get("min_title_length") if validation_rule else 8
    allow_short = validation_rule.get("allow_short_titles", False) if validation_rule else False
    
    # Reject obvious list items (unless section allows short titles)
    if not allow_short and len(title) < min_title_length:
        return False
    
    if len(title.split()) <= 3 and title[0].islower():
        common_list_verbs = ['identifies', 'characterises', 'correlates', 'links', 
                            'develops', 'validates', 'documents', 'performs', 'produces', 'measures']
        if any(title.lower().startswith(verb) for verb in common_list_verbs):
            return False
    
    main_section = section_id.split('.')[0]
    
    # For main sections (1-18)
    if re.match(r'^\d+$', section_id) or re.match(r'^\d+\.0$', section_id) or normalized_id.endswith('.0'):
        if main_section in SECTION_KEYWORDS:
            keywords = SECTION_KEYWORDS[main_section]
            has_keyword = any(keyword in title_upper for keyword in keywords)
            
            if has_keyword:
                return len(title) >= min_title_length
            else:
                default_min = 15 if int(main_section) < 10 else 10
                effective_min = min_title_length if allow_short else default_min
                if len(title) >= effective_min and title[0].isupper():
                    return True
                return False
        default_min = 15 if int(main_section) < 10 else 10
        effective_min = min_title_length if allow_short else default_min
        return len(title) >= effective_min
    
    # For subsections (8.1, 8.2, 8.3)
    if section_id in SECTION_KEYWORDS:
        keywords = SECTION_KEYWORDS[section_id]
        if any(keyword in title_upper for keyword in keywords):
            return len(title) >= min_title_length
        return False
    
    if normalized_id in SECTION_KEYWORDS:
        keywords = SECTION_KEYWORDS[normalized_id]
        if any(keyword in title_upper for keyword in keywords):
            return len(title) >= min_title_length
    
    default_min = 15
    effective_min = min_title_length if allow_short else default_min
    return len(title) >= effective_min and title[0].isupper()


def find_section_headers(page_text: str, page_num: int, seen_sections: Set[Tuple[str, int]]) -> List[Dict[str, Any]]:
    """Find CMPDI section headers with strict pattern matching."""
    headers = []
    lines = page_text.split('\n')
    inside_subsection = False
    last_subsection_line = -1
    
    # Pre-compile common verbs set for faster lookup
    common_verbs = {'identifies', 'characterises', 'correlates', 'links', 
                    'develops', 'validates', 'documents', 'performs'}
    
    for line_idx, line in enumerate(lines):
        line_stripped = line.strip()
        if not line_stripped:
            continue
        
        # Pattern 1: Match subsections "X.Y TITLE" (with decimal) - CHECK FIRST
        subsection_match = re.match(r'^(\d+\.\d+)\s+(.+)$', line_stripped, re.IGNORECASE)
        if subsection_match:
            section_id = subsection_match.group(1)
            title = subsection_match.group(2).strip().rstrip(':')
            
            if section_id in EXCLUDED_SUBSECTIONS:
                continue
            
            if is_valid_section(section_id, title):
                section_key = (section_id, page_num)
                if section_key not in seen_sections:
                    headers.append({
                        'section_id': section_id,
                        'title': title,
                        'line_index': line_idx,
                        'page': page_num
                    })
                    seen_sections.add(section_key)
                    inside_subsection = True
                    last_subsection_line = line_idx
                    continue
        
        # Pattern 2: Match main sections with decimal "X.0 TITLE" (for sections 10-18)
        main_decimal_match = re.match(r'^(\d+)\.0\s+(.+)$', line_stripped, re.IGNORECASE)
        if main_decimal_match:
            section_num = main_decimal_match.group(1)
            title = main_decimal_match.group(2).strip().rstrip(':')
            section_num_int = int(section_num)
            
            if 10 <= section_num_int <= 18:
                section_id = f"{section_num}.0"
                if is_valid_section(section_id, title):
                    section_key = (section_id, page_num)
                    if section_key not in seen_sections:
                        headers.append({
                            'section_id': section_id,
                            'title': title,
                            'line_index': line_idx,
                            'page': page_num
                        })
                        seen_sections.add(section_key)
                        inside_subsection = False
                        continue
        
        # Pattern 3: Match main sections "X. TITLE" or "X TITLE"
        main_section_match = re.match(r'^(\d+)[\.\s]+(.+)$', line_stripped, re.IGNORECASE)
        if main_section_match:
            section_num = main_section_match.group(1)
            title = main_section_match.group(2).strip().rstrip(':')
            section_num_int = int(section_num)
            
            if 10 <= section_num_int <= 18:
                section_id = f"{section_num}.0"
            else:
                section_id = section_num
            
            # Quick validation before calling is_valid_section (optimization)
            title_lower = title.lower()
            if inside_subsection and line_idx - last_subsection_line < 50:
                # Check if title starts with common verb (fast check)
                first_word = title_lower.split()[0] if title_lower.split() else ""
                if first_word in common_verbs:
                    continue
            
            if is_valid_section(section_id, title):
                section_key = (section_id, page_num)
                if section_key not in seen_sections:
                    headers.append({
                        'section_id': section_id,
                        'title': title,
                        'line_index': line_idx,
                        'page': page_num
                    })
                    seen_sections.add(section_key)
                    inside_subsection = False
    
    return headers


def extract_tables_from_page(pdf_obj, page_num: int) -> List[List[List[str]]]:
    """Extract tables from a specific page using pdfplumber (optimized - PDF already open)."""
    tables = []
    
    if pdfplumber is None or pdf_obj is None:
        return tables
    
    try:
        if page_num < len(pdf_obj.pages):
            page = pdf_obj.pages[page_num]
            page_tables = page.extract_tables()
            for table in page_tables:
                if table and len(table) > 0:
                    cleaned_table = []
                    for row in table:
                        if row:
                            cleaned_row = [str(cell).strip() if cell else "" for cell in row]
                            if any(cell for cell in cleaned_row):
                                cleaned_table.append(cleaned_row)
                    if cleaned_table and len(cleaned_table) > 0:
                        tables.append(cleaned_table)
    except Exception as e:
        print(f"Warning: pdfplumber extraction failed for page {page_num + 1}: {e}")
    
    return tables


def extract_images(page: fitz.Page, page_num: int) -> List[Dict[str, Any]]:
    """Extract images from a page as base64-encoded data."""
    images = []
    image_list = page.get_images(full=True)
    
    for img_idx, img in enumerate(image_list):
        xref = img[0]
        try:
            base_image = page.parent.extract_image(xref)
            image_bytes = base_image["image"]
            image_ext = base_image["ext"]
            image_b64 = base64.b64encode(image_bytes).decode('utf-8')
            
            images.append({
                'image_index': img_idx + 1,
                'format': image_ext,
                'width': base_image["width"],
                'height': base_image["height"],
                'size_bytes': len(image_bytes),
                'base64_data': image_b64,
                'page': page_num + 1
            })
        except Exception as e:
            print(f"Warning: Could not extract image {img_idx + 1} from page {page_num + 1}: {e}")
    
    return images


def is_likely_header_row(row: List[str]) -> bool:
    """Check if a row is likely a table header based on common patterns."""
    if not row:
        return False
    
    row_text = ' '.join(str(cell).strip().upper() for cell in row if cell)
    # Common header patterns
    header_keywords = ['SL.', 'NO.', 'ITEMS', 'YEAR', 'TOTAL', 'RS.', 'LAKHS', 
                      'CAPITAL', 'REVENUE', 'EXPENDITURE', 'AMOUNT', 'COST']
    keyword_count = sum(1 for keyword in header_keywords if keyword in row_text)
    return keyword_count >= 2


def rows_are_similar(row1: List[str], row2: List[str], threshold: float = 0.7) -> bool:
    """Check if two rows are similar (likely the same header row)."""
    if len(row1) != len(row2):
        return False
    
    matches = 0
    total = 0
    for cell1, cell2 in zip(row1, row2):
        cell1_str = str(cell1).strip().upper()
        cell2_str = str(cell2).strip().upper()
        if cell1_str or cell2_str:  # Skip empty cells
            total += 1
            if cell1_str == cell2_str or (cell1_str in cell2_str or cell2_str in cell1_str):
                matches += 1
    
    if total == 0:
        return False
    return (matches / total) >= threshold


def merge_consecutive_tables(tables: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Merge tables from consecutive pages that are likely part of the same table."""
    if not tables:
        return []
    
    if len(tables) == 1:
        return tables
    
    sorted_tables = sorted(tables, key=lambda x: x['page'])
    merged = []
    current_table = None
    
    for table in sorted_tables:
        if current_table is None:
            current_table = table.copy()
            current_table['start_page'] = table['page']
            current_table['end_page'] = table['page']
        else:
            prev_page = current_table['end_page']
            curr_page = table['page']
            prev_cols = current_table.get('col_count', 0)
            curr_cols = table.get('col_count', 0)
            
            # Check if tables are on consecutive pages with matching column counts
            if (curr_page == prev_page + 1) and prev_cols == curr_cols:
                prev_data = current_table['data']
                curr_data = table['data']
                
                if prev_data and curr_data:
                    prev_first_row = [str(cell).strip() for cell in prev_data[0]] if prev_data[0] else []
                    curr_first_row = [str(cell).strip() for cell in curr_data[0]] if curr_data[0] else []
                    
                    # Check if first row of current table is a header row
                    curr_is_header = is_likely_header_row(curr_first_row)
                    prev_is_header = is_likely_header_row(prev_first_row)
                    
                    # If both are headers and similar, skip the duplicate header
                    if curr_is_header and prev_is_header and rows_are_similar(prev_first_row, curr_first_row):
                        current_table['data'].extend(curr_data[1:])
                    # If current first row is not a header, it's likely a continuation
                    elif not curr_is_header:
                        current_table['data'].extend(curr_data)
                    # If headers are similar but not exact, skip duplicate
                    elif rows_are_similar(prev_first_row, curr_first_row, threshold=0.5):
                        current_table['data'].extend(curr_data[1:])
                    # Otherwise, include all rows (might be continuation without header)
                    else:
                        current_table['data'].extend(curr_data)
                else:
                    current_table['data'].extend(curr_data)
                
                current_table['row_count'] = len(current_table['data'])
                current_table['end_page'] = curr_page
            else:
                # Save current table and start new one
                final_table = {
                    'page': current_table['start_page'],
                    'data': current_table['data'],
                    'row_count': current_table['row_count'],
                    'col_count': current_table['col_count']
                }
                merged.append(final_table)
                current_table = table.copy()
                current_table['start_page'] = table['page']
                current_table['end_page'] = table['page']
    
    if current_table is not None:
        final_table = {
            'page': current_table['start_page'],
            'data': current_table['data'],
            'row_count': current_table['row_count'],
            'col_count': current_table['col_count']
        }
        merged.append(final_table)
    
    return merged


def should_extract_table(section_id: str, normalized_id: str) -> bool:
    """Check if this section should have tables based on configuration."""
    section_num = normalized_id.split('.')[0]
    return section_num in SECTIONS_WITH_TABLES or normalized_id in SECTIONS_WITH_TABLES


def should_extract_image(section_id: str, normalized_id: str) -> bool:
    """Check if this section should have images based on configuration."""
    return normalized_id in SECTIONS_WITH_IMAGES or section_id in SECTIONS_WITH_IMAGES


def table_belongs_to_section(table_data: List[List[str]], section_id: str, normalized_id: str) -> bool:
    """Check if a table belongs to a specific section based on content markers."""
    section_num = normalized_id.split('.')[0]
    
    if section_num in TABLE_CONTENT_MARKERS:
        markers = TABLE_CONTENT_MARKERS[section_num]
        # Optimized: Check markers in table cells directly instead of converting entire table to string
        table_text_upper = ' '.join(
            ' '.join(str(cell).strip().upper() for cell in row if cell)
            for row in table_data
        )
        return any(marker in table_text_upper for marker in markers)
    
    return True  # Default: accept if no specific markers defined


def extract_sections(docs: List[Document], fitz_doc: fitz.Document, pdf_path: str) -> List[Dict[str, Any]]:
    """Extract CMPDI sections from the document with uniform processing."""
    sections = []
    seen_sections: Set[Tuple[str, int]] = set()
    
    # Open pdfplumber PDF once for table extraction (optimization)
    pdfplumber_doc = None
    if pdfplumber is not None:
        try:
            pdfplumber_doc = pdfplumber.open(pdf_path)
        except Exception as e:
            print(f"Warning: Could not open PDF with pdfplumber: {e}")
    
    try:
        # First pass: find all section headers
        all_headers = []
        for page_num, doc in enumerate(docs):
            page_text = doc.page_content
            headers = find_section_headers(page_text, page_num, seen_sections)
            all_headers.extend(headers)
        
        # Sort headers by page and line position
        all_headers.sort(key=lambda x: (x['page'], x['line_index']))
        
        # Second pass: Generic check for any missed sections (using configuration)
        for section_id, detection_config in SECTION_DETECTION_PATTERNS.items():
            normalized_id = normalize_section_id(section_id)
            section_found = any(
                h.get('section_id') == section_id or 
                normalize_section_id(h.get('section_id', '')) == normalized_id or
                h.get('section_id') == section_id.split('.')[0]
                for h in all_headers
            )
            
            if not section_found:
                pattern = detection_config.get("pattern")
                title_extract_pattern = detection_config.get("title_extract", pattern)
                
                for page_num, doc in enumerate(docs):
                    page_text = doc.page_content
                    lines = page_text.split('\n')
                    
                    for line_idx, line in enumerate(lines):
                        line_stripped = line.strip()
                        if re.match(pattern, line_stripped, re.IGNORECASE):
                            # Extract title using configured pattern
                            title_match = re.match(title_extract_pattern, line_stripped, re.IGNORECASE)
                            if title_match:
                                title = title_match.group(1).strip().rstrip(':')
                            else:
                                # Fallback: remove section number prefix
                                title = re.sub(r'^\d+\.?\s+', '', line_stripped, flags=re.IGNORECASE).strip().rstrip(':')
                            
                            if not title:
                                # Use default from CMPDI_SECTIONS if available
                                title = CMPDI_SECTIONS.get(normalized_id, CMPDI_SECTIONS.get(section_id, ""))
                            
                            if title and is_valid_section(section_id, title):
                                seen_sections.add((normalized_id, page_num))
                                all_headers.append({
                                    'section_id': normalized_id,
                                    'title': title,
                                    'line_index': line_idx,
                                    'page': page_num
                                })
                                break
                    # Check if we found it in this iteration
                    if any(h.get('section_id') == normalized_id for h in all_headers):
                        break
        
        # Re-sort after adding any missed sections
        all_headers.sort(key=lambda x: (x['page'], x['line_index']))
        
        # Remove duplicates using generic validation
        unique_headers = []
        seen_section_ids = set()
        
        for header in all_headers:
            normalized_id = normalize_section_id(header['section_id'])
            title = header['title']
            
            if normalized_id in seen_section_ids:
                continue
            
            # Generic validation - no section-specific logic
            if is_valid_section(normalized_id, title):
                unique_headers.append(header)
                seen_section_ids.add(normalized_id)
        
        all_headers = unique_headers
        
        # Third pass: extract content for each section (UNIFORM PROCESSING)
        for i, header in enumerate(all_headers):
            section_id = header['section_id']
            section_title = header['title']
            start_page = header['page']
            normalized_id = normalize_section_id(section_id)
            
            # Determine end page
            if i + 1 < len(all_headers):
                end_page = all_headers[i + 1]['page']
            else:
                end_page = len(docs) - 1
            
            # Extract content
            section_text_parts = []
            section_tables = []
            section_images = []
            
            for page_idx in range(start_page, min(end_page + 1, len(docs))):
                page_doc = docs[page_idx]
                page_fitz = fitz_doc[page_idx]
                page_text = page_doc.page_content
                lines = page_text.split('\n')
                
                # Find next section header on this page
                next_header_line_idx = len(lines)
                if i + 1 < len(all_headers):
                    next_header = all_headers[i + 1]
                    if next_header['page'] == page_idx:
                        next_header_line_idx = next_header['line_index']
                
                # Generic check: Look for any subsequent section headers in text
                # This ensures text extraction stops at the correct boundary
                for j in range(i + 1, len(all_headers)):
                    subsequent_header = all_headers[j]
                    if subsequent_header['page'] == page_idx:
                        # Found a subsequent section on this page - use it as boundary
                        if subsequent_header['line_index'] < next_header_line_idx:
                            next_header_line_idx = subsequent_header['line_index']
                        break
                
                # Extract text
                if page_idx == start_page:
                    header_line_idx = header['line_index']
                    start_line = header_line_idx + 1
                    end_line = min(next_header_line_idx, len(lines))
                    if start_line < end_line:
                        section_text_parts.append('\n'.join(lines[start_line:end_line]))
                elif page_idx == end_page:
                    end_line = min(next_header_line_idx, len(lines))
                    if end_line > 0:
                        section_text_parts.append('\n'.join(lines[:end_line]))
                else:
                    section_text_parts.append(page_text)
                
                # Determine if section owns this page
                next_section_starts_here = False
                if i + 1 < len(all_headers):
                    next_header = all_headers[i + 1]
                    if next_header['page'] == page_idx:
                        next_section_starts_here = True
                
                section_owns_page = (page_idx == start_page) or not next_section_starts_here
                
                # UNIFORM EXTRACTION: Use configuration to determine what to extract
                # Extract tables if configured for this section (optimized - reuse open PDF)
                if should_extract_table(section_id, normalized_id):
                    page_tables = extract_tables_from_page(pdfplumber_doc, page_idx)
                    for table in page_tables:
                        # Filter by content markers if configured
                        # For pages where next section starts, be more strict about filtering
                        if table_belongs_to_section(table, section_id, normalized_id):
                            # Additional check: if next section starts on this page, 
                            # only include table if it appears before the next section header
                            if next_section_starts_here:
                                # Check if table content suggests it belongs to this section
                                # by looking for section-specific markers in the table
                                table_text_upper = ' '.join(
                                    ' '.join(str(cell).strip().upper() for cell in row if cell)
                                    for row in table
                                )
                                section_markers = TABLE_CONTENT_MARKERS.get(normalized_id.split('.')[0], [])
                                if section_markers:
                                    has_marker = any(marker in table_text_upper for marker in section_markers)
                                    if not has_marker:
                                        continue  # Skip this table, likely belongs to next section
                            
                            section_tables.append({
                                'page': page_idx + 1,
                                'data': table,
                                'row_count': len(table),
                                'col_count': len(table[0]) if table else 0
                            })
                
                # Extract images if configured for this section (only from pages section owns)
                if section_owns_page and should_extract_image(section_id, normalized_id):
                    page_images = extract_images(page_fitz, page_idx)
                    section_images.extend(page_images)
            
            # Combine text
            section_text = '\n\n'.join(section_text_parts).strip()
            
            # Merge consecutive tables
            merged_tables = merge_consecutive_tables(section_tables)
            
            # Create section object
            section = {
                'section_id': normalized_id,
                'title': section_title,
                'text': section_text,
                'tables': merged_tables,
                'images': section_images,
                'start_page': start_page + 1,
                'end_page': min(end_page + 1, len(docs))
            }
            
            sections.append(section)
    
    finally:
        # Close pdfplumber document if opened
        if pdfplumber_doc is not None:
            try:
                pdfplumber_doc.close()
            except Exception:
                pass
    
    return sections


def assemble_output(
    pdf_path: str,
    sections: List[Dict[str, Any]],
    fitz_doc: fitz.Document
) -> Dict[str, Any]:
    """Assemble final JSON output with metadata and sections."""
    total_tables = sum(len(section['tables']) for section in sections)
    total_images = sum(len(section['images']) for section in sections)
    
    metadata = {
        'document_type': 'CMPDI FORM-I',
        'document_path': str(pdf_path),
        'document_name': Path(pdf_path).name,
        'total_pages': len(fitz_doc),
        'total_sections': len(sections),
        'total_tables': total_tables,
        'total_images': total_images,
        'extraction_date': datetime.now().isoformat()
    }
    
    return {
        'metadata': metadata,
        'sections': sections
    }


def process_cmpdi_document(pdf_path: str, output_json_path: Optional[str] = None) -> Dict[str, Any]:
    """Main function to process CMPDI FORM-I document."""
    print(f"\n{'='*60}")
    print(f"Processing CMPDI FORM-I Document: {pdf_path}")
    print(f"{'='*60}\n")
    
    print("Loading PDF...")
    docs, fitz_doc = load_pdf(pdf_path)
    print(f"Loaded {len(docs)} pages\n")
    
    print("Extracting sections...")
    sections = extract_sections(docs, fitz_doc, pdf_path)
    print(f"Found {len(sections)} sections\n")
    
    print("Assembling output...")
    output = assemble_output(pdf_path, sections, fitz_doc)
    
    if output_json_path:
        print(f"Saving JSON to {output_json_path}...")
        with open(output_json_path, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        print("JSON saved successfully\n")
    
    fitz_doc.close()
    return output


def print_summary(output: Dict[str, Any]):
    """Print a summary of extracted data."""
    metadata = output['metadata']
    sections = output['sections']
    
    print(f"\n{'='*60}")
    print("EXTRACTION SUMMARY")
    print(f"{'='*60}\n")
    
    print(f"Document Type: {metadata['document_type']}")
    print(f"Document: {metadata['document_name']}")
    print(f"Total Pages: {metadata['total_pages']}")
    print(f"Total Sections: {metadata['total_sections']}")
    print(f"Total Tables: {metadata['total_tables']}")
    print(f"Total Images: {metadata['total_images']}")
    
    print(f"\n{'='*60}")
    print("SECTIONS:")
    print(f"{'='*60}\n")
    
    for section in sections:
        print(f"[{section['section_id']}] {section['title']}")
        print(f"    Pages: {section['start_page']}-{section['end_page']}")
        print(f"    Text length: {len(section['text'])} characters")
        print(f"    Tables: {len(section['tables'])}")
        print(f"    Images: {len(section['images'])}")
        print()
    
    print(f"{'='*60}\n")


def main():
    """Main function to run the document processor."""
    if len(sys.argv) < 2:
        print("Usage: python document_processor.py <pdf_path> [output_json_path]")
        print("\nExample:")
        print("  python document_processor.py form1.pdf")
        print("  python document_processor.py form1.pdf output.json")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    output_json_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not Path(pdf_path).exists():
        print(f"Error: File not found: {pdf_path}")
        sys.exit(1)
    
    output = process_cmpdi_document(pdf_path, output_json_path)
    print_summary(output)


if __name__ == "__main__":
    main()
