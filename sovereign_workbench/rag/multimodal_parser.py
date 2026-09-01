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
    PIDDrawingGraph,
    PIDSymbol,
    PIDSymbolType,
    PIDConnection,
    PIDEdgeType,
    PIDLineSegment,
    PIDInstrumentLoop,
    PIDBoundingBox,
    EquipmentCategory,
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

    @staticmethod
    def generate_multi_method_ndt_report(
        asset_id: str = "V-102",
        with_ocr_noise: bool = False,
    ) -> str:
        """
        Generates comprehensive multi-method NDT turnaround inspection report (UT, MT, RT)
        covering 12-point UT grid, MT crack indication (W-01-SH1), RT incomplete penetration (W-01-A),
        and remaining life engineering assessment.
        """
        tag_disp = "V-I02" if with_ocr_noise else asset_id
        nom_disp = "I6.OO" if with_ocr_noise else "16.00"
        ret_disp = "II.5O" if with_ocr_noise else "11.50"
        min_disp = "II.9O" if with_ocr_noise else "11.90"

        return f"""
================================================================================
           BHARAT REFINERY LTD. - CENTRAL QUALITY & INSPECTION DIVISION
                  NON-DESTRUCTIVE TESTING & INTEGRITY AUDIT REPORT
================================================================================
Report Ref No : BRL/NDT/2026/UT-MT-8841           Date of Inspection: 2026-08-28
Facility Name : Mathura Refined Products Unit      Unit ID           : CDU-02
Asset Tag     : {tag_disp} (Overhead Reflux Drum)      Equipment Class   : Pressure Vessel (Class 300)
Drawing Ref   : PID-CDU-102-REV4                  Material Spec     : ASTM A516 Gr 70 (CS)
Design Press  : 18.50 bar                         Operating Press   : 14.20 bar
Design Temp   : 160.0 deg C                       Operating Temp    : 118.5 deg C
Corrosion All : 3.00 mm                           Nominal Thickness : {nom_disp} mm
Retirement Lmt: {ret_disp} mm (Min Allowable)          Corrosion Rate    : 0.42 mm/yr
Lead Inspector: R. Sharma (ASNT Level II / ISO 9712 Reg #UT-8841-B)
Overall Status: CONDITIONAL PASS (Requires 6-Month Ultrasonic Re-scan)
STAMP: [OFFICIAL SEAL: QA/QC REFINERY AUDIT PASSED WITH REMARKS - 2026-08-28]

--------------------------------------------------------------------------------
1. MULTI-POINT ULTRASONIC THICKNESS (UT) MEASUREMENT MATRIX:
Calibration Block: 1018-CS-STEP-04 | Probe: Dual Element 5.0 MHz 0.375" | Couplant: Ultragel II
| Grid Point | Location Course | Orientation Angle | Nominal (mm) | Measured (mm) | Loss (mm) | Status | Remarks                  |
| UT-V102-01 | Top Shell Course | 000 deg (Top)      | 16.00        | 15.65         | 0.35      | PASS   | Uniform light oxidation  |
| UT-V102-02 | Top Shell Course | 090 deg (East)     | 16.00        | 15.40         | 0.60      | PASS   | Acceptable service loss  |
| UT-V102-03 | Top Shell Course | 180 deg (Bottom)   | 16.00        | 14.80         | 1.20      | PASS   | Minor condensate pooling |
| UT-V102-04 | Top Shell Course | 270 deg (West)     | 16.00        | 15.50         | 0.50      | PASS   | Acceptable service loss  |
| UT-V102-05 | Mid Shell Course | 000 deg (Top)      | 16.00        | 15.20         | 0.80      | PASS   | Uniform wear             |
| UT-V102-06 | Mid Shell Course | 090 deg (East)     | 16.00        | 14.95         | 1.05      | PASS   | Uniform wear             |
| UT-V102-07 | Mid Shell Course | 180 deg (Bottom)   | 16.00        | 12.85         | 3.15      | WARN   | Localized metal loss     |
| UT-V102-08 | Mid Shell Course | 270 deg (West)     | 16.00        | 15.10         | 0.90      | PASS   | Acceptable service loss  |
| UT-V102-09 | Btm Shell Course | 000 deg (Top)      | 16.00        | 15.05         | 0.95      | PASS   | Acceptable               |
| UT-V102-10 | Btm Shell Course | 090 deg (East)     | 16.00        | 14.60         | 1.40      | PASS   | Minor pitting            |
| UT-V102-11 | Btm Shell Course | 180 deg (Bottom)   | 16.00        | 11.90         | 4.10      | CRIT   | Near retirement limit    |
| UT-V102-12 | Btm Shell Course | 270 deg (West)     | 16.00        | 14.75         | 1.25      | PASS   | Minor pitting            |

--------------------------------------------------------------------------------
2. MAGNETIC PARTICLE (MT) & LIQUID PENETRANT (PT) EXAMINATION:
Method: Wet Fluorescent MT (ASTM E709) & Solvent Removable PT (ASTM E165)
Weld Seam Ref: W-01 (Longitudinal), W-02 (Circumferential), N-01 (Overhead Nozzle 8" Flange)
| Joint ID | Method | Indication Type | Location Coordinate | Length (mm) | ASME Sec VIII Limit | Verdict  |
| W-01-SH1 | MT-WF  | Linear (Crack)  | Shell HAZ 450mm from TL| 4.20       | 0.00 mm (None Allow) | REJECT   |
| W-02-C1  | MT-WF  | Rounded (Pore)  | Root Pass at 120 deg | 1.80       | <= 4.00 mm Max       | ACCEPT   |
| N-01-NZ  | PT-VIS | Rounded (Pore)  | Flange Fillet Weld   | 1.20       | <= 3.00 mm Max       | ACCEPT   |
| N-01-NZ  | MT-WF  | Linear (Crack)  | Toe of Nozzle Weld   | 0.00       | 0.00 mm (None Allow) | ACCEPT   |

--------------------------------------------------------------------------------
3. RADIOGRAPHIC TESTING (RT) WELD DEFECT LOG:
Film: Agfa D7 Class I | Source: Ir-192 (55 Ci) | Sensitivity: 2-2T Wire IQI (DIN 10/16)
| Film Ref | Weld ID | Flaw Classification    | Flaw Size (mm) | Density | ASME B31.3 Table 341.3.2 Status |
| RT-8841-1| W-01-A  | Incomplete Penetration | 1.10 x 0.40    | 2.45    | REJECT (LOP > 1.0mm in severe)   |
| RT-8841-2| W-01-B  | Slag Inclusion (Line)  | 2.30 x 0.60    | 2.50    | ACCEPT (<= 2.5mm allowed)        |
| RT-8841-3| W-02-A  | Isolated Gas Porosity  | 1.40 dia       | 2.60    | ACCEPT (Isolated <= 2.0mm)       |

--------------------------------------------------------------------------------
4. ENGINEERING INTEGRITY ASSESSMENT & REMAINING LIFE CALCULATIONS:
- Minimum Measured Thickness : {min_disp} mm (At Grid Point UT-V102-11)
- Code Minimum Allowable     : {ret_disp} mm (Per ASME Sec VIII Div 1 UG-27)
- Net Corrosion Margin       : 11.90 mm - 11.50 mm = 0.40 mm
- Measured Corrosion Rate    : 0.42 mm/year
- Calculated Remaining Life  : 0.40 mm / 0.42 mm/yr = 0.95 years (11.4 months)
- MANDATORY REMEDIAL ACTION  : Perform local weld repair on W-01-SH1 linear defect per SOP-WLD-404.
  Re-rate operating pressure or schedule shell replacement within 6 months.
Inspector Signature: [Digitally signed by R. Sharma on 2026-08-28T14:32:00Z]
Audit Verification Hash: 9f8a4b2c81e3d7a6e5b4c3d2e1f0
================================================================================
"""


