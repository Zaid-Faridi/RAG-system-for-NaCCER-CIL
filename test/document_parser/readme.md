# CMPDI FORM-I Document Parser

Extracts sections, tables, and images from CMPDI FORM-I proposal PDFs.

## Installation

```bash
pip install langchain-community pymupdf pdfplumber
```

## Usage

```bash
python document_parser.py <pdf_path> [output_json_path]
```

**Example:**
```bash
python document_parser.py form1.pdf
python document_parser.py form1.pdf output.json
```

## Output

JSON file containing:
- Document metadata
- Sections with text, tables, and images
- Section-wise extraction of tables and images
