"""Utility functions to extract financial data from parser output sections."""

from typing import Dict, Any, List, Optional
import re


def extract_financial_sections(parser_output: Dict[str, Any]) -> Dict[str, Any]:
    """Extract financial sections (9, 10, 11, 12, 13, 14, 15) from parser output.
    
    Args:
        parser_output: Full parser output dictionary
        
    Returns:
        Dictionary containing financial sections and extracted data
    """
    if not parser_output:
        print(f"DEBUG extract_financial_sections: parser_output is None or empty")
        return {}
    
    if not isinstance(parser_output, dict):
        print(f"DEBUG extract_financial_sections: parser_output is not a dict, type: {type(parser_output)}")
        return {}
    
    if "sections" not in parser_output:
        print(f"DEBUG extract_financial_sections: 'sections' key not found in parser_output")
        print(f"DEBUG extract_financial_sections: Available keys: {list(parser_output.keys())[:20]}")
        return {}
    
    sections = parser_output.get("sections", [])
    if not isinstance(sections, list):
        print(f"DEBUG extract_financial_sections: 'sections' is not a list, type: {type(sections)}")
        return {}
    
    print(f"DEBUG extract_financial_sections: Found {len(sections)} sections in parser_output")
    
    # Find financial sections
    section_9 = None  # Details of proposed outlay
    section_10 = None  # Phasing of fund requirement
    section_11 = None  # Outlay for land & building
    section_12 = None  # Justification for land & building
    section_13 = None  # Outlay for equipment
    section_14 = None  # Justification for equipment
    section_15 = None  # Outlay for consumable materials
    
    for section in sections:
        section_id = section.get("section_id", "")
        # Normalize section IDs (handle "9", "9.0", "10.0", etc.)
        normalized_id = normalize_section_id(section_id)
        
        if normalized_id == "9":
            section_9 = section
        elif normalized_id == "10":
            section_10 = section
        elif normalized_id == "11":
            section_11 = section
        elif normalized_id == "12":
            section_12 = section
        elif normalized_id == "13":
            section_13 = section
        elif normalized_id == "14":
            section_14 = section
        elif normalized_id == "15":
            section_15 = section
    
    return {
        "section_9": section_9,
        "section_10": section_10,
        "section_11": section_11,
        "section_12": section_12,
        "section_13": section_13,
        "section_14": section_14,
        "section_15": section_15,
    }


def normalize_section_id(section_id: str) -> str:
    """Normalize section ID to standard format."""
    if not section_id:
        return ""
    # Remove trailing .0 if present
    if section_id.endswith(".0"):
        return section_id[:-2]
    return section_id


def extract_budget_from_section_9(section_9: Dict[str, Any]) -> Dict[str, Any]:
    """Extract budget breakdown from section 9 tables and text.
    
    Args:
        section_9: Section 9 dictionary with tables and text
        
    Returns:
        Dictionary with budget_total and budget_breakdown
    """
    if not section_9:
        return {"budget_total": 0, "budget_breakdown": {}}
    
    budget_total = 0
    budget_breakdown = {}
    
    # Try to extract from tables first
    tables = section_9.get("tables", [])
    if tables:
        budget_data = parse_budget_table(tables[0])
        budget_total = budget_data.get("total", 0)
        budget_breakdown = budget_data.get("breakdown", {})
    
    # If no data from tables, try to extract from text
    if not budget_total:
        budget_data = extract_budget_from_text(section_9.get("text", ""))
        budget_total = budget_data.get("total", 0)
        budget_breakdown = budget_data.get("breakdown", {})
    
    return {
        "budget_total": budget_total,
        "budget_breakdown": budget_breakdown,
    }


def parse_budget_table(table: Dict[str, Any]) -> Dict[str, Any]:
    """Parse budget table to extract financial data.
    
    Args:
        table: Table dictionary with 'data' field containing rows
        
    Returns:
        Dictionary with total and breakdown
    """
    if not table or "data" not in table:
        return {"total": 0, "breakdown": {}}
    
    table_data = table["data"]
    if not table_data or len(table_data) < 3:
        return {"total": 0, "breakdown": {}}
    
    total = 0
    breakdown = {}
    
    # Look for total row (usually contains "Total" in first or second column)
    # Section 9 format: rows contain items like "9.3", "9.8", "9.11", "9.12" with totals
    for row in table_data:
        if not row or len(row) < 2:
            continue
        
        row_text = " ".join(str(cell) for cell in row if cell).upper()
        
        # Look for grand total or final total
        if "GRAND TOTAL" in row_text or "TOTAL (RS." in row_text:
            # Try to extract total from last numeric column
            for cell in reversed(row):
                if cell:
                    value = extract_number(str(cell))
                    if value > total:
                        total = value
                        break
        
        # Extract breakdown items (9.1 through 9.12)
        section_match = re.search(r'9\.(\d+)', row_text)
        if section_match:
            subsection = section_match.group(1)
            # Extract amount from last column
            for cell in reversed(row):
                if cell:
                    value = extract_number(str(cell))
                    if value > 0:
                        item_name = get_budget_item_name(subsection, row_text)
                        breakdown[item_name] = breakdown.get(item_name, 0) + value
                        break
    
    return {
        "total": total,
        "breakdown": breakdown,
    }


def get_budget_item_name(subsection: str, row_text: str) -> str:
    """Get budget item name from subsection number."""
    item_map = {
        "1": "land_building",
        "2": "equipment",
        "3": "total_capital",
        "4": "salaries",
        "5": "consumables",
        "6": "travel",
        "7": "pilot_trials",
        "8": "total_revenue",
        "9": "contingency",
        "10": "overhead",
        "11": "taxes",
        "12": "grand_total",
    }
    
    return item_map.get(subsection, f"item_{subsection}")


