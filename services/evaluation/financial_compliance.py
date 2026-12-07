"""Financial compliance checker with LLM reasoning and rule-based validation."""

from typing import Dict, Any, List, Optional
import json
import re
from html.parser import HTMLParser
from services.llm.vertex_ai_service import VertexAIService
from services.evaluation.utils.financial_extractor import (
    extract_financial_sections,
    normalize_section_id,
)


# Financial compliance rules structure
FINANCIAL_COMPLIANCE_RULES = {
    "form1_financial_compliance": {
        "capital_expenditure": {
            "land_building": {
                "rule": "Land & Building normally NOT funded; must be 0 unless exceptional approval.",
                "max_value": 0,
                "citation": ["4.8", "7.0"],
                "check": "value == 0"
            },
            "equipment": {
                "rules": [
                    "Equipment must be essential for R&D tasks.",
                    "No duplication of existing institutional equipment (requires Form-IA certification).",
                    "Must include specifications, quantity, cost, GST, installation, insurance.",
                    "Foreign exchange to be minimized."
                ],
                "checks": {
                    "has_specifications": True,
                    "has_quantity": True,
                    "has_cost_breakup": True,
                    "form_ia_no_duplication": True
                },
                "citation": ["4.8", "Annexure-IA", "4.9"]
            },
            "capital_total": {
                "rule": "9.3 must equal 9.1 + 9.2",
                "check": "capital_total == land_building + equipment",
                "citation": ["Form-1 Section 9.3"]
            }
        },
        "revenue_expenditure": {
            "salaries": {
                "rules": [
                    "Only project staff (JRF/SRF/RA/contractual) allowed.",
                    "Permanent staff salaries are NOT allowed.",
                    "SC/ST hiring norms required."
                ],
                "checks": {
                    "only_project_staff": True,
                    "no_permanent_staff_cost": True,
                    "has_sc_st_declaration": True
                },
                "citation": ["7.0", "4.9"]
            },
            "consumables": {
                "rules": [
                    "Consumables must directly support research activities.",
                    "Consumable list must be clearly itemized."
                ],
                "check": "all_items_are_research_specific",
                "citation": ["4.9"]
            },
            "travel": {
                "rules": [
                    "Maximum TA/DA per institute: ₹3,00,000.",
                    "Foreign travel NOT allowed.",
                    "If TA exceeds ₹3 lakh → justification mandatory."
                ],
                "limits": {
                    "max_ta": 300000,
                    "allow_foreign_travel": False
                },
                "checks": {
                    "ta_total <= max_ta": True,
                    "foreign_travel == 0": True,
                    "justification_if_exceeded": True
                },
                "citation": ["4.9"]
            },
            "workshops": {
                "rules": [
                    "Workshops/seminars: Max ₹50,000 per institution."
                ],
                "limits": {
                    "max_amount": 50000
                },
                "check": "workshop_cost <= max_amount",
                "citation": ["4.9"]
            },
            "revenue_total": {
                "rule": "9.8 must equal 9.4 + 9.5 + 9.6 + 9.7",
                "check": "revenue_total == salaries + consumables + travel + workshops",
                "citation": ["Form-1 Section 9.8"]
            },
            "contingency": {
                "rule": "Contingency must be ≤ 5% of revenue cost.",
                "max_percent": 5,
                "check": "contingency <= 0.05 * revenue_total",
                "citation": ["4.9"]
            },
            "overheads": {
                "rules": [
                    "Overheads ≤10% for educational institutions.",
                    "Overheads ≤8% for labs/PSUs."
                ],
                "check": "overhead_percent <= allowed_percent_by_institution_type",
                "citation": ["4.9"]
            },
            "taxes": {
                "rules": [
                    "GST/customs must be explicitly listed and included where applicable."
                ],
                "checks": {
                    "all_taxes_listed": True,
                    "tax_calculation_correct": True
                },
                "citation": ["Form-1 Section 9.11"]
            }
        },
        "grand_total": {
            "rule": "Grand Total (9.12) must equal 9.3 + 9.8 + 9.9 + 9.10 + 9.11",
            "check": "grand_total == capital_total + revenue_total + contingency + overheads + taxes",
            "citation": ["Form-1 Section 9.12"]
        },
        "phasing_of_funds": {
            "rules": [
                "Phasing must match milestones.",
                "Typical pattern: Year1 ~40%, Year2 ~35%, Year3 ~25% (flexible but must be logical)."
            ],
            "checks": {
                "phasing_matches_milestones": True,
                "no_front_loading_without_milestones": True
            },
            "citation": ["Section 10"]
        },
        "land_building_justification": {
            "rule": "If land/building requested (>0), strong justification must be provided.",
            "checks": {
                "justification_present": True,
                "fits_exceptional_case_category": True
            },
            "citation": ["4.8"]
        },
        "equipment_outlay": {
            "rules": [
                "Year-wise outlay provided.",
                "Specs, quantity, total cost included.",
                "No duplication (Form-IA certified).",
                "Imported items minimized."
            ],
            "checks": {
                "has_yearwise_breakup": True,
                "complete_specifications": True,
                "complete_justification": True,
                "form_ia_certified": True
            },
            "citation": ["Sections 13-14"]
        },
        "consumable_outlay": {
            "rules": [
                "Must align with research methodology.",
                "Year-wise breakup mandatory."
            ],
            "checks": {
                "yearwise_breakup_present": True,
                "items_linked_to_methodology": True
            },
            "citation": ["Section 15"]
        },
        "disallowed_items_check": {
            "rules": [
                "No foreign travel.",
                "No construction.",
                "No permanent staff salaries.",
                "No office furniture or general infrastructure.",
                "No honoraria.",
                "No non-R&D items."
            ],
            "checks": {
                "foreign_travel == 0": True,
                "construction_cost == 0": True,
                "permanent_staff_salary == 0": True,
                "furniture_cost == 0": True,
                "admin_items == 0": True,
                "non_rd_items == 0": True
            },
            "citation": ["7.0"]
        }
    }
}


