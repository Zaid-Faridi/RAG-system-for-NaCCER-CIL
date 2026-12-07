"""
PDF to Section-wise JSON Converter using LlamaParse

Parses PDF and organizes content into structured JSON by sections
"""

import json
import re
import os
import sys
from pathlib import Path
from typing import List, Dict, Any

# LlamaParse API Key (set LLAMA_CLOUD_API_KEY in environment)
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY", "")

# Import LlamaParse SDK
try:
    from llama_cloud_services import LlamaParse
except ImportError:
    try:
        from llama_parse import LlamaParse
    except ImportError as e:
        print(f"❌ Error: Could not import LlamaParse. {e}")
        print("\nPlease ensure llama-parse is installed:")
        print("  pip install llama-parse")
        print("\nNote: If you're using Python 3.14, you may need to use Python 3.13")
        print("  due to Pydantic V1 compatibility issues.")
        sys.exit(1)

class PDFToJSONConverter:
    def __init__(self, api_key=None):
        """Initialize the converter with LlamaParse"""
        self.api_key = api_key or LLAMA_CLOUD_API_KEY
        os.environ["LLAMA_CLOUD_API_KEY"] = self.api_key
        
        self.parser = LlamaParse(
            api_key=self.api_key,
            max_pages=100,
            parse_mode="parse_page_with_agent",
            model="openai-gpt-4-1-mini",
            high_res_ocr=True,
            adaptive_long_table=True,
            outlined_table_extraction=True,
            output_tables_as_HTML=True,
            precise_bounding_box=True,
        )
    
    def parse_markdown_to_sections(self, markdown_text: str) -> List[Dict[str, Any]]:
        """
        Parse markdown text into sections based on headers
        
        Args:
            markdown_text: Markdown formatted text
            
        Returns:
            List of section dictionaries
        """
        sections = []
        current_section = None
        lines = markdown_text.split('\n')
        
        for line in lines:
            # Check for different heading levels
            heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
            
            if heading_match:
                # Save previous section if exists
                if current_section:
                    sections.append(current_section)
                
                # Start new section
                level = len(heading_match.group(1))
                title = heading_match.group(2).strip()
                
                current_section = {
                    "level": level,
                    "title": title,
                    "content": [],
                    "subsections": [],
                    "tables": [],
                    "images": [],
                    "lists": []
                }
            
            elif current_section is not None:
                # Add content to current section
                stripped_line = line.strip()
                
                if stripped_line:
                    # Detect tables (markdown table format)
                    if '|' in stripped_line and not stripped_line.startswith('!'):
                        if not current_section.get('_in_table'):
                            current_section['_in_table'] = True
                            current_section['_table_buffer'] = []
                        current_section['_table_buffer'].append(stripped_line)
                    
                    # Detect images
                    elif stripped_line.startswith('!['):
                        image_match = re.match(r'!\[(.*?)\]\((.*?)\)', stripped_line)
                        if image_match:
                            current_section['images'].append({
                                "alt_text": image_match.group(1),
                                "path": image_match.group(2)
                            })
                    
                    # Detect lists
                    elif re.match(r'^[\*\-\+]\s+', stripped_line) or re.match(r'^\d+\.\s+', stripped_line):
                        if not current_section.get('_in_list'):
                            current_section['_in_list'] = True
                            current_section['_list_buffer'] = []
                        current_section['_list_buffer'].append(stripped_line)
                    
                    # Regular content
                    else:
                        # Finalize table if we were in one
                        if current_section.get('_in_table'):
                            current_section['tables'].append(
                                self._parse_markdown_table(current_section['_table_buffer'])
                            )
                            del current_section['_table_buffer']
                            current_section['_in_table'] = False
                        
                        # Finalize list if we were in one
                        if current_section.get('_in_list'):
                            current_section['lists'].append(
                                self._parse_markdown_list(current_section['_list_buffer'])
                            )
                            del current_section['_list_buffer']
                            current_section['_in_list'] = False
                        
                        current_section['content'].append(stripped_line)
        
        # Add the last section
        if current_section:
            # Finalize any open table or list
            if current_section.get('_in_table'):
                current_section['tables'].append(
                    self._parse_markdown_table(current_section['_table_buffer'])
                )
            if current_section.get('_in_list'):
                current_section['lists'].append(
                    self._parse_markdown_list(current_section['_list_buffer'])
                )
            
            # Clean up temporary fields
            current_section = {k: v for k, v in current_section.items() 
                             if not k.startswith('_')}
            sections.append(current_section)
        
        return sections
    
    def _parse_markdown_table(self, table_lines: List[str]) -> Dict[str, Any]:
        """Parse markdown table into structured format"""
        if len(table_lines) < 2:
            return {"rows": []}
        
        # Extract headers
        headers = [h.strip() for h in table_lines[0].split('|') if h.strip()]
        
        # Skip separator line, parse data rows
        rows = []
        for line in table_lines[2:]:
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if cells:
                row = {headers[i]: cells[i] if i < len(cells) else "" 
                       for i in range(len(headers))}
                rows.append(row)
        
        return {
            "headers": headers,
            "rows": rows
        }
    
    def _parse_markdown_list(self, list_lines: List[str]) -> List[str]:
        """Parse markdown list into array"""
        items = []
        for line in list_lines:
            # Remove list markers
            item = re.sub(r'^[\*\-\+]\s+', '', line)
            item = re.sub(r'^\d+\.\s+', '', item)
            items.append(item.strip())
        return items
    
    def organize_hierarchy(self, sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Organize flat sections into hierarchical structure"""
        if not sections:
            return []
        
        root_sections = []
        stack = []
        
        for section in sections:
            level = section['level']
            
            # Remove items from stack that are same or higher level
            while stack and stack[-1]['level'] >= level:
                stack.pop()
            
            if not stack:
                # Top level section
                root_sections.append(section)
            else:
                # Add as subsection to parent
                parent = stack[-1]
                parent['subsections'].append(section)
            
            stack.append(section)
        
        return root_sections
    
    def convert_pdf_to_json(self, pdf_path: str, output_path: str = None, 
                           hierarchical: bool = True) -> Dict[str, Any]:
        """
        Main function to convert PDF to section-wise JSON
        
        Args:
            pdf_path: Path to PDF file
            output_path: Path to save JSON (optional)
            hierarchical: If True, organize sections hierarchically
            
        Returns:
            Dictionary containing structured document data
        """
        print(f"📄 Parsing PDF: {pdf_path}")
        
        # Parse PDF to markdown using SDK
        result = self.parser.parse(pdf_path)
        # Get markdown documents
        markdown_documents = result.get_markdown_documents(split_by_page=False)
        # Combine all pages
        full_markdown = "\n\n".join([doc.text for doc in markdown_documents])
        num_pages = len(result.pages) if hasattr(result, 'pages') else len(markdown_documents)
        
        print("🔍 Extracting sections...")
        
        # Parse markdown into sections
        sections = self.parse_markdown_to_sections(full_markdown)
        
        # Organize hierarchy if requested
        if hierarchical:
            print("🌳 Building hierarchical structure...")
            sections = self.organize_hierarchy(sections)
        
        # Create final JSON structure
        result = {
            "document": {
                "source": pdf_path,
                "total_pages": num_pages,
                "total_sections": len(sections)
            },
            "sections": sections
        }
        
        # Save to file if path provided
        if output_path:
            print(f"💾 Saving to: {output_path}")
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            print("✅ Done!")
        
        return result


def main():
    """Example usage"""
    
    try:
        # Initialize converter
        converter = PDFToJSONConverter()
        
        # Input PDF file
        pdf_file ="liquidation of standing pillar at w-4 panel in jhanjra mine.pdf"
        if not Path(pdf_file).exists():
            print(f"❌ Error: {pdf_file} not found!")
            sys.exit(1)
        
        # Output JSON file
        
        output_file = "rpf22_sections.json"
        
        # Convert PDF to section-wise JSON
        result = converter.convert_pdf_to_json(
            pdf_path=pdf_file,
            output_path=output_file,
            hierarchical=True  # Set False for flat structure
        )
        
        # Print summary
        print(f"\n📊 Summary:")
        print(f"   Total sections: {result['document']['total_sections']}")
        print(f"   Total pages: {result['document']['total_pages']}")
        
        # Print first section as preview
        if result['sections']:
            print(f"\n📖 First section preview:")
            first_section = result['sections'][0]
            print(f"   Title: {first_section['title']}")
            print(f"   Level: {first_section['level']}")
            print(f"   Content lines: {len(first_section['content'])}")
            print(f"   Tables: {len(first_section['tables'])}")
            print(f"   Images: {len(first_section['images'])}")
            print(f"   Lists: {len(first_section['lists'])}")
            print(f"   Subsections: {len(first_section['subsections'])}")
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        if "Python 3.14" in str(e) or "pydantic" in str(e).lower() or "no validator found" in str(e):
            print("\n" + "="*60)
            print("Python 3.14 Compatibility Issue")
            print("="*60)
            print("LlamaParse SDK has compatibility issues with Python 3.14.")
            print("\nRecommended Solution:")
            print("1. Create a new virtual environment with Python 3.13:")
            print("   python3.13 -m venv .venv313")
            print("   source .venv313/bin/activate")
            print("   pip install -r requirements.txt")
            print("   python pdf_to_json_llamaparse.py")
            print("\n2. Or wait for llama-parse to release Python 3.14 support")
            print("="*60)
        sys.exit(1)

if __name__ == "__main__":
    main()