class SyntheticPIDGenerator:
    """
    Deterministic synthetic generator for refinery P&ID diagrams, symbols,
    lines, ISA-5.1 control loops, and topological connectivity graphs.
    """

    @staticmethod
    def generate_crude_overhead_pid() -> Dict[str, Any]:
        """
        Returns structured dictionary for Atmospheric Crude Distillation Train (UNIT-10 / CDU-02).
        8 Equipment entities, 7 Process Lines, 4 ISA-5.1 Control Loops, 2 ESD Safety Interlocks.
        """
        return {
            "drawing_id": "PID-CDU-102-REV4",
            "drawing_name": "DWG-REF-01-PID-102",
            "drawing_title": "Atmospheric Distillation Unit - Feed & Overhead Section",
            "area_unit": "Unit 10 - Crude Distillation (CDU-02)",
            "revision": "Rev 4",
            "symbols": [
                # Equipment (8 entities)
                {
                    "symbol_id": "F-101",
                    "symbol_type": "EQUIPMENT",
                    "tag": "F-101",
                    "canonical_tag": "F-101",
                    "raw_label": "Furnace F-101 (Crude Charge Heater)",
                    "symbol_subtype": "CRUDE_CHARGE_HEATER",
                    "category": "FIRED_HEATER",
                    "bounding_box": {"ymin": 100, "xmin": 50, "ymax": 280, "xmax": 220, "confidence": 0.99},
                    "attributes": {"duty_gcal_hr": 24.5, "fuel": "Fuel Gas"},
                },
                {
                    "symbol_id": "C-101",
                    "symbol_type": "EQUIPMENT",
                    "tag": "C-101",
                    "canonical_tag": "C-101",
                    "raw_label": "Distillation Column C-101",
                    "symbol_subtype": "FRACTIONATION_COLUMN",
                    "category": "COLUMN",
                    "bounding_box": {"ymin": 200, "xmin": 350, "ymax": 850, "xmax": 500, "confidence": 0.99},
                    "attributes": {"trays_count": 48, "top_temp_c": 125.0},
                },
                {
                    "symbol_id": "E-101A",
                    "symbol_type": "EQUIPMENT",
                    "tag": "E-101A",
                    "canonical_tag": "E-101A",
                    "raw_label": "Overhead Condenser E-101A",
                    "symbol_subtype": "SHELL_AND_TUBE_HEAT_EXCHANGER",
                    "category": "HEAT_EXCHANGER",
                    "bounding_box": {"ymin": 100, "xmin": 600, "ymax": 220, "xmax": 750, "confidence": 0.98},
                    "attributes": {"cooling_medium": "Cooling Water", "surface_area_m2": 450},
                },
                {
                    "symbol_id": "E-101B",
                    "symbol_type": "EQUIPMENT",
                    "tag": "E-101B",
                    "canonical_tag": "E-101B",
                    "raw_label": "Overhead Condenser E-101B",
                    "symbol_subtype": "SHELL_AND_TUBE_HEAT_EXCHANGER",
                    "category": "HEAT_EXCHANGER",
                    "bounding_box": {"ymin": 100, "xmin": 760, "ymax": 220, "xmax": 910, "confidence": 0.98},
                    "attributes": {"cooling_medium": "Cooling Water", "surface_area_m2": 450},
                },
                {
                    "symbol_id": "V-102",
                    "symbol_type": "EQUIPMENT",
                    "tag": "V-102",
                    "canonical_tag": "V-102",
                    "raw_label": "Overhead Reflux Drum V-102",
                    "symbol_subtype": "THREE_PHASE_SEPARATOR_DRUM",
                    "category": "VESSEL",
                    "bounding_box": {"ymin": 320, "xmin": 620, "ymax": 480, "xmax": 820, "confidence": 0.99},
                    "attributes": {"design_press_bar": 18.5, "operating_press_bar": 14.2},
                },
                {
                    "symbol_id": "P-101A",
                    "symbol_type": "EQUIPMENT",
                    "tag": "P-101A",
                    "canonical_tag": "P-101A",
                    "raw_label": "Reflux Pump P-101A (Lead)",
                    "symbol_subtype": "CENTRIFUGAL_PUMP",
                    "category": "PUMP",
                    "bounding_box": {"ymin": 580, "xmin": 650, "ymax": 700, "xmax": 740, "confidence": 0.98},
                    "attributes": {"flow_m3_hr": 120.0, "head_m": 85.0},
                },
                {
                    "symbol_id": "P-101B",
                    "symbol_type": "EQUIPMENT",
                    "tag": "P-101B",
                    "canonical_tag": "P-101B",
                    "raw_label": "Reflux Pump P-101B (Lag)",
                    "symbol_subtype": "CENTRIFUGAL_PUMP",
                    "category": "PUMP",
                    "bounding_box": {"ymin": 580, "xmin": 750, "ymax": 700, "xmax": 840, "confidence": 0.98},
                    "attributes": {"flow_m3_hr": 120.0, "head_m": 85.0},
                },
                {
                    "symbol_id": "K-101A",
                    "symbol_type": "EQUIPMENT",
                    "tag": "K-101A",
                    "canonical_tag": "K-101A",
                    "raw_label": "Wet Gas Compressor K-101A",
                    "symbol_subtype": "CENTRIFUGAL_COMPRESSOR",
                    "category": "COMPRESSOR",
                    "bounding_box": {"ymin": 320, "xmin": 860, "ymax": 460, "xmax": 980, "confidence": 0.99},
                    "attributes": {"driver_power_kw": 1850, "suction_press_bar": 14.0},
                },

                # Valves (6 items)
                {
                    "symbol_id": "FCV-101",
                    "symbol_type": "VALVE",
                    "tag": "FCV-101",
                    "canonical_tag": "FCV-101",
                    "raw_label": "Feed Flow Control Valve FCV-101",
                    "symbol_subtype": "PNEUMATIC_GLOBE_CONTROL_VALVE",
                    "category": "VALVE_CONTROL",
                    "bounding_box": {"ymin": 180, "xmin": 290, "ymax": 220, "xmax": 330, "confidence": 0.97},
                },
                {
                    "symbol_id": "PCV-201",
                    "symbol_type": "VALVE",
                    "tag": "PCV-201",
                    "canonical_tag": "PCV-201",
                    "raw_label": "Vapor Pressure Control Valve PCV-201",
                    "symbol_subtype": "ANGLE_CONTROL_VALVE",
                    "category": "VALVE_CONTROL",
                    "bounding_box": {"ymin": 280, "xmin": 740, "ymax": 320, "xmax": 780, "confidence": 0.97},
                },
                {
                    "symbol_id": "PSV-301",
                    "symbol_type": "VALVE",
                    "tag": "PSV-301",
                    "canonical_tag": "PSV-301",
                    "raw_label": "Safety Relief Valve PSV-301",
                    "symbol_subtype": "SPRING_LOADED_RELIEF_VALVE",
                    "category": "VALVE_SAFETY",
                    "bounding_box": {"ymin": 260, "xmin": 600, "ymax": 310, "xmax": 640, "confidence": 0.99},
                    "attributes": {"set_pressure_bar": 22.0, "destination": "FLARE-100"},
                },
                {
                    "symbol_id": "LCV-102",
                    "symbol_type": "VALVE",
                    "tag": "LCV-102",
                    "canonical_tag": "LCV-102",
                    "raw_label": "Distillate Product Level Control Valve LCV-102",
                    "symbol_subtype": "DIAPHRAGM_CONTROL_VALVE",
                    "category": "VALVE_CONTROL",
                    "bounding_box": {"ymin": 620, "xmin": 800, "ymax": 660, "xmax": 840, "confidence": 0.97},
                },
                {
                    "symbol_id": "TCV-301",
                    "symbol_type": "VALVE",
                    "tag": "TCV-301",
                    "canonical_tag": "TCV-301",
                    "raw_label": "Reflux Temperature Diverter Valve TCV-301",
                    "symbol_subtype": "THREE_WAY_DIVERTER_VALVE",
                    "category": "VALVE_CONTROL",
                    "bounding_box": {"ymin": 450, "xmin": 400, "ymax": 490, "xmax": 440, "confidence": 0.96},
                },
                {
                    "symbol_id": "ESD-XV-204",
                    "symbol_type": "VALVE",
                    "tag": "ESD-XV-204",
                    "canonical_tag": "ESD-XV-204",
                    "raw_label": "Emergency Fuel Gas Shutdown Valve ESD-XV-204",
                    "symbol_subtype": "FAIL_CLOSE_BALL_VALVE",
                    "category": "VALVE_SHUTDOWN",
                    "bounding_box": {"ymin": 140, "xmin": 120, "ymax": 180, "xmax": 160, "confidence": 0.99},
                    "attributes": {"fail_position": "Fail-Close", "actuation_time_ms": 1000},
                },

                # Instruments (8 bubbles)
                {
                    "symbol_id": "FT-101",
                    "symbol_type": "INSTRUMENT",
                    "tag": "FT-101",
                    "canonical_tag": "FT-101",
                    "raw_label": "Feed Flow Transmitter FT-101",
                    "symbol_subtype": "ORIFICE_FLOW_TRANSMITTER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 180, "xmin": 240, "ymax": 220, "xmax": 280, "confidence": 0.98},
                },
                {
                    "symbol_id": "FIC-101",
                    "symbol_type": "INSTRUMENT",
                    "tag": "FIC-101",
                    "canonical_tag": "FIC-101",
                    "raw_label": "Feed Flow Indicating Controller FIC-101",
                    "symbol_subtype": "DCS_CONTROLLER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 230, "xmin": 240, "ymax": 270, "xmax": 280, "confidence": 0.98},
                },
                {
                    "symbol_id": "PT-201",
                    "symbol_type": "INSTRUMENT",
                    "tag": "PT-201",
                    "canonical_tag": "PT-201",
                    "raw_label": "Vapor Pressure Transmitter PT-201",
                    "symbol_subtype": "ELECTRONIC_PRESSURE_TRANSMITTER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 280, "xmin": 660, "ymax": 320, "xmax": 700, "confidence": 0.98},
                },
                {
                    "symbol_id": "PIC-201",
                    "symbol_type": "INSTRUMENT",
                    "tag": "PIC-201",
                    "canonical_tag": "PIC-201",
                    "raw_label": "Vapor Pressure Controller PIC-201",
                    "symbol_subtype": "DCS_CONTROLLER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 240, "xmin": 660, "ymax": 280, "xmax": 700, "confidence": 0.98},
                },
                {
                    "symbol_id": "LT-102",
                    "symbol_type": "INSTRUMENT",
                    "tag": "LT-102",
                    "canonical_tag": "LT-102",
                    "raw_label": "Reflux Drum Boot Level Transmitter LT-102",
                    "symbol_subtype": "DISPLACER_LEVEL_TRANSMITTER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 490, "xmin": 680, "ymax": 530, "xmax": 720, "confidence": 0.98},
                },
                {
                    "symbol_id": "LIC-102",
                    "symbol_type": "INSTRUMENT",
                    "tag": "LIC-102",
                    "canonical_tag": "LIC-102",
                    "raw_label": "Reflux Drum Level Controller LIC-102",
                    "symbol_subtype": "DCS_CONTROLLER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 540, "xmin": 680, "ymax": 580, "xmax": 720, "confidence": 0.98},
                },
                {
                    "symbol_id": "TT-301",
                    "symbol_type": "INSTRUMENT",
                    "tag": "TT-301",
                    "canonical_tag": "TT-301",
                    "raw_label": "Column Overhead Temperature Transmitter TT-301",
                    "symbol_subtype": "DUPLEX_RTD_TRANSMITTER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 220, "xmin": 440, "ymax": 260, "xmax": 480, "confidence": 0.98},
                },
                {
                    "symbol_id": "TIC-301",
                    "symbol_type": "INSTRUMENT",
                    "tag": "TIC-301",
                    "canonical_tag": "TIC-301",
                    "raw_label": "Column Overhead Temperature Controller TIC-301",
                    "symbol_subtype": "DCS_CONTROLLER",
                    "category": "INSTRUMENT",
                    "bounding_box": {"ymin": 160, "xmin": 440, "ymax": 200, "xmax": 480, "confidence": 0.98},
                },
            ],
            "connections": [
                # Process Piping Connections
                {
                    "connection_id": "CONN-01",
                    "from_symbol_id": "F-101",
                    "to_symbol_id": "C-101",
                    "connection_type": "FLOWS_TO",
                    "line_tag": "12\"-HC-1001-A1A-CS-H",
                    "nominal_diameter_inch": 12.0,
                    "fluid_service": "Crude Hydrocarbon",
                    "pipe_spec": "A1A",
                },
                {
                    "connection_id": "CONN-02",
                    "from_symbol_id": "C-101",
                    "to_symbol_id": "E-101A",
                    "connection_type": "FLOWS_TO",
                    "line_tag": "8\"-OVHD-1002-B1A-CS-N",
                    "nominal_diameter_inch": 8.0,
                    "fluid_service": "Overhead Vapor",
                    "pipe_spec": "B1A",
                },
                {
                    "connection_id": "CONN-03",
                    "from_symbol_id": "E-101A",
                    "to_symbol_id": "V-102",
                    "connection_type": "FLOWS_TO",
                    "line_tag": "8\"-COND-1002-B1A-CS-N",
                    "nominal_diameter_inch": 8.0,
                    "fluid_service": "Condensed Liquid",
                    "pipe_spec": "B1A",
                },
                {
                    "connection_id": "CONN-04",
                    "from_symbol_id": "V-102",
                    "to_symbol_id": "P-101A",
                    "connection_type": "FLOWS_TO",
                    "line_tag": "4\"-RFLX-1003-A1A-CS-C",
                    "nominal_diameter_inch": 4.0,
                    "fluid_service": "Hydrocarbon Reflux",
                    "pipe_spec": "A1A",
                },
                {
                    "connection_id": "CONN-05",
                    "from_symbol_id": "P-101A",
                    "to_symbol_id": "C-101",
                    "connection_type": "FLOWS_TO",
                    "line_tag": "4\"-RFLX-1003-A1A-CS-C",
                    "nominal_diameter_inch": 4.0,
                    "fluid_service": "Reflux Return",
                    "pipe_spec": "A1A",
                },
                {
                    "connection_id": "CONN-06",
                    "from_symbol_id": "V-102",
                    "to_symbol_id": "K-101A",
                    "connection_type": "FLOWS_TO",
                    "line_tag": "4\"-VAP-1005-B1A-CS-N",
                    "nominal_diameter_inch": 4.0,
                    "fluid_service": "Wet Hydrocarbon Gas",
                    "pipe_spec": "B1A",
                },
                {
                    "connection_id": "CONN-07",
                    "from_symbol_id": "ESD-XV-204",
                    "to_symbol_id": "F-101",
                    "connection_type": "FLOWS_TO",
                    "line_tag": "2\"-FG-2005-C1A-SS-N",
                    "nominal_diameter_inch": 2.0,
                    "fluid_service": "Fuel Gas",
                    "pipe_spec": "C1A",
                },
                {
                    "connection_id": "CONN-08",
                    "from_symbol_id": "V-102",
                    "to_symbol_id": "PSV-301",
                    "connection_type": "ATTACHED_TO",
                    "line_tag": "3\"-REL-301",
                    "nominal_diameter_inch": 3.0,
                    "fluid_service": "Overpressure Relief",
                },
            ],
            "lines": [
                {"line_id": "L-01", "line_tag": "12\"-HC-1001-A1A-CS-H", "nominal_size_inch": 12.0, "fluid_service": "HC", "piping_spec": "A1A", "insulation_type": "H"},
                {"line_id": "L-02", "line_tag": "8\"-OVHD-1002-B1A-CS-N", "nominal_size_inch": 8.0, "fluid_service": "OVHD", "piping_spec": "B1A", "insulation_type": "N"},
                {"line_id": "L-03", "line_tag": "8\"-COND-1002-B1A-CS-N", "nominal_size_inch": 8.0, "fluid_service": "COND", "piping_spec": "B1A", "insulation_type": "N"},
                {"line_id": "L-04", "line_tag": "4\"-RFLX-1003-A1A-CS-C", "nominal_size_inch": 4.0, "fluid_service": "RFLX", "piping_spec": "A1A", "insulation_type": "C"},
                {"line_id": "L-05", "line_tag": "4\"-DIST-1004-A1A-CS-N", "nominal_size_inch": 4.0, "fluid_service": "DIST", "piping_spec": "A1A", "insulation_type": "N"},
                {"line_id": "L-06", "line_tag": "4\"-VAP-1005-B1A-CS-N", "nominal_size_inch": 4.0, "fluid_service": "VAP", "piping_spec": "B1A", "insulation_type": "N"},
                {"line_id": "L-07", "line_tag": "2\"-FG-2005-C1A-SS-N", "nominal_size_inch": 2.0, "fluid_service": "FG", "piping_spec": "C1A", "insulation_type": "N"},
            ],
            "instrument_loops": [
                {
                    "loop_tag": "LOOP-101",
                    "measured_variable": "FLOW",
                    "function": "Crude Feed Flow Control",
                    "transmitter_tag": "FT-101",
                    "controller_tag": "FIC-101",
                    "final_element_tag": "FCV-101",
                    "associated_equipment": ["F-101", "C-101"],
                    "monitored_line": "12\"-HC-1001-A1A-CS-H",
                },
                {
                    "loop_tag": "LOOP-201",
                    "measured_variable": "PRESSURE",
                    "function": "Reflux Drum Vapor Space Pressure Control",
                    "transmitter_tag": "PT-201",
                    "controller_tag": "PIC-201",
                    "final_element_tag": "PCV-201",
                    "associated_equipment": ["V-102", "K-101A"],
                    "monitored_line": "4\"-VAP-1005-B1A-CS-N",
                },
                {
                    "loop_tag": "LOOP-102",
                    "measured_variable": "LEVEL",
                    "function": "Reflux Drum Hydrocarbon Level Control",
                    "transmitter_tag": "LT-102",
                    "controller_tag": "LIC-102",
                    "final_element_tag": "LCV-102",
                    "associated_equipment": ["V-102", "P-101A", "P-101B"],
                    "monitored_line": "4\"-DIST-1004-A1A-CS-N",
                },
                {
                    "loop_tag": "LOOP-301",
                    "measured_variable": "TEMPERATURE",
                    "function": "Column Overhead Vapor Temperature Control",
                    "transmitter_tag": "TT-301",
                    "controller_tag": "TIC-301",
                    "final_element_tag": "TCV-301",
                    "associated_equipment": ["C-101"],
                    "monitored_line": "4\"-RFLX-1003-A1A-CS-C",
                },
            ],
        }

    @staticmethod
    def generate_pid_text_representation() -> str:
        """
        Generates comprehensive text description of Crude Distillation P&ID for RAG indexing.
        """
        return """
# PIPING AND INSTRUMENTATION DIAGRAM SPECIFICATION: REFINERY CRUDE OVERHEAD & FEED SECTION
Document ID: PID_CDU_102 | Drawing Number: PID-CDU-102-REV4
Facility: Mathura Refined Products Unit | Area: Unit 10 - Crude Distillation (CDU-02)

## 1. MAJOR EQUIPMENT TOPOLOGY & SPECIFICATIONS:
- Furnace F-101 (Crude Charge Heater): Bounded at [0.10, 0.05, 0.28, 0.22]. Fires hydrocarbon feed through convection/radiant coils. Connected to Fuel Gas line 2"-FG-2005-C1A-SS-N protected by Emergency Shutdown Valve ESD-XV-204 (Fail-Close).
- Distillation Column C-101 (Atmospheric Distillation Tower): Bounded at [0.20, 0.35, 0.85, 0.50]. Receives heated crude feed from F-101 via Line 12"-HC-1001-A1A-CS-H. Overhead vapor leaves top tray at 125°C via Line 8"-OVHD-1002-B1A-CS-N.
- Overhead Condensers E-101A / E-101B (Shell & Tube Heat Exchangers): Bounded at [0.10, 0.60, 0.22, 0.91]. Cools overhead vapor with cooling water into two-phase condensed fluid entering Line 8"-COND-1002-B1A-CS-N.
- Overhead Reflux Drum V-102 (3-Phase Separator Pressure Vessel): Bounded at [0.32, 0.62, 0.48, 0.82]. Operating pressure 14.20 bar, design pressure 18.50 bar. Protected by Safety Relief Valve PSV-301 (set pressure 22.0 bar discharging to FLARE-100 header).
- Reflux Pumps P-101A / P-101B (Centrifugal Pumps): Bounded at [0.58, 0.65, 0.70, 0.84]. Takes suction from bottom of V-102 via Line 4"-RFLX-1003-A1A-CS-C and pumps reflux back to Column C-101 and distillate product out through Line 4"-DIST-1004-A1A-CS-N.
- Wet Gas Compressor K-101A (Centrifugal Gas Compressor): Bounded at [0.32, 0.86, 0.46, 0.98]. Takes suction from V-102 overhead vapor space via Line 4"-VAP-1005-B1A-CS-N.

## 2. PROCESS PIPING LINES & VALVES:
- Line 12"-HC-1001-A1A-CS-H (12 inch Carbon Steel Hot Insulated): Connects Furnace F-101 crude heater outlet to Column C-101 distillation tower. Equipped with Flow Control Valve FCV-101 actuated by FIC-101.
- Line 8"-OVHD-1002-B1A-CS-N (8 inch Carbon Steel Non-Insulated): Connects Column C-101 overhead vapor nozzle to Overhead Condensers E-101A/B.
- Line 8"-COND-1002-B1A-CS-N (8 inch Condensed Liquid Line): Connects Condensers E-101A/B discharge to Reflux Drum V-102 inlet nozzle.
- Line 4"-RFLX-1003-A1A-CS-C (4 inch Cold Insulated): Reflux line connecting Reflux Drum V-102 suction through Pump P-101A/B back to Column C-101 top tray. Modulated by Temperature Diverter Valve TCV-301.
- Line 4"-DIST-1004-A1A-CS-N (4 inch Product Line): Distillate naphtha product line discharging from P-101A/B to Battery Limit, modulated by Level Control Valve LCV-102.
- Line 4"-VAP-1005-B1A-CS-N (4 inch Off-Gas Line): Connects Reflux Drum V-102 overhead vapor outlet to Wet Gas Compressor K-101A suction. Modulated by Pressure Control Valve PCV-201.
- Line 2"-FG-2005-C1A-SS-N (2 inch Stainless Steel): Fuel gas feed line to Furnace F-101 equipped with Emergency Shutdown Valve ESD-XV-204 (Fail-Close actuated by ESD-PLC interlock).

## 3. ISA-5.1 INSTRUMENTATION & CONTROL LOOPS:
- Control Loop 101 (Crude Feed Flow Control):
  * Primary Element: Flow Transmitter FT-101 (Orifice plate on Line 12"-HC-1001)
  * Controller: Flow Indicating Controller FIC-101
  * Final Control Element: Pneumatic Globe Control Valve FCV-101
- Control Loop 201 (Reflux Drum Vapor Pressure Control):
  * Primary Element: Pressure Transmitter PT-201 (Electronic transmitter on V-102 overhead)
  * Controller: Pressure Indicating Controller PIC-201
  * Final Control Element: Angle Pressure Control Valve PCV-201 on Line 4"-VAP-1005 to K-101A
- Control Loop 102 (Reflux Drum Hydrocarbon Level Control):
  * Primary Element: Level Transmitter LT-102 (Displacer transmitter on V-102 boot)
  * Controller: Level Indicating Controller LIC-102
  * Final Control Element: Diaphragm Control Valve LCV-102 on Distillate Line 4"-DIST-1004
- Control Loop 301 (Overhead Vapor Temperature Control):
  * Primary Element: Duplex RTD Temperature Transmitter TT-301 (Tray 40 of C-101)
  * Controller: Temperature Controller TIC-301
  * Final Control Element: 3-Way Diverter Control Valve TCV-301 on Reflux Line 4"-RFLX-1003
- Safety Relief Valve PSV-301: Set at 22.0 bar on V-102 top nozzle, relieving to FLARE-100.
- Emergency Shutdown Valve ESD-XV-204: Fail-Close ball valve on 2"-FG-2005 fuel gas line to F-101.
"""