class HTMLTableParser(HTMLParser):
    """Parser to extract table data from HTML strings."""
    
    def __init__(self):
        super().__init__()
        self.tables = []
        self.current_table = []
        self.current_row = []
        self.current_cell = ""
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.current_tag = None
        self.rowspan_stack = []  # For handling rowspan
        
    def handle_starttag(self, tag, attrs):
        self.current_tag = tag.lower()
        if tag.lower() == 'table':
            self.in_table = True
            self.current_table = []
        elif tag.lower() == 'tr':
            self.in_row = True
            self.current_row = []
        elif tag.lower() in ('thead', 'tbody', 'tfoot'):
            # These are structural elements, don't affect parsing
            pass
        elif tag.lower() in ('td', 'th'):
            self.in_cell = True
            self.current_cell = ""
            # Handle colspan
            colspan = 1
            for attr, value in attrs:
                if attr.lower() == 'colspan' and value.isdigit():
                    colspan = int(value)
            if colspan > 1:
                # Add empty cells for colspan
                for _ in range(colspan - 1):
                    self.current_row.append("")
    
    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if tag_lower in ('td', 'th'):
            self.in_cell = False
            self.current_row.append(self.current_cell.strip())
            self.current_cell = ""
        elif tag_lower == 'tr':
            if self.current_row:
                self.current_table.append(self.current_row)
            self.in_row = False
            self.current_row = []
        elif tag_lower == 'table':
            if self.current_table:
                self.tables.append(self.current_table)
            self.in_table = False
            self.current_table = []
        self.current_tag = None
    
    def handle_data(self, data):
        if self.in_cell:
            self.current_cell += data


