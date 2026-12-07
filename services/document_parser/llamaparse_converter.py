"""Converter to transform LlamaParse output to normal parser format."""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import re


# CMPDI Section Definitions (from parser.py)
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

# Section keywords for matching (from parser.py)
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

# Page mapping for sections (as specified by user)
SECTION_PAGE_MAPPING = {
    "1": 1, "2": 1, "3": 1,
    "4": 2,
    "5": 3, "6": 3, "7": 3, "8": 3,
    "8.1": 4, "8.2": 4,
    "8.3": 5,
    "9": 6, "10": 6, "10.0": 6,
    "11": 7, "11.0": 7, "12": 7, "12.0": 7, "13": 7, "13.0": 7, "14": 7, "14.0": 7,
    "15": 8, "15.0": 8,
    "16": 9, "16.0": 9,
    "17": 10, "17.0": 10, "18": 10, "18.0": 10
}

# Sections that can contain tables
SECTIONS_WITH_TABLES = {"9", "11", "13", "11.0", "13.0"}

# Sections that can contain images
SECTIONS_WITH_IMAGES = {"8.3"}


def normalize_section_id(section_id: str) -> str:
    """Normalize section ID to standard format."""
    if re.match(r'^[1-9]$', section_id):
        return section_id
    if re.match(r'^1[0-8]$', section_id):
        return f"{section_id}.0"
    if re.match(r'^\d+\.\d+$', section_id):
        return section_id
    return section_id


def match_section_to_cmpdi_id(title: str, level: int) -> Optional[str]:
    """Match a section title to a CMPDI section ID based on keywords."""
    title_upper = title.upper().strip()
    
    # Remove common prefixes like "1.", "2.", etc.
    title_clean = re.sub(r'^\d+[\.\s]+', '', title_upper, flags=re.IGNORECASE)
    
    # Try to extract section number from title
    section_num_match = re.match(r'^(\d+\.?\d*)[\.\s:]+', title_upper)
    if section_num_match:
        potential_id = section_num_match.group(1)
        normalized_id = normalize_section_id(potential_id)
        
        # Check if this ID has keywords that match
        if normalized_id in SECTION_KEYWORDS:
            keywords = SECTION_KEYWORDS[normalized_id]
            if any(keyword in title_upper for keyword in keywords):
                return normalized_id
    
    # Try matching by keywords for all sections
    best_match = None
    best_score = 0
    
    for section_id, keywords in SECTION_KEYWORDS.items():
        score = sum(1 for keyword in keywords if keyword in title_upper)
        if score > best_score:
            best_score = score
            best_match = section_id
    
    if best_score > 0:
        return normalize_section_id(best_match)
    
    # Try to extract number from title and check if it's a valid section
    num_match = re.search(r'\b(\d+\.?\d*)\b', title_upper)
    if num_match:
        potential_id = normalize_section_id(num_match.group(1))
        if potential_id in CMPDI_SECTIONS:
            return potential_id
    
    return None


def get_page_for_section(section_id: str) -> int:
    """Get page number for a section based on mapping."""
    normalized_id = normalize_section_id(section_id)
    
    # Check exact match first
    if normalized_id in SECTION_PAGE_MAPPING:
        return SECTION_PAGE_MAPPING[normalized_id]
    
    # Check without normalization
    if section_id in SECTION_PAGE_MAPPING:
        return SECTION_PAGE_MAPPING[section_id]
    
    # For subsections, use parent section's page
    if '.' in normalized_id:
        parent_id = normalized_id.split('.')[0]
        if parent_id in SECTION_PAGE_MAPPING:
            return SECTION_PAGE_MAPPING[parent_id]
    
    # Default: return 1 if not found
    return 1