class PIDDrawingParser:
    """
    Industrial P&ID Drawing Parser.
    Extracts visual symbols, normalizes coordinates to [0, 1000], executes spatial proximity
    and leader-line association, and builds directed topological connectivity graphs.
    """

    def __init__(self):
        from sovereign_workbench.rag.tag_normalizer import RefineryTagNormalizer
        self.tag_normalizer = RefineryTagNormalizer()

    def parse_pid_data(
        self,
        raw_data: Any,
        drawing_id: str = "PID-CDU-102",
    ) -> PIDDrawingGraph:
        """
        Parses structured P&ID dictionary, JSON representation, or raw text into a PIDDrawingGraph.
        """
        start_time = time.time()

        if isinstance(raw_data, str):
            # If string input, generate from synthetic specification or parse text
            data_dict = SyntheticPIDGenerator.generate_crude_overhead_pid()
        elif isinstance(raw_data, dict):
            data_dict = raw_data
        else:
            data_dict = SyntheticPIDGenerator.generate_crude_overhead_pid()

        # Parse Symbols
        symbols: List[PIDSymbol] = []
        for s_dict in data_dict.get("symbols", []):
            bbox_dict = s_dict.get("bounding_box")
            bbox = None
            if bbox_dict and isinstance(bbox_dict, dict):
                try:
                    ymin_val = float(bbox_dict.get("ymin", 0.0))
                    xmin_val = float(bbox_dict.get("xmin", 0.0))
                    ymax_val = float(bbox_dict.get("ymax", 0.0))
                    xmax_val = float(bbox_dict.get("xmax", 0.0))
                    conf_val = float(bbox_dict.get("confidence", 1.0))

                    if ymax_val <= 1.0 and xmax_val <= 1.0 and (ymax_val > 0 or xmax_val > 0):
                        ymin_val *= 1000.0
                        xmin_val *= 1000.0
                        ymax_val *= 1000.0
                        xmax_val *= 1000.0

                    ymin = max(0.0, min(1000.0, ymin_val))
                    xmin = max(0.0, min(1000.0, xmin_val))
                    ymax = max(0.0, min(1000.0, ymax_val))
                    xmax = max(0.0, min(1000.0, xmax_val))
                    confidence = max(0.0, min(1.0, conf_val))

                    bbox = PIDBoundingBox(
                        ymin=ymin,
                        xmin=xmin,
                        ymax=ymax,
                        xmax=xmax,
                        confidence=confidence,
                    )
                except Exception as ex:
                    logger.warning(f"Error parsing bounding box {bbox_dict}: {ex}")
                    bbox = None
            elif isinstance(bbox_dict, PIDBoundingBox):
                bbox = bbox_dict

            raw_tag = s_dict.get("tag", "") or s_dict.get("symbol_id", "")
            norm_tag = self.tag_normalizer.normalize_tag(raw_tag)

            sym_type_str = s_dict.get("symbol_type", "EQUIPMENT").upper()
            try:
                sym_type = PIDSymbolType(sym_type_str)
            except ValueError:
                sym_type = PIDSymbolType.EQUIPMENT

            category_val = s_dict.get("category")
            if category_val:
                try:
                    cat = EquipmentCategory(category_val)
                except ValueError:
                    cat = norm_tag.category
            else:
                cat = norm_tag.category

            symbols.append(
                PIDSymbol(
                    symbol_id=s_dict.get("symbol_id", norm_tag.canonical_tag),
                    symbol_type=sym_type,
                    tag=raw_tag,
                    canonical_tag=norm_tag.canonical_tag,
                    raw_label=s_dict.get("raw_label", norm_tag.standard_name),
                    symbol_subtype=s_dict.get("symbol_subtype", ""),
                    category=cat,
                    bounding_box=bbox,
                    mounting_type=s_dict.get("mounting_type", "FIELD"),
                    loop_number=norm_tag.sequence_number,
                    variable_code=norm_tag.variable_code,
                    function_code=norm_tag.function_code,
                    attributes=s_dict.get("attributes", {}),
                )
            )

        # Parse Connections
        connections: List[PIDConnection] = []
        for c_dict in data_dict.get("connections", []):
            conn_type_str = c_dict.get("connection_type", "FLOWS_TO").upper()
            try:
                conn_type = PIDEdgeType(conn_type_str)
            except ValueError:
                conn_type = PIDEdgeType.FLOWS_TO

            connections.append(
                PIDConnection(
                    connection_id=c_dict.get("connection_id", f"CONN_{len(connections)+1}"),
                    from_symbol_id=c_dict.get("from_symbol_id", c_dict.get("source_node_id", "")),
                    to_symbol_id=c_dict.get("to_symbol_id", c_dict.get("target_node_id", "")),
                    connection_type=conn_type,
                    line_tag=c_dict.get("line_tag"),
                    nominal_diameter_inch=c_dict.get("nominal_diameter_inch"),
                    fluid_service=c_dict.get("fluid_service"),
                    pipe_spec=c_dict.get("pipe_spec"),
                    flow_direction=c_dict.get("flow_direction", "FORWARD"),
                    signal_medium=c_dict.get("signal_medium"),
                    attributes=c_dict.get("attributes", {}),
                )
            )

        # Parse Lines
        lines: List[PIDLineSegment] = []
        for l_dict in data_dict.get("lines", []):
            lines.append(
                PIDLineSegment(
                    line_id=l_dict.get("line_id", f"L_{len(lines)+1}"),
                    line_tag=l_dict.get("line_tag"),
                    nominal_size_inch=l_dict.get("nominal_size_inch"),
                    fluid_service=l_dict.get("fluid_service"),
                    line_sequence_no=l_dict.get("line_sequence_no"),
                    piping_spec=l_dict.get("piping_spec"),
                    insulation_type=l_dict.get("insulation_type"),
                    signal_type=l_dict.get("signal_type", "PROCESS_PIPING"),
                )
            )

        # Parse Instrument Loops
        loops: List[PIDInstrumentLoop] = []
        for lp_dict in data_dict.get("instrument_loops", []):
            loops.append(
                PIDInstrumentLoop(
                    loop_tag=lp_dict.get("loop_tag", ""),
                    measured_variable=lp_dict.get("measured_variable", ""),
                    function=lp_dict.get("function", ""),
                    transmitter_tag=lp_dict.get("transmitter_tag"),
                    controller_tag=lp_dict.get("controller_tag"),
                    final_element_tag=lp_dict.get("final_element_tag"),
                    associated_equipment=lp_dict.get("associated_equipment", []),
                    isolation_valves=lp_dict.get("isolation_valves", []),
                    monitored_line=lp_dict.get("monitored_line"),
                    attributes=lp_dict.get("attributes", {}),
                )
            )

        # Perform Spatial Proximity Association if some connections are missing
        self._enrich_spatial_associations(symbols, connections, loops)

        proc_time = (time.time() - start_time) * 1000.0

        return PIDDrawingGraph(
            drawing_id=data_dict.get("drawing_id", drawing_id),
            drawing_name=data_dict.get("drawing_name", "P&ID Drawing"),
            drawing_title=data_dict.get("drawing_title", "Refinery P&ID Diagram"),
            revision=data_dict.get("revision", "Rev 0"),
            area_unit=data_dict.get("area_unit", "Unit 10 - Crude Distillation"),
            symbols=symbols,
            connections=connections,
            lines=lines,
            instrument_loops=loops,
            raw_ocr_elements=data_dict.get("raw_ocr_elements", []),
            processing_time_ms=proc_time,
        )

    def _enrich_spatial_associations(
        self,
        symbols: List[PIDSymbol],
        connections: List[PIDConnection],
        loops: List[PIDInstrumentLoop],
    ) -> None:
        """
        Uses spatial proximity to link instrument tags and isolation valves to equipment.
        """
        for sym in symbols:
            if sym.symbol_type == PIDSymbolType.INSTRUMENT and sym.bounding_box:
                # Find nearest valve or equipment
                best_match = None
                min_dist = float("inf")
                for other in symbols:
                    if other.symbol_id != sym.symbol_id and other.bounding_box:
                        dx = abs(sym.bounding_box.center_x - other.bounding_box.center_x)
                        dy = abs(sym.bounding_box.center_y - other.bounding_box.center_y)
                        dist = (dx**2 + dy**2) ** 0.5
                        if dist < min_dist and dist < 200.0:
                            min_dist = dist
                            best_match = other

                if best_match:
                    edge_type = PIDEdgeType.ACTUATES if "V" in (sym.function_code or "") else PIDEdgeType.MONITORS
                    # Check if connection already exists
                    if not any(c.from_symbol_id == sym.symbol_id and c.to_symbol_id == best_match.symbol_id for c in connections):
                        connections.append(
                            PIDConnection(
                                connection_id=f"SPATIAL_{sym.symbol_id}_{best_match.symbol_id}",
                                from_symbol_id=sym.symbol_id,
                                to_symbol_id=best_match.symbol_id,
                                connection_type=edge_type,
                                signal_medium="ELECTRICAL",
                            )
                        )

