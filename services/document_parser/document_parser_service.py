"""Document parser service - wraps the CMPDI FORM-I document parser."""

from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

try:
    from .parser import process_cmpdi_document
except ImportError as e:
    print(f"Warning: Could not import document parser: {e}")
    process_cmpdi_document = None


class DocumentParserService:
    """Service for parsing CMPDI FORM-I documents."""
    
    @staticmethod
    def parse_document(pdf_path: str, output_json_path: Optional[str] = None) -> Dict[str, Any]:
        """Parse a CMPDI FORM-I document.
        
        Args:
            pdf_path: Path to the PDF file
            output_json_path: Optional path to save the JSON output
            
        Returns:
            Dictionary containing parsed document structure
        """
        if process_cmpdi_document is None:
            raise ImportError("Document parser is not available. Please ensure all dependencies are installed.")
        
        pdf_path_obj = Path(pdf_path)
        if not pdf_path_obj.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        # Process the document
        output = process_cmpdi_document(str(pdf_path), output_json_path)
        
        # Add processing metadata
        output["parser_metadata"] = {
            "parsed_at": datetime.utcnow().isoformat(),
            "pdf_path": str(pdf_path),
            "parser_version": "1.0.0"
        }
        
        return output
    
    @staticmethod
    def is_available() -> bool:
        """Check if the document parser is available."""
        return process_cmpdi_document is not None