def convert_llamaparse_to_parser_format(llamaparse_output: Dict[str, Any], pdf_path: str) -> Dict[str, Any]:
    """
    Convert LlamaParse output format to normal parser format.
    
    LlamaParse format:
    {
        "document": {
            "source": "...",
            "total_pages": 10,
            "total_sections": 19
        },
        "sections": [
            {
                "level": 1,
                "title": "...",
                "content": ["..."],
                "subsections": [...],
                "tables": [...],
                "images": [...],
                "lists": [...]
            }
        ]
    }
    
    Normal parser format:
    {
        "metadata": {
            "document_type": "CMPDI FORM-I",
            "document_path": "...",
            "document_name": "...",
            "total_pages": 10,
            "total_sections": 21,
            "total_tables": 2,
            "total_images": 1,
            "extraction_date": "..."
        },
        "sections": [
            {
                "section_id": "1",
                "title": "...",
                "text": "...",
                "tables": [],
                "images": [],
                "start_page": 1,
                "end_page": 1
            }
        ]
    }
    """
    
    document_info = llamaparse_output.get("document", {})
    llamaparse_sections = llamaparse_output.get("sections", [])
    
    # Extract document metadata
    source = document_info.get("source", pdf_path)
    total_pages = document_info.get("total_pages", 0)
    total_sections = document_info.get("total_sections", len(llamaparse_sections))
    
    # Flatten hierarchical sections and convert
    converted_sections = []
    section_counter = 1
    total_tables = 0
    total_images = 0
    
    def process_section_recursive(section: Dict[str, Any], last_matched_id: Optional[str], section_id_map: Dict[str, Dict[str, Any]]) -> Optional[str]:
        """Process a single section recursively, merging unmatched sections into previous matched section.
        Returns: matched section ID if found, None otherwise.
        """
        nonlocal total_tables, total_images
        
        level = section.get("level", 1)
        title = section.get("title", "").strip()
        content_lines = section.get("content", [])
        subsections = section.get("subsections", [])
        tables = section.get("tables", [])
        images = section.get("images", [])
        lists = section.get("lists", [])
        
        # Match to CMPDI section ID
        cmpd_section_id = match_section_to_cmpdi_id(title, level)
        
        # If no match found, try to extract from title pattern
        if not cmpd_section_id:
            title_match = re.match(r'^(\d+\.?\d*)[\.\s:]+(.+)$', title, re.IGNORECASE)
            if title_match:
                potential_id = normalize_section_id(title_match.group(1))
                if potential_id in CMPDI_SECTIONS:
                    cmpd_section_id = potential_id
        
        # Process subsections first (they might match)
        for subsection in subsections:
            nested_matched = process_section_recursive(subsection, last_matched_id, section_id_map)
            if nested_matched:
                last_matched_id = nested_matched
        
        # If no match found, merge into previous section
        if not cmpd_section_id:
            if last_matched_id and last_matched_id in section_id_map:
                # Merge into previous matched section
                existing = section_id_map[last_matched_id]
                existing['_content_lines'].append(f"\n\n{title}")  # Add title as separator
                existing['_content_lines'].extend(content_lines)
                existing['_tables'].extend(tables)
                existing['_images'].extend(images)
                existing['_lists'].extend(lists)
            return last_matched_id
        
        # Found a match - create or update section
        if cmpd_section_id in section_id_map:
            # Merge with existing section
            existing = section_id_map[cmpd_section_id]
            existing['_content_lines'].extend(content_lines)
            existing['_tables'].extend(tables)
            existing['_images'].extend(images)
            existing['_lists'].extend(lists)
        else:
            # Create new section
            section_id_map[cmpd_section_id] = {
                'section_id': cmpd_section_id,
                'title': title,
                '_content_lines': content_lines.copy(),
                '_tables': tables.copy(),
                '_images': images.copy(),
                '_lists': lists.copy(),
            }
        
        return cmpd_section_id
    
    def flatten_sections(sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Flatten hierarchical sections and map to CMPDI section IDs."""
        nonlocal section_counter, total_tables, total_images
        
        section_id_map = {}  # Map CMPDI section IDs to sections
        last_matched_id = None
        
        # Process all sections sequentially
        for section in sections:
            matched_id = process_section_recursive(section, last_matched_id, section_id_map)
            if matched_id:
                last_matched_id = matched_id
        
        # Convert mapped sections to final format
        flat_sections = []
        for cmpd_id, section_data in section_id_map.items():
            content_lines = section_data['_content_lines']
            tables = section_data['_tables']
            images = section_data['_images']
            lists = section_data['_lists']
            
            # Initialize converted_tables for this section
            converted_tables = []
            
            # Extract HTML tables from content (LlamaParse stores tables as HTML in content)
            text_parts = []
            html_table_buffer = []
            in_table = False
            
            for line in content_lines:
                if not line or not line.strip():
                    continue
                
                stripped = line.strip()
                
                # Detect table start
                if stripped.startswith("<table>"):
                    in_table = True
                    html_table_buffer = [stripped]
                    continue
                
                # Collect table content
                if in_table:
                    html_table_buffer.append(stripped)
                    # Detect table end
                    if stripped.endswith("</table>"):
                        # Complete table found
                        table_html = "\n".join(html_table_buffer)
                        converted_tables.append({"html": table_html})
                        total_tables += 1
                        html_table_buffer = []
                        in_table = False
                    continue
                
                # Regular content (not in table)
                text_parts.append(stripped)
            
            # Handle any remaining table buffer (incomplete table)
            if html_table_buffer:
                table_html = "\n".join(html_table_buffer)
                converted_tables.append({"html": table_html})
                total_tables += 1
            
            # Add lists
            for list_items in lists:
                if isinstance(list_items, list):
                    for item in list_items:
                        if item and item.strip():
                            text_parts.append(f"• {item.strip()}")
                elif isinstance(list_items, str):
                    text_parts.append(f"• {list_items.strip()}")
            
            # Combine into single text
            section_text = "\n".join(text_parts)
            
            # Convert tables from tables array (if any)
            for table in tables:
                if isinstance(table, dict):
                    # Already in dict format
                    converted_tables.append(table)
                    total_tables += 1
                elif isinstance(table, str):
                    # HTML table string
                    converted_tables.append({"html": table})
                    total_tables += 1
            
            # Convert images
            converted_images = []
            for image in images:
                if isinstance(image, dict):
                    converted_images.append(image)
                    total_images += 1
                elif isinstance(image, str):
                    converted_images.append({"path": image})
                    total_images += 1
            
            # Get page number from mapping
            page_num = get_page_for_section(cmpd_id)
            start_page = page_num
            end_page = page_num
            
            # Use CMPDI section title if available, otherwise use parsed title
            final_title = CMPDI_SECTIONS.get(cmpd_id, section_data.get('title', ''))
            
            # Create converted section with proper CMPDI section ID
            converted_section = {
                "section_id": cmpd_id,
                "title": final_title,
                "text": section_text,
                "tables": converted_tables,
                "images": converted_images,
                "start_page": start_page,
                "end_page": end_page
            }
            
            flat_sections.append(converted_section)
            section_counter += 1
        
        return flat_sections
    
    # Flatten and convert all sections
    converted_sections = flatten_sections(llamaparse_sections)
    
    # Sort sections by section ID (to match expected order)
    def section_sort_key(section: Dict[str, Any]) -> Tuple[int, int]:
        """Sort by section number, handling decimal sections."""
        section_id = section.get("section_id", "0")
        parts = section_id.split(".")
        main = int(parts[0]) if parts[0].isdigit() else 999
        sub = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        return (main, sub)
    
    converted_sections.sort(key=section_sort_key)
    
    # Update section IDs to ensure proper numbering and update page numbers
    # Group sections by page and ensure proper ordering
    final_sections = []
    for i, section in enumerate(converted_sections):
        section_id = section.get("section_id", str(i + 1))
        normalized_id = normalize_section_id(section_id)
        
        # Ensure page numbers are correct
        page_num = get_page_for_section(normalized_id)
        section["start_page"] = page_num
        section["end_page"] = page_num
        
        # Ensure section_id is normalized
        section["section_id"] = normalized_id
        
        # Use CMPDI section title
        if normalized_id in CMPDI_SECTIONS:
            section["title"] = CMPDI_SECTIONS[normalized_id]
        
        final_sections.append(section)
    
    # Update total counts
    total_sections = len(final_sections)
    
    # Calculate total pages from section page mapping
    if final_sections:
        max_page = max(s.get("end_page", 1) for s in final_sections)
        total_pages = max(total_pages, max_page)
    
    # Create metadata (matching parser.py format exactly)
    metadata = {
        "document_type": "CMPDI FORM-I",
        "document_path": source,
        "document_name": source.split("/")[-1] if "/" in source else source,
        "total_pages": total_pages,
        "total_sections": total_sections,
        "total_tables": total_tables,
        "total_images": total_images,
        "extraction_date": datetime.utcnow().isoformat(),
        "parser_type": "llamaparse"  # Mark as LlamaParse parsed
    }
    
    # Create final output (matching parser.py format exactly)
    parser_output = {
        "metadata": metadata,
        "sections": final_sections
    }
    
    return parser_output