def extract_budget_from_text(text: str) -> Dict[str, Any]:
    """Extract budget information from section 9 text.
    
    Args:
        text: Section 9 text content
        
    Returns:
        Dictionary with total and breakdown
    """
    if not text:
        return {"total": 0, "breakdown": {}}
    
    total = 0
    breakdown = {}
    
    # Look for patterns like "Total (Rs. in lakhs)" followed by a number
    total_patterns = [
        r'Total.*?lakhs?.*?(\d+\.?\d*)',
        r'Grand Total.*?(\d+\.?\d*)',
        r'Total.*?Rs\.\s*(\d+\.?\d*)',
    ]
    
    for pattern in total_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = extract_number(match.group(1))
            if value > total:
                total = value
    
    return {
        "total": total,
        "breakdown": breakdown,
    }


def extract_equipment_costs(section_13: Dict[str, Any]) -> Dict[str, Any]:
    """Extract equipment costs from section 13.
    
    Args:
        section_13: Section 13 dictionary with tables and text
        
    Returns:
        Dictionary with equipment details and total cost
    """
    if not section_13:
        return {"total": 0, "items": []}
    
    total = 0
    items = []
    
    # Try to extract from tables
    tables = section_13.get("tables", [])
    if tables:
        for table in tables:
            table_data = table.get("data", [])
            if not table_data or len(table_data) < 2:
                continue
            
            # Skip header row
            for row in table_data[1:]:
                if not row or len(row) < 5:
                    continue
                
                # Last column should contain cost
                cost_str = str(row[-1]) if row[-1] else ""
                cost = extract_number(cost_str)
                
                if cost > 0:
                    item_name = str(row[1]) if len(row) > 1 else "Equipment"
                    items.append({
                        "name": item_name,
                        "cost": cost,
                    })
                    total += cost
    
    # If no table data, try to extract from text
    if not total:
        text = section_13.get("text", "")
        # Look for "Total Estimated Equipment Outlay"
        match = re.search(r'Total.*?Equipment.*?Outlay.*?(\d+\.?\d*)', text, re.IGNORECASE)
        if match:
            total = extract_number(match.group(1))
    
    return {
        "total": total,
        "items": items,
    }


def extract_number(text: str) -> float:
    """Extract numeric value from text, handling various formats.
    
    Args:
        text: Text containing a number
        
    Returns:
        Extracted number as float
    """
    if not text:
        return 0.0
    
    # Remove common prefixes and clean up
    text = text.strip()
    text = re.sub(r'[^\d.]', '', text)  # Remove non-numeric except decimal point
    
    try:
        # Handle cases like "G0.00" where G is a typo
        text = text.replace('G', '')
        return float(text)
    except (ValueError, AttributeError):
        return 0.0


def build_financial_context(financial_sections: Dict[str, Any]) -> str:
    """Build a comprehensive financial context string from all financial sections.
    
    Args:
        financial_sections: Dictionary with all financial sections
        
    Returns:
        Formatted string with all financial information
    """
    context_parts = []
    
    # Section 9 - Budget details
    section_9 = financial_sections.get("section_9")
    if section_9:
        context_parts.append("=== DETAILS OF PROPOSED OUTLAY (Section 9) ===")
        context_parts.append(f"Title: {section_9.get('title', 'N/A')}")
        context_parts.append(f"Text: {section_9.get('text', '')[:500]}")
        if section_9.get("tables"):
            context_parts.append(f"Contains {len(section_9['tables'])} table(s)")
    
    # Section 10 - Phasing
    section_10 = financial_sections.get("section_10")
    if section_10:
        context_parts.append("\n=== PHASING OF FUND REQUIREMENT (Section 10) ===")
        context_parts.append(section_10.get("text", ""))
    
    # Section 11 - Land & Building
    section_11 = financial_sections.get("section_11")
    if section_11:
        context_parts.append("\n=== OUTLAY FOR LAND & BUILDING (Section 11) ===")
        context_parts.append(section_11.get("text", ""))
    
    # Section 13 - Equipment
    section_13 = financial_sections.get("section_13")
    if section_13:
        context_parts.append("\n=== OUTLAY FOR EQUIPMENT (Section 13) ===")
        context_parts.append(f"Title: {section_13.get('title', 'N/A')}")
        context_parts.append(section_13.get("text", "")[:500])
        if section_13.get("tables"):
            context_parts.append(f"Contains {len(section_13['tables'])} table(s)")
    
    # Section 12 - Justification for Land & Building
    section_12 = financial_sections.get("section_12")
    if section_12:
        context_parts.append("\n=== JUSTIFICATION FOR LAND & BUILDING (Section 12) ===")
        context_parts.append(section_12.get("text", ""))
    
    # Section 14 - Equipment Justification
    section_14 = financial_sections.get("section_14")
    if section_14:
        context_parts.append("\n=== JUSTIFICATION FOR EQUIPMENT (Section 14) ===")
        context_parts.append(section_14.get("text", ""))
    
    # Section 15 - Consumable Materials
    section_15 = financial_sections.get("section_15")
    if section_15:
        context_parts.append("\n=== OUTLAY FOR CONSUMABLE MATERIALS (Section 15) ===")
        context_parts.append(f"Title: {section_15.get('title', 'N/A')}")
        context_parts.append(section_15.get("text", ""))
        if section_15.get("tables"):
            context_parts.append(f"Contains {len(section_15['tables'])} table(s)")
    
    return "\n".join(context_parts)