class FinancialComplianceChecker:
    """Financial compliance checker with LLM reasoning and rule-based validation."""
    
    def __init__(self):
        self.llm_service = VertexAIService()
        self.llm = self.llm_service.get_llm()
    
    def _extract_html_tables_from_content(self, content: List[str]) -> List[Dict[str, Any]]:
        """Extract HTML tables from content array and convert to standard format.
        
        Args:
            content: List of content strings that may contain HTML table strings
                    (HTML may be split across multiple list items)
            
        Returns:
            List of table dictionaries in standard format {page, data: [[...]]}
        """
        tables = []
        if not content:
            return tables
        
        # Join content to reconstruct HTML (handles tables split across multiple items)
        html_content = "\n".join(str(item) for item in content)
        
        # Debug logging
        print(f"DEBUG _extract_html_tables_from_content: Checking content length: {len(html_content)}")
        print(f"DEBUG _extract_html_tables_from_content: Contains <table: {'<table' in html_content.lower()}")
        
        # Check if content contains HTML tables
        if "<table" not in html_content.lower():
            print("DEBUG _extract_html_tables_from_content: No <table tag found in content")
            return tables
        
        # Extract complete table HTML blocks (handle multiline tables)
        # Use non-greedy matching with DOTALL to capture full tables
        table_pattern = r'<table[^>]*>.*?</table>'
        table_blocks = re.findall(table_pattern, html_content, re.DOTALL | re.IGNORECASE)
        
        print(f"DEBUG _extract_html_tables_from_content: Found {len(table_blocks)} table block(s)")
        
        for idx, table_html in enumerate(table_blocks):
            parser = HTMLTableParser()
            try:
                parser.feed(table_html)
                if parser.tables:
                    # Convert to standard format
                    table_data = parser.tables[0]  # Take first table
                    if table_data:  # Only add non-empty tables
                        print(f"DEBUG _extract_html_tables_from_content: Parsed table {idx+1} with {len(table_data)} rows, {max(len(row) for row in table_data) if table_data else 0} cols")
                        if len(table_data) > 0:
                            print(f"DEBUG _extract_html_tables_from_content: First row sample: {table_data[0][:3] if len(table_data[0]) > 3 else table_data[0]}")
                        tables.append({
                            "page": None,  # HTML tables may not have page info
                            "data": table_data,
                            "row_count": len(table_data),
                            "col_count": max(len(row) for row in table_data) if table_data else 0,
                            "html": True  # Mark as HTML source
                        })
                else:
                    print(f"WARNING: Parser returned no tables for table block {idx+1}")
            except Exception as e:
                print(f"WARNING: Failed to parse HTML table {idx+1}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        return tables
    
    def _normalize_tables_in_section(self, section: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize section tables - handle both JSON and HTML formats.
        
        Args:
            section: Section dictionary that may have tables in JSON or HTML format
            
        Returns:
            Section with normalized tables in standard format
        """
        if not section:
            return section
        
        normalized_section = section.copy()
        
        # Check if section has HTML tables in content array
        content = section.get("content", [])
        if content and isinstance(content, list):
            html_tables = self._extract_html_tables_from_content(content)
            if html_tables:
                # If section already has tables, merge them
                existing_tables = normalized_section.get("tables", [])
                if existing_tables:
                    normalized_section["tables"] = existing_tables + html_tables
                else:
                    normalized_section["tables"] = html_tables
        
        # Also check if tables array contains HTML strings
        tables = normalized_section.get("tables", [])
        if tables:
            normalized_tables = []
            for table in tables:
                if isinstance(table, str):
                    # Table is an HTML string
                    parser = HTMLTableParser()
                    try:
                        parser.feed(table)
                        if parser.tables:
                            normalized_tables.append({
                                "page": None,
                                "data": parser.tables[0],
                                "row_count": len(parser.tables[0]),
                                "col_count": len(parser.tables[0][0]) if parser.tables[0] else 0,
                                "html": True
                            })
                    except Exception as e:
                        print(f"WARNING: Failed to parse HTML table string: {e}")
                elif isinstance(table, dict):
                    # Already in standard format, but check if it has HTML data
                    if "html" in table and table.get("html"):
                        # Parse HTML data
                        html_str = table.get("html", "")
                        parser = HTMLTableParser()
                        try:
                            parser.feed(html_str)
                            if parser.tables:
                                table["data"] = parser.tables[0]
                                table["html"] = True
                        except Exception as e:
                            print(f"WARNING: Failed to parse HTML from table dict: {e}")
                    # Ensure data exists
                    if "data" not in table:
                        table["data"] = []
                    normalized_tables.append(table)
                else:
                    normalized_tables.append(table)
            normalized_section["tables"] = normalized_tables
        
        return normalized_section
    
    def check_compliance(self, parser_output: Dict[str, Any]) -> Dict[str, Any]:
        """Check financial compliance using LLM reasoning + rule-based validation.
        
        Args:
            parser_output: Full parser output with sections (may contain HTML or JSON tables)
            
        Returns:
            Comprehensive compliance report with LLM reasoning and rule checks
        """
        # Step 1: Extract financial sections
        financial_sections = extract_financial_sections(parser_output)
        
        # Step 1.5: Normalize all sections to handle both HTML and JSON table formats
        normalized_financial_sections = {}
        for key, section in financial_sections.items():
            if section:
                normalized_financial_sections[key] = self._normalize_tables_in_section(section)
            else:
                normalized_financial_sections[key] = section
        
        # Step 2: Use LLM to reason about financial elements
        llm_financial_analysis = self._llm_reason_about_financials(normalized_financial_sections)
        
        # Step 3: Extract structured financial data from LLM analysis
        financial_data = self._extract_financial_data_from_llm(llm_financial_analysis, normalized_financial_sections)
        
        # Step 4: Apply rule-based compliance checks
        compliance_results = self._apply_compliance_rules(financial_data, normalized_financial_sections)
        
        # Step 5: Combine LLM reasoning with rule checks
        combined_results = self._combine_results(llm_financial_analysis, compliance_results, financial_data, normalized_financial_sections)
        
        return combined_results
    
    def _llm_reason_about_financials(self, financial_sections: Dict[str, Any]) -> Dict[str, Any]:
        """Use LLM to reason about financial elements and extract structured data."""
        
        # Build context from all financial sections
        context_parts = []
        
        section_order = [
            ("section_9", "Details of Proposed Outlay"),
            ("section_10", "Phasing of Fund Requirement"),
            ("section_11", "Outlay for Land & Building"),
            ("section_12", "Justification for Land & Building"),
            ("section_13", "Outlay for Equipment"),
            ("section_14", "Justification for Equipment"),
            ("section_15", "Outlay for Consumable Materials"),
        ]
        
        for section_key, section_title in section_order:
            section = financial_sections.get(section_key)
            if section:
                # Normalize tables (handle HTML and JSON formats)
                section = self._normalize_tables_in_section(section)
                
                context_parts.append(f"\n=== {section_title.upper()} (Section {section_key.split('_')[1]}) ===")
                context_parts.append(f"Title: {section.get('title', 'N/A')}")
                
                # Include full text (important for LLM reasoning)
                # Also check content array for text
                section_text = section.get("text", "")
                if not section_text:
                    content = section.get("content", [])
                    if content and isinstance(content, list):
                        # Filter out HTML table tags for text extraction
                        text_parts = []
                        for item in content:
                            if isinstance(item, str) and not item.strip().startswith("<table"):
                                text_parts.append(item)
                        section_text = "\n".join(text_parts)
                
                context_parts.append(f"Content:\n{section_text}")
                
                # Include table information if available
                tables = section.get("tables", [])
                
                if tables:
                    context_parts.append(f"\nContains {len(tables)} table(s):")
                    for i, table in enumerate(tables[:2], 1):  # First 2 tables
                        table_data = table.get("data", [])
                        if table_data:
                            context_parts.append(f"\nTable {i} (first 10 rows):")
                            for row in table_data[:10]:
                                if row:
                                    context_parts.append("  " + " | ".join(str(cell)[:50] for cell in row[:5]))
        
        financial_context = "\n".join(context_parts)
        
        # LLM prompt for financial reasoning
        json_structure = """{
    "capital_expenditure": {
        "land_building": {"amount": 0, "unit": "lakhs", "reasoning": "..."},
        "equipment": {"amount": 0, "has_specifications": false, "has_quantity": false, "reasoning": "..."},
        "capital_total": {"amount": 0, "reasoning": "..."}
    },
    "revenue_expenditure": {
        "salaries": {"amount": 0, "is_project_staff_only": true, "reasoning": "..."},
        "consumables": {"amount": 0, "is_research_specific": true, "reasoning": "..."},
        "travel": {"amount": 0, "is_within_limit": true, "has_foreign_travel": false, "reasoning": "..."},
        "workshops": {"amount": 0, "is_within_limit": true, "reasoning": "..."},
        "revenue_total": {"amount": 0, "reasoning": "..."},
        "contingency": {"amount": 0, "percent_of_revenue": 0, "is_within_limit": true, "reasoning": "..."},
        "overheads": {"amount": 0, "percent": 0, "institution_type": "educational/lab", "is_within_limit": true, "reasoning": "..."},
        "taxes": {"amount": 0, "all_listed": true, "reasoning": "..."}
    },
    "grand_total": {"amount": 0, "reasoning": "..."},
    "phasing": {
        "year1_percent": 0,
        "year2_percent": 0,
        "year3_percent": 0,
        "matches_milestones": true,
        "reasoning": "..."
    },
    "land_building_justification": {
        "has_justification": false,
        "justification_text": "",
        "reasoning": "..."
    },
    "equipment_details": {
        "has_yearwise_breakup": false,
        "has_specifications": false,
        "has_form_ia": false,
        "reasoning": "..."
    },
    "disallowed_items": {
        "foreign_travel": 0,
        "construction": 0,
        "permanent_staff": 0,
        "furniture": 0,
        "honoraria": 0,
        "non_rd_items": 0,
        "reasoning": "..."
    }
}"""
        
        prompt = f"""Analyze the financial proposal and extract all financial elements with reasoning.

FINANCIAL PROPOSAL DATA:
{financial_context}

Extract and reason about the following financial elements:

1. **Capital Expenditure:**
   - Land & Building (Section 9.1 / Section 11): Extract amount, check if it's 0
   - Equipment (Section 9.2 / Section 13): Extract total cost, check for specifications, quantity, cost breakup
   - Capital Total (Section 9.3): Verify it equals 9.1 + 9.2

2. **Revenue Expenditure:**
   - Salaries (Section 9.4): Extract amount, verify it's for project staff only (JRF/SRF/RA), not permanent staff
   - Consumables (Section 9.5 / Section 15): Extract total, verify items are research-specific
   - Travel/TA/DA (Section 9.6): Extract amount, check if it's ≤ ₹3,00,000 per institute, verify no foreign travel
   - Workshops/Seminars (Section 9.7): Extract amount, check if it's ≤ ₹50,000 per institution
   - Revenue Total (Section 9.8): Verify it equals 9.4 + 9.5 + 9.6 + 9.7

3. **Other Expenses:**
   - Contingency (Section 9.9): Extract amount, verify it's ≤ 5% of revenue total
   - Overheads (Section 9.10): Extract amount and percentage, verify it's ≤ 10% (educational) or ≤ 8% (labs/PSUs)
   - Taxes/GST (Section 9.11): Extract amount, verify all taxes are listed

4. **Grand Total:**
   - Grand Total (Section 9.12): Extract amount, verify it equals 9.3 + 9.8 + 9.9 + 9.10 + 9.11

5. **Phasing (Section 10):**
   - Extract year-wise phasing percentages
   - Verify if phasing matches milestones (if available)

6. **Disallowed Items:**
   - Check for foreign travel, construction, permanent staff salaries, furniture, honoraria, non-R&D items
   - All should be 0 or not present

7. **Justifications:**
   - Land & Building (Section 12): If amount > 0, check for strong justification
   - Equipment (Section 14): Check for complete justification and Form-IA certification mention

Return a JSON object with this structure:
{json_structure}

Focus on:
- Accurate extraction of amounts (all in lakhs of rupees)
- Logical reasoning about compliance
- Identifying any missing information
- Flagging potential issues"""

        try:
            response = self.llm.invoke(prompt)
            llm_output = response.content if hasattr(response, "content") else str(response)
            
            # Try to extract JSON from LLM response
            financial_data_json = self._extract_json_from_llm_response(llm_output)
            
            return {
                "llm_raw_response": llm_output,
                "extracted_data": financial_data_json,
            }
        except Exception as e:
            print(f"ERROR in LLM financial reasoning: {e}")
            import traceback
            traceback.print_exc()
            return {
                "llm_raw_response": f"Error: {str(e)}",
                "extracted_data": {},
            }
    
    def _extract_json_from_llm_response(self, llm_output: str) -> Dict[str, Any]:
        """Extract JSON from LLM response, handling markdown code blocks."""
        try:
            # Try to find JSON in markdown code block
            json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', llm_output, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
                return json.loads(json_str)
            
            # Try to find JSON object directly
            json_match = re.search(r'\{.*\}', llm_output, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                return json.loads(json_str)
            
            # Return empty dict if no JSON found
            return {}
        except Exception as e:
            print(f"WARNING: Could not parse JSON from LLM response: {e}")
            return {}
    
    def _extract_financial_data_from_llm(self, llm_analysis: Dict[str, Any], financial_sections: Dict[str, Any]) -> Dict[str, Any]:
        """Extract structured financial data combining LLM output and section parsing."""
        extracted_data = llm_analysis.get("extracted_data", {})
        
        # Fallback: Parse directly from sections if LLM extraction failed
        if not extracted_data:
            extracted_data = self._parse_financial_data_from_sections(financial_sections)
        
        return extracted_data
    
    def _parse_financial_data_from_sections(self, financial_sections: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback: Parse financial data directly from sections if LLM fails."""
        # This is a simplified parser - can be enhanced
        financial_data = {}
        
        # Extract from section 9 tables if available
        section_9 = financial_sections.get("section_9")
        if section_9:
            print(f"DEBUG _parse_financial_data_from_sections: Processing section_9")
            print(f"DEBUG _parse_financial_data_from_sections: section_9 has content: {bool(section_9.get('content'))}")
            print(f"DEBUG _parse_financial_data_from_sections: section_9 has tables: {bool(section_9.get('tables'))}")
            
            # Normalize tables (handle HTML and JSON formats)
            section_9 = self._normalize_tables_in_section(section_9)
            
            # Also check content array for HTML tables if no tables in tables array
            if not section_9.get("tables"):
                content = section_9.get("content", [])
                if content:
                    print(f"DEBUG _parse_financial_data_from_sections: Extracting HTML tables from content array (length: {len(content)})")
                    html_tables = self._extract_html_tables_from_content(content)
                    if html_tables:
                        print(f"DEBUG _parse_financial_data_from_sections: Extracted {len(html_tables)} HTML table(s)")
                        section_9["tables"] = html_tables
            
            tables = section_9.get("tables", [])
            if tables:
                print(f"DEBUG _parse_financial_data_from_sections: Found {len(tables)} table(s) in section_9, parsing first table")
                # Extract values from table
                financial_data = self._parse_section_9_table(tables[0])
                print(f"DEBUG _parse_financial_data_from_sections: Parsed financial_data keys: {list(financial_data.keys())}")
            else:
                print("DEBUG _parse_financial_data_from_sections: No tables found in section_9")
        
        # Also parse section 13 and 15 tables
        section_13 = financial_sections.get("section_13")
        if section_13:
            section_13 = self._normalize_tables_in_section(section_13)
            if not section_13.get("tables"):
                content = section_13.get("content", [])
                if content:
                    html_tables = self._extract_html_tables_from_content(content)
                    if html_tables:
                        section_13["tables"] = html_tables
        
        section_15 = financial_sections.get("section_15")
        if section_15:
            section_15 = self._normalize_tables_in_section(section_15)
            if not section_15.get("tables"):
                content = section_15.get("content", [])
                if content:
                    html_tables = self._extract_html_tables_from_content(content)
                    if html_tables:
                        section_15["tables"] = html_tables
        
        return financial_data
    
    def _parse_section_9_table(self, table: Dict[str, Any]) -> Dict[str, Any]:
        """Parse Section 9 budget table to extract all financial values.
        
        Handles both JSON format (with 'data' key) and HTML format tables.
        """
        financial_data = {
            "capital_expenditure": {},
            "revenue_expenditure": {},
            "grand_total": {},
        }
        
        if not table:
            return financial_data
        
        # Handle HTML table string
        if isinstance(table, str):
            parser = HTMLTableParser()
            try:
                parser.feed(table)
                if parser.tables:
                    table_data = parser.tables[0]
                else:
                    return financial_data
            except Exception as e:
                print(f"WARNING: Failed to parse HTML table string in _parse_section_9_table: {e}")
                return financial_data
        elif "data" in table:
            table_data = table.get("data", [])
        elif "html" in table:
            # Table has HTML content
            html_str = table.get("html", "")
            parser = HTMLTableParser()
            try:
                parser.feed(html_str)
                if parser.tables:
                    table_data = parser.tables[0]
                else:
                    return financial_data
            except Exception as e:
                print(f"WARNING: Failed to parse HTML in table dict: {e}")
                return financial_data
        else:
            return financial_data
        
        # Map of section numbers to data keys
        section_mapping = {
            "9.1": ("capital_expenditure", "land_building"),
            "9.2": ("capital_expenditure", "equipment"),
            "9.3": ("capital_expenditure", "capital_total"),
            "9.4": ("revenue_expenditure", "salaries"),
            "9.5": ("revenue_expenditure", "consumables"),
            "9.6": ("revenue_expenditure", "travel"),
            "9.7": ("revenue_expenditure", "workshops"),
            "9.8": ("revenue_expenditure", "revenue_total"),
            "9.9": ("revenue_expenditure", "contingency"),
            "9.10": ("revenue_expenditure", "overheads"),
            "9.11": ("revenue_expenditure", "taxes"),
            "9.12": ("grand_total", "amount"),
        }
        
        # Debug: Print table structure
        print(f"DEBUG _parse_section_9_table: Parsing table with {len(table_data)} rows")
        if table_data:
            print(f"DEBUG _parse_section_9_table: First few rows: {table_data[:3]}")
        
        for row in table_data:
            if not row:
                continue
            
            row_text = " ".join(str(cell) for cell in row if cell).upper()
            
            # Find section reference (e.g., "9.1", "9.2", "9.10", "9.12")
            # Process longer section numbers first to avoid partial matches (e.g., "9.10" before "9.1")
            matched = False
            
            # Sort section refs by length (longest first) then by numeric value
            sorted_refs = sorted(
                section_mapping.keys(),
                key=lambda x: (-len(x), float(x.split('.')[1]) if '.' in x and x.split('.')[1].isdigit() else 0)
            )
            
            for section_ref in sorted_refs:
                category, key = section_mapping[section_ref]
                
                # Check for section number match in first column (where section IDs typically are)
                # Also check row_text for the section reference
                first_cell = str(row[0]).strip() if row and len(row) > 0 else ""
                
                # Match section number in first cell or in row text
                # Use word boundaries to avoid partial matches (e.g., "9.1" matching "9.10")
                if first_cell == section_ref or \
                   (section_ref in row_text and 
                    (f" {section_ref} " in f" {row_text} " or 
                     row_text.startswith(section_ref + " ") or 
                     row_text.endswith(" " + section_ref))):
                    
                    # Extract amount from last numeric column (usually "Total" column)
                    amount = 0.0
                    # Try last column first (most likely to contain totals)
                    if len(row) > 0:
                        for cell in reversed(row):
                            if cell:
                                cell_str = str(cell).strip()
                                # Skip non-numeric cells like "Included in item costs above"
                                if cell_str and not any(word in cell_str.lower() for word in ['included', 'nil', 'na', 'n/a']):
                                    amount = self._extract_number(cell_str)
                                    if amount > 0:
                                        break
                    
                    if category not in financial_data:
                        financial_data[category] = {}
                    financial_data[category][key] = {"amount": amount}
                    print(f"DEBUG _parse_section_9_table: Found {section_ref} = {amount} in row: {first_cell} | {row_text[:100]}")
                    matched = True
                    break
            
            if not matched and row_text:
                # Debug unmatched rows that might contain financial data
                if any(char.isdigit() for char in row_text):
                    print(f"DEBUG _parse_section_9_table: Unmatched row (might contain financial data): {row_text[:150]}")
        
        return financial_data
    
    def _extract_number(self, text: str) -> float:
        """Extract numeric value from text, handling various formats."""
        if not text:
            return 0.0
        
        # Remove common prefixes and clean up
        text = str(text).strip()
        
        # Handle HTML entities and special characters
        text = text.replace('&amp;', '&').replace('&nbsp;', ' ')
        
        # Handle cases like "G0.00" where G is a typo (from test data)
        text = text.replace('G', '')
        
        # Remove currency symbols, commas, but keep decimal point and digits
        text = re.sub(r'[^\d.]', '', text)
        
        # Remove multiple decimal points (keep only the first one)
        if text.count('.') > 1:
            parts = text.split('.')
            text = parts[0] + '.' + ''.join(parts[1:])
        
        try:
            return float(text) if text else 0.0
        except (ValueError, AttributeError):
            return 0.0
    
    def _apply_compliance_rules(self, financial_data: Dict[str, Any], financial_sections: Dict[str, Any]) -> Dict[str, Any]:
        """Apply rule-based compliance checks on extracted financial data."""
        compliance_results = {
            "capital_expenditure": {},
            "revenue_expenditure": {},
            "grand_total": {},
            "phasing": {},
            "land_building_justification": {},
            "equipment_outlay": {},
            "disallowed_items": {},
            "overall_compliance_score": 1.0,
            "violations": [],
            "warnings": [],
        }
        
        rules = FINANCIAL_COMPLIANCE_RULES["form1_financial_compliance"]
        
        # Check capital expenditure
        cap_exp = financial_data.get("capital_expenditure", {})
        
        # Land & Building check
        land_building = cap_exp.get("land_building", {}).get("amount", 0)
        land_building_rule = rules["capital_expenditure"]["land_building"]
        if land_building > 0:
            violation = {
                "rule": land_building_rule["rule"],
                "value": land_building,
                "max_allowed": 0,
                "citation": land_building_rule["citation"],
                "severity": "high",
            }
            compliance_results["violations"].append(violation)
            # Check for justification
            section_12 = financial_sections.get("section_12")
            has_justification = section_12 and len(section_12.get("text", "")) > 100
            compliance_results["land_building_justification"] = {
                "has_justification": has_justification,
                "violates_rule": True,
                "justification_present": has_justification,
            }
        else:
            compliance_results["capital_expenditure"]["land_building"] = {
                "compliant": True,
                "value": 0,
            }
        
        # Equipment check
        equipment_amount = cap_exp.get("equipment", {}).get("amount", 0)
        equipment_checks = rules["capital_expenditure"]["equipment"]["checks"]
        section_13 = financial_sections.get("section_13")
        section_14 = financial_sections.get("section_14")
        
        has_specs = section_13 and len(section_13.get("text", "")) > 200
        has_form_ia = section_14 and "form-ia" in section_14.get("text", "").lower()
        
        compliance_results["capital_expenditure"]["equipment"] = {
            "amount": equipment_amount,
            "has_specifications": has_specs,
            "has_form_ia": has_form_ia,
            "compliant": has_specs and has_form_ia,
        }
        
        # Check revenue expenditure
        rev_exp = financial_data.get("revenue_expenditure", {})
        
        # Salaries check
        salaries_amount = rev_exp.get("salaries", {}).get("amount", 0)
        # Assume compliant unless LLM flags permanent staff
        compliance_results["revenue_expenditure"]["salaries"] = {
            "amount": salaries_amount,
            "compliant": True,  # LLM should verify this
        }
        
        # Travel check
        travel_amount = rev_exp.get("travel", {}).get("amount", 0)
        max_ta = rules["revenue_expenditure"]["travel"]["limits"]["max_ta"]
        travel_in_lakhs = travel_amount  # Assuming already in lakhs
        
        if travel_in_lakhs > (max_ta / 100000):  # Convert to lakhs
            violation = {
                "rule": f"Travel/TA/DA exceeds maximum of ₹{max_ta/100000:.1f} lakhs",
                "value": travel_in_lakhs,
                "max_allowed": max_ta / 100000,
                "severity": "medium",
            }
            compliance_results["violations"].append(violation)
        
        compliance_results["revenue_expenditure"]["travel"] = {
            "amount": travel_amount,
            "within_limit": travel_in_lakhs <= (max_ta / 100000),
        }
        
        # Contingency check
        contingency_amount = rev_exp.get("contingency", {}).get("amount", 0)
        revenue_total_amount = rev_exp.get("revenue_total", {}).get("amount", 0)
        
        if revenue_total_amount > 0:
            contingency_percent = (contingency_amount / revenue_total_amount) * 100
            max_percent = rules["revenue_expenditure"]["contingency"]["max_percent"]
            
            if contingency_percent > max_percent:
                violation = {
                    "rule": f"Contingency ({contingency_percent:.1f}%) exceeds maximum ({max_percent}%)",
                    "value": contingency_percent,
                    "max_allowed": max_percent,
                    "severity": "medium",
                }
                compliance_results["violations"].append(violation)
            
            compliance_results["revenue_expenditure"]["contingency"] = {
                "amount": contingency_amount,
                "percent": contingency_percent,
                "within_limit": contingency_percent <= max_percent,
            }
        
        # Calculate overall compliance score
        # More nuanced scoring based on violation severity
        violations = compliance_results.get("violations", [])
        violations_count = len(violations)
        
        # Count violations by severity
        high_severity_count = sum(1 for v in violations if v.get("severity") == "high" or v.get("severity") == "error")
        medium_severity_count = sum(1 for v in violations if v.get("severity") == "medium" or v.get("severity") == "warning")
        low_severity_count = sum(1 for v in violations if v.get("severity") == "low" or v.get("severity") == "info")
        
        # Weighted penalty: high violations are more severe
        total_penalty = (high_severity_count * 0.3) + (medium_severity_count * 0.15) + (low_severity_count * 0.05)
        
        # Start with perfect score and deduct penalties
        compliance_score = max(0.0, min(1.0, 1.0 - total_penalty))
        
        # If no violations, score is 1.0 (100%)
        if violations_count == 0:
            compliance_score = 1.0
        
        compliance_results["overall_compliance_score"] = compliance_score
        
        return compliance_results
    
    def _combine_results(
        self,
        llm_analysis: Dict[str, Any],
        compliance_results: Dict[str, Any],
        financial_data: Dict[str, Any],
        financial_sections: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Combine LLM reasoning with rule-based compliance checks."""
        
        return {
            "financial_data": financial_data,
            "llm_analysis": llm_analysis,
            "compliance_checks": compliance_results,
            "sections_processed": self._get_sections_processed(financial_data, financial_sections),
            "compliance_score": compliance_results.get("overall_compliance_score", 0.0),
            "violations": compliance_results.get("violations", []),
            "warnings": compliance_results.get("warnings", []),
        }
    
    def _get_sections_processed(self, financial_data: Dict[str, Any], financial_sections: Dict[str, Any] = None) -> Dict[str, Any]:
        """Get detailed list of sections that were processed."""
        sections = {}
        
        # Always include section 9 if capital expenditure data exists
        if financial_data.get("capital_expenditure"):
            section_9_info = {"found": True}
            if financial_sections and financial_sections.get("section_9"):
                section_9 = financial_sections["section_9"]
                section_9_info["title"] = section_9.get("title", "Details of Proposed Outlay")
                section_9_info["has_tables"] = len(section_9.get("tables", [])) > 0
                section_9_info["has_text"] = len(section_9.get("text", "")) > 0
            sections["section_9"] = section_9_info
        
        # Section 10 - Phasing
        if financial_data.get("phasing"):
            section_10_info = {"found": True}
            if financial_sections and financial_sections.get("section_10"):
                section_10 = financial_sections["section_10"]
                section_10_info["title"] = section_10.get("title", "Phasing of Fund Requirement")
                section_10_info["has_text"] = len(section_10.get("text", "")) > 0
            sections["section_10"] = section_10_info
        
        # Section 11 - Land & Building
        land_building = financial_data.get("capital_expenditure", {}).get("land_building", {}).get("amount", 0)
        section_11_info = {"found": land_building is not None}
        if financial_sections and financial_sections.get("section_11"):
            section_11 = financial_sections["section_11"]
            section_11_info["title"] = section_11.get("title", "Outlay for Land & Building")
            section_11_info["amount"] = land_building
        sections["section_11"] = section_11_info
        
        # Section 12 - Land & Building Justification
        if land_building is not None:
            section_12_info = {"found": False}
            if financial_sections and financial_sections.get("section_12"):
                section_12 = financial_sections["section_12"]
                section_12_info = {
                    "found": True,
                    "title": section_12.get("title", "Justification for Land & Building"),
                    "has_text": len(section_12.get("text", "")) > 0,
                }
            sections["section_12"] = section_12_info
        
        # Section 13 - Equipment
        equipment_amount = financial_data.get("capital_expenditure", {}).get("equipment", {}).get("amount", 0)
        if equipment_amount is not None:
            section_13_info = {"found": True, "equipment_total": equipment_amount}
            if financial_sections and financial_sections.get("section_13"):
                section_13 = financial_sections["section_13"]
                section_13_info["title"] = section_13.get("title", "Outlay for Equipment")
                section_13_info["has_tables"] = len(section_13.get("tables", [])) > 0
                section_13_info["has_text"] = len(section_13.get("text", "")) > 0
            sections["section_13"] = section_13_info
        
        # Section 14 - Equipment Justification
        if equipment_amount is not None:
            section_14_info = {"found": False}
            if financial_sections and financial_sections.get("section_14"):
                section_14 = financial_sections["section_14"]
                section_14_info = {
                    "found": True,
                    "title": section_14.get("title", "Justification for Equipment"),
                    "has_text": len(section_14.get("text", "")) > 0,
                }
            sections["section_14"] = section_14_info
        
        # Section 15 - Consumables
        consumables_amount = financial_data.get("revenue_expenditure", {}).get("consumables", {}).get("amount", 0)
        if consumables_amount is not None:
            section_15_info = {"found": True, "consumables_total": consumables_amount}
            if financial_sections and financial_sections.get("section_15"):
                section_15 = financial_sections["section_15"]
                section_15_info["title"] = section_15.get("title", "Outlay for Consumable Materials")
                section_15_info["has_tables"] = len(section_15.get("tables", [])) > 0
                section_15_info["has_text"] = len(section_15.get("text", "")) > 0
            sections["section_15"] = section_15_info
        
        return sections

