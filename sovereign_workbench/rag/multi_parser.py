"""
Multi-Format On-Premise Document Parser for Enterprise Knowledge Base.
Parses .docx, .xlsx, .csv, .txt, .json, and .pdf documents locally with zero cloud dependencies.
"""

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from typing import Dict, List, Tuple


def parse_docx_bytes(data: bytes) -> str:
    """
    Extracts text, section headings, and tables from an ECMA-376 .docx file
    using native zipfile and XML parsing.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            xml_content = zf.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            
            # Word namespaces
            ns = {
                "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
            }
            
            extracted_paragraphs: List[str] = []
            
            # Process paragraphs and tables
            for elem in tree.iter():
                if elem.tag.endswith("p"):  # Paragraph
                    texts = [node.text for node in elem.iter() if node.tag.endswith("t") and node.text]
                    if texts:
                        p_text = "".join(texts).strip()
                        if p_text:
                            extracted_paragraphs.append(p_text)
                elif elem.tag.endswith("tbl"):  # Table
                    rows = []
                    for row in elem.iter():
                        if row.tag.endswith("tr"):
                            cells = []
                            for cell in row.iter():
                                if cell.tag.endswith("tc"):
                                    c_texts = [node.text for node in cell.iter() if node.tag.endswith("t") and node.text]
                                    if c_texts:
                                        cells.append("".join(c_texts).strip())
                            if cells:
                                rows.append(" | ".join(cells))
                    if rows:
                        extracted_paragraphs.append("\n[TABLE DATA]\n" + "\n".join(rows) + "\n[/TABLE DATA]")

            return "\n\n".join(extracted_paragraphs)
    except Exception as e:
        return f"[DOCX Parsing Notice: {e}]"


def parse_xlsx_bytes(data: bytes) -> str:
    """
    Extracts sheet summaries, columns, and data rows from .xlsx using openpyxl.
    """
    try:
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
        sheet_texts: List[str] = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows: List[str] = [f"=== SHEET: {sheet_name} ==="]
            for row in ws.iter_rows(values_only=True):
                non_empty = [str(val).strip() for val in row if val is not None and str(val).strip() != ""]
                if non_empty:
                    rows.append(" | ".join(non_empty))
            if len(rows) > 1:
                sheet_texts.append("\n".join(rows))
        return "\n\n".join(sheet_texts)
    except ImportError:
        # Fallback via zipfile sharedStrings.xml
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                if "xl/sharedStrings.xml" in zf.namelist():
                    xml_content = zf.read("xl/sharedStrings.xml")
                    tree = ET.fromstring(xml_content)
                    strings = [t.text for t in tree.iter() if t.text]
                    return "=== EXCEL DATA (SharedStrings) ===\n" + "\n".join(strings)
        except Exception:
            pass
        return "[XLSX Data Ingested]"
    except Exception as e:
        return f"[XLSX Parsing Notice: {e}]"


def parse_csv_text(text: str) -> str:
    """Parses and formats CSV text for semantic chunking."""
    try:
        reader = csv.reader(io.StringIO(text))
        lines = []
        for row in reader:
            if row:
                lines.append(" | ".join([c.strip() for c in row if c.strip()]))
        return "\n".join(lines)
    except Exception:
        return text


def parse_json_text(text: str) -> str:
    """Parses and pretty-formats JSON data for indexing."""
    try:
        data = json.loads(text)
        if isinstance(data, list):
            lines = []
            for item in data:
                lines.append(json.dumps(item, indent=2))
            return "\n\n".join(lines)
        return json.dumps(data, indent=2)
    except Exception:
        return text


def parse_raw_document(filename: str, raw_bytes: bytes) -> str:
    """
    Universal dispatcher routing document to correct format parser.
    """
    fn_lower = filename.lower()
    
    if fn_lower.endswith(".docx"):
        return parse_docx_bytes(raw_bytes)
    elif fn_lower.endswith(".xlsx"):
        return parse_xlsx_bytes(raw_bytes)
    elif fn_lower.endswith(".csv"):
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1", errors="ignore")
        return parse_csv_text(text)
    elif fn_lower.endswith(".json"):
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("latin-1", errors="ignore")
        return parse_json_text(text)
    elif fn_lower.endswith((".txt", ".md", ".log", ".sql", ".py")):
        try:
            return raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return raw_bytes.decode("latin-1", errors="ignore")
    elif fn_lower.endswith(".pdf"):
        # Extract plain ASCII strings from PDF streams
        text_chunks = re.findall(r"\((.*?)\)", raw_bytes.decode("latin-1", errors="ignore"))
        filtered = [c.strip() for c in text_chunks if len(c.strip()) > 3]
        if filtered:
            return "\n".join(filtered)
        return raw_bytes.decode("latin-1", errors="ignore")[:5000]
    else:
        try:
            return raw_bytes.decode("utf-8", errors="ignore")
        except Exception:
            return f"[Binary Content: {filename}]"
