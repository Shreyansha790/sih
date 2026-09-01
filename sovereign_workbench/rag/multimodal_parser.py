"""
Layout-Aware PDF and Scanned Document Intelligence Parser.
Extracts structural headings, tables, inspection fields, and metadata locally with 0 external egress.
"""

import io
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from sovereign_workbench.common.schemas import (
    ExtractedField,
    OCRScanResponse,
    DocumentChunk,
)
from sovereign_workbench.rag.chunking import HierarchicalChunker
from sovereign_workbench.common.errors import DocumentParsingError
from sovereign_workbench.common.logger import get_logger

logger = get_logger("rag_multimodal_parser")

try:
    import pypdf
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


class LayoutAwarePDFParser:
    """
    Layout-aware PDF parsing engine that extracts reading order, tables,
    and hierarchical section headings while stripping recurring headers and footers.
    """

    def __init__(self, chunker: Optional[HierarchicalChunker] = None):
        self.chunker = chunker or HierarchicalChunker()

    def parse_pdf(self, file_path_or_bytes: Any, doc_id: str, doc_name: str) -> List[DocumentChunk]:
        """
        Parses a PDF file into structural DocumentChunks.
        """
        # Check if input is direct text content (e.g. Markdown or raw text) rather than PDF file path
        if isinstance(file_path_or_bytes, str) and (not os.path.exists(file_path_or_bytes) or "\n" in file_path_or_bytes):
            # Clean common headers and footers from text content
            cleaned_lines = []
            for line in file_path_or_bytes.splitlines():
                stripped = line.strip()
                if re.match(r"^Page \d+(?: of \d+)?$", stripped, re.IGNORECASE):
                    continue
                if re.match(r"^Confidential - Internal Use Only$", stripped, re.IGNORECASE):
                    continue
                cleaned_lines.append(line)
            return self.chunker.chunk_document("\n".join(cleaned_lines), doc_id=doc_id, doc_name=doc_name)

        if not HAS_PYPDF:
            logger.warning("pypdf not installed. Falling back to raw text stream reader.")
            if isinstance(file_path_or_bytes, (str, os.PathLike)) and os.path.exists(file_path_or_bytes):
                with open(file_path_or_bytes, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
            elif isinstance(file_path_or_bytes, bytes):
                content = file_path_or_bytes.decode("utf-8", errors="ignore")
            else:
                content = str(file_path_or_bytes)
            return self.chunker.chunk_document(content, doc_id=doc_id, doc_name=doc_name)

        try:
            if isinstance(file_path_or_bytes, (str, os.PathLike)):
                reader = pypdf.PdfReader(file_path_or_bytes)
            elif isinstance(file_path_or_bytes, bytes):
                reader = pypdf.PdfReader(io.BytesIO(file_path_or_bytes))
            else:
                reader = pypdf.PdfReader(file_path_or_bytes)

            all_chunks: List[DocumentChunk] = []
            for page_idx, page in enumerate(reader.pages):
                page_num = page_idx + 1
                raw_text = page.extract_text() or ""
                
                # Strip common header / footer noise (e.g. "Page X of Y", repeated copyright)
                cleaned_lines = []
                for line in raw_text.splitlines():
                    stripped = line.strip()
                    if re.match(r"^Page \d+(?: of \d+)?$", stripped, re.IGNORECASE):
                        continue
                    if re.match(r"^Confidential - Internal Use Only$", stripped, re.IGNORECASE):
                        continue
                    cleaned_lines.append(line)

                page_text = "\n".join(cleaned_lines)
                if page_text.strip():
                    page_chunks = self.chunker.chunk_document(
                        text=page_text,
                        doc_id=doc_id,
                        doc_name=doc_name,
                        page_number=page_num,
                    )
                    all_chunks.extend(page_chunks)

            return all_chunks
        except Exception as e:
            logger.error(f"Error parsing PDF '{doc_name}': {e}")
            raise DocumentParsingError(f"Failed to parse PDF document: {e}")


class ScannedDocumentParser:
    """
    Multimodal OCR and form parser for scanned engineering inspection reports.
    Extracts key parameters (Asset ID, Wall Thickness, Pressure, Verdict) and tabular measurements.
    """

    def __init__(self):
        # Known engineering field patterns
        self.field_patterns = {
            "asset_id": re.compile(r"(?:Asset\s*(?:ID|#|Serial|Tag)|Serial\s*(?:Number|#|No))\s*[:=]\s*([A-Za-z0-9\-_]+)", re.IGNORECASE),
            "inspection_date": re.compile(r"(?:Inspection\s*Date|Date\s*of\s*Audit|Date)\s*[:=]\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{2}-[A-Za-z]{3}-\d{4})", re.IGNORECASE),
            "inspector_id": re.compile(r"(?:Inspector(?:\s*Name|\s*ID)?|Auditor)\s*[:=]\s*([A-Za-z0-9\.\s#\-_]+?)(?=\n|$|,)", re.IGNORECASE),
            "wall_thickness_nominal": re.compile(r"(?:Nominal\s*Wall\s*Thickness|Nominal\s*Thickness|t_nom)\s*[:=]\s*([\d\.]+)\s*(?:mm|in)?", re.IGNORECASE),
            "wall_thickness_measured": re.compile(r"(?:Measured\s*Wall\s*Thickness|Actual\s*Thickness|t_act|Minimum\s*Measured)\s*[:=]\s*([\d\.]+)\s*(?:mm|in)?", re.IGNORECASE),
            "hydrostatic_pressure": re.compile(r"(?:Hydrostatic\s*Pressure|Test\s*Pressure|Operating\s*Pressure)\s*[:=]\s*([\d\.]+)\s*(?:bar|psi|MPa)?", re.IGNORECASE),
            "corrosion_rate": re.compile(r"(?:Corrosion\s*Rate|CR)\s*[:=]\s*([\d\.]+)\s*(?:mm/yr|mpy)?", re.IGNORECASE),
            "verdict": re.compile(r"(?:Overall\s*Verdict|Inspection\s*Status|Audit\s*Result|Verdict)\s*[:=]\s*(PASS|FAIL|CONDITIONAL|APPROVED|REJECTED)", re.IGNORECASE),
        }

    def parse_scanned_text(self, text: str, doc_id: str = "SCAN_001") -> OCRScanResponse:
        """
        Extracts structured fields and tables from scanned text or OCR transcript.
        """
        start_time = time.time()
        extracted_fields: List[ExtractedField] = []

        for field_name, pattern in self.field_patterns.items():
            match = pattern.search(text)
            if match:
                val = match.group(1).strip()
                extracted_fields.append(
                    ExtractedField(
                        field_name=field_name,
                        field_value=val,
                        confidence=0.95,
                    )
                )

        # Extract markdown or space-aligned tables
        tables: List[List[List[str]]] = []
        current_table: List[List[str]] = []

        lines = text.splitlines()
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("|") and stripped.endswith("|"):
                # Markdown table row
                cells = [c.strip() for c in stripped.split("|")[1:-1]]
                if any(c for c in cells):
                    # Skip markdown separator row like |---|---|
                    if not all(set(c).issubset({"-", ":", " "}) for c in cells):
                        current_table.append(cells)
            elif "\t" in stripped:
                # TSV row
                cells = [c.strip() for c in stripped.split("\t") if c.strip()]
                if len(cells) >= 2:
                    current_table.append(cells)
            else:
                if current_table:
                    if len(current_table) >= 2:
                        tables.append(current_table)
                    current_table = []

        if current_table and len(current_table) >= 2:
            tables.append(current_table)

        proc_time = (time.time() - start_time) * 1000.0
        return OCRScanResponse(
            doc_id=doc_id,
            raw_text=text,
            extracted_fields=extracted_fields,
            tables=tables,
            processing_time_ms=proc_time,
        )


class SyntheticScanGenerator:
    """
    Deterministic synthetic generator for engineering inspection reports,
    simulating scan noise, metadata, and tabular measurements for tests.
    """

    @staticmethod
    def generate_synthetic_inspection_report(
        asset_id: str = "PMP-702-HX",
        nominal_wall_mm: float = 12.0,
        measured_wall_mm: float = 9.2,
        pressure_bar: float = 142.5,
        corrosion_rate_mm_yr: float = 0.35,
        date: str = "2026-08-25",
        inspector: str = "J. Doe (ID #8821)",
        verdict: str = "CONDITIONAL",
    ) -> str:
        """
        Returns a formatted synthetic engineering scan report with tables and metadata.
        """
        return f"""
================================================================================
           SOVEREIGN INDUSTRIAL FACILITY - NON-DESTRUCTIVE TESTING REPORT
================================================================================
Document Ref: NDT-RPT-2026-09
Inspection Date: {date}
Asset ID: {asset_id}
Equipment Type: High-Pressure Feedwater Pipe Spool
Inspector: {inspector}
Inspection Standard: SOP-NDT-2024 (Section 4.2 Ultrasonic Wall Thickness)

--------------------------------------------------------------------------------
1. TEST PARAMETERS & MEASUREMENTS:
Nominal Wall Thickness: {nominal_wall_mm:.2f} mm
Measured Wall Thickness: {measured_wall_mm:.2f} mm
Hydrostatic Pressure: {pressure_bar:.1f} bar
Corrosion Rate: {corrosion_rate_mm_yr:.2f} mm/yr
Minimum Allowable Thickness (SOP-NDT-4.2.1): 7.50 mm

--------------------------------------------------------------------------------
2. MULTI-POINT ULTRASONIC TEST GRID READINGS:
| Point ID | Location Angle | Nominal (mm) | Measured (mm) | Loss (mm) | Status |
| PT-01    | 0 deg (Top)    | 12.00        | 9.80          | 2.20      | PASS   |
| PT-02    | 90 deg (East)  | 12.00        | 9.45          | 2.55      | PASS   |
| PT-03    | 180 deg (Bottom)| 12.00       | 9.20          | 2.80      | WARN   |
| PT-04    | 270 deg (West) | 12.00        | 9.55          | 2.45      | PASS   |

--------------------------------------------------------------------------------
3. INSPECTION SUMMARY & VERDICT:
Overall Verdict: {verdict}
Observations: Localized bottom-quadrant pitting corrosion observed.
Remaining allowable wall thickness margin: {(measured_wall_mm - 7.50):.2f} mm above retirement limit.
Estimated Remaining Life: {((measured_wall_mm - 7.50) / corrosion_rate_mm_yr):.1f} years.
================================================================================
"""
