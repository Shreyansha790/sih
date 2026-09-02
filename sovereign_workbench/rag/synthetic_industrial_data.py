"""
Synthetic Industrial Benchmark Datasets for Refinery Operations.
Includes:
  - Dataset A: Scanned NDT Turnaround Inspection Report (UT Grid, MT Cracks, RT Flaws)
  - Dataset B: Complex Refinery P&ID Drawing (Crude Overhead & Feed Section)
  - Dataset C: Multi-Page OISD-STD-118 & ASME B31.3 Combined Engineering Standards
  - 30-Query Golden Benchmark Battery with Ground-Truth Anchors
100% offline air-gapped data with zero external network egress.
"""

from typing import Any, Dict, List
from sovereign_workbench.rag.multimodal_parser import SyntheticScanGenerator, SyntheticPIDGenerator


# ============================================================================
# DATASET A: HIGH-NOISE NDT INSPECTION REPORT
# ============================================================================

NDT_INSPECTION_SCAN_SUITE = {
    "doc_id": "SCAN_NDT_BRL_8841",
    "doc_name": "NDT_Inspection_Report_V102.txt",
    "facility": "Mathura Refined Products Unit",
    "unit_id": "CDU-02",
    "asset_id": "V-102",
    "text": SyntheticScanGenerator.generate_multi_method_ndt_report(asset_id="V-102", with_ocr_noise=False),
    "noisy_text": SyntheticScanGenerator.generate_multi_method_ndt_report(asset_id="V-102", with_ocr_noise=True),
    "ground_truth_fields": {
        "report_ref": "BRL/NDT/2026/UT-MT-8841",
        "date": "2026-08-28",
        "asset_tag": "V-102",
        "nominal_thickness_mm": 16.00,
        "retirement_limit_mm": 11.50,
        "min_measured_thickness_mm": 11.90,
        "corrosion_rate_mm_yr": 0.42,
        "remaining_life_years": 0.95,
        "critical_ut_point": "UT-V102-11",
        "mt_defect_id": "W-01-SH1",
        "mt_defect_type": "Linear (Crack)",
        "rt_defect_id": "W-01-A",
        "rt_defect_type": "Incomplete Penetration",
        "overall_verdict": "CONDITIONAL",
    },
}


# ============================================================================
# DATASET B: COMPLEX REFINERY P&ID SPECIFICATION & TOPOLOGY
# ============================================================================

PID_REFINERY_UNIT_SUITE = {
    "doc_id": "PID_CDU_102",
    "doc_name": "PID_Crude_Overhead_Unit10.txt",
    "drawing_id": "PID-CDU-102-REV4",
    "drawing_title": "Atmospheric Distillation Unit - Feed & Overhead Section",
    "facility": "Mathura Refined Products Unit",
    "unit": "Unit 10 - Crude Distillation (CDU-02)",
    "text": SyntheticPIDGenerator.generate_pid_text_representation(),
    "graph_dict": SyntheticPIDGenerator.generate_crude_overhead_pid(),
}


# ============================================================================
# DATASET C: MULTI-PAGE OISD / ASME ENGINEERING STANDARDS
# ============================================================================

STANDARDS_KNOWLEDGE_SUITE = {
    "doc_id": "STD_OISD_ASME",
    "doc_name": "Sovereign_Industrial_Compliance_Manual_OISD_ASME.md",
    "title": "SOVEREIGN INDUSTRIAL COMPLIANCE MANUAL: REFINERY PROCESS PIPING & FACILITY LAYOUT",
    "text": """# SOVEREIGN INDUSTRIAL COMPLIANCE MANUAL: REFINERY PROCESS PIPING & FACILITY LAYOUT
Document ID: STD-OISD-ASME-2026-COMBINED
Classification: ENGINEERING MANDATORY TECHNICAL SPECIFICATION
Effective Date: 2026-01-01 | Revision: Rev 5.0

---

# CHAPTER 1: OISD-STD-118 FACILITY LAYOUT & INTER-UNIT SAFETY DISTANCES

## 1.1 Scope and Objective
This standard specifies the minimum safety distances and layout criteria for process units, fired heaters, storage tanks, control rooms, and utility blocks in petroleum refineries, gas processing plants, and petrochemical installations to mitigate domino effects during thermal radiation and vapor cloud dispersion events.

## 1.2 General Layout Principles & Wind Orientation
### Clause 1.2.1: Prevailing Wind Direction
All fired heaters, flare systems, and continuous ignition sources shall be located upwind or cross-wind of volatile hydrocarbon process units, storage tanks, and pump houses based on annual meteorological wind rose data.

### Clause 1.2.2: Emergency Evacuation & Access Roads
Each process block shall have minimum two vehicular access roads on opposite sides with a minimum clear width of 6.0 meters and vertical clearance of 5.0 meters for mobile firefighting equipment.

## 1.3 Minimum Separation Distance Requirements

### Table 1.1: Inter-Unit Safety Separation Distance Matrix (Meters)
| Source Equipment / Block        | Fired Heater (F-101) | Distillation Column (C-101) | Reflux Drum (V-102) | Pump House (P-101) | Central Control Room | Refinery Boundary Wall |
|---------------------------------|----------------------|-----------------------------|---------------------|--------------------|----------------------|------------------------|
| Fired Heater (Furnace F-101)    | 10.0 m               | 15.0 m                      | 20.0 m              | 15.0 m             | 30.0 m (Blast-Proof) | 30.0 m                 |
| Distillation Column (C-101)     | 15.0 m               | 5.0 m (Spacing)             | 8.0 m               | 6.0 m              | 30.0 m               | 30.0 m                 |
| Reflux Drum (V-102)             | 20.0 m               | 8.0 m                       | 4.0 m (Spacing)     | 5.0 m              | 30.0 m               | 30.0 m                 |
| Pump House (Hydrocarbon P-101)  | 15.0 m               | 6.0 m                       | 5.0 m               | 3.0 m (Between P)  | 25.0 m               | 25.0 m                 |
| Central Control Room (CCR)      | 30.0 m (Blast-Proof) | 30.0 m                      | 30.0 m              | 25.0 m             | -                    | 20.0 m                 |
| Atmospheric Storage Tank Farm   | 45.0 m               | 30.0 m                      | 30.0 m              | 30.0 m             | 45.0 m               | 50.0 m                 |
| Flare Stack (Derrick / Self)    | 90.0 m               | 90.0 m                      | 90.0 m              | 90.0 m             | 90.0 m               | 90.0 m                 |

> **WARNING / SAFETY MANDATE [OISD-118-W01]**:
> Under no circumstances shall the physical separation between a Fired Heater (F-101) and any Hydrocarbon Vessel containing Class A fluids (e.g. Reflux Drum V-102) be less than 20.0 meters. Any variance requires written dispensation from the Chief Controller of Explosives (PESO) and OISD Safety Directorate.

## 1.4 Fire Water Ring Main & Hydrant Protection
### Clause 1.4.1: Hydrant Spacing
Fire water hydrants and monitors shall be provided around the perimeter of every process block at intervals not exceeding 30.0 meters.
### Clause 1.4.2: Hydraulic System Capacity
The fire water network shall maintain a minimum residual pressure of 7.0 kg/cm2 (g) (0.70 MPa) at the hydraulically farthest hydrant with design flow capacity of not less than 4100 Litres Per Minute (LPM).

---

# CHAPTER 2: ASME B31.3 PROCESS PIPING CODE COMPLIANCE

## 2.1 Pressure Design of Straight Pipe Under Internal Pressure

### Clause 304.1.2: Minimum Required Wall Thickness Formulation
The minimum required thickness $t_m$ of straight pipe under internal design pressure shall be calculated in accordance with Equation (1):

$$t_m = t + c$$

Where the pressure design thickness $t$ is calculated as:

$$t = \frac{P \cdot D}{2 \cdot (S \cdot E \cdot W + P \cdot Y)}$$

Where:
- $t_m$ = Total minimum required thickness, including mechanical, corrosion, and erosion allowances (mm)
- $t$ = Pressure design thickness (mm)
- $P$ = Internal design gage pressure (MPa or bar; $1 \text{ bar} = 0.1 \text{ MPa}$)
- $D$ = Outside diameter of pipe as listed in ASME B36.10M (mm)
- $S$ = Basic allowable stress value for material from Table A-1 (MPa)
- $E$ = Quality factor from Table A-1A or Table A-1B (Seamless = 1.00, Electric Resistance Welded ERW = 0.85, Furnace Butt Welded = 0.60)
- $W$ = Weld joint strength reduction factor per Clause 302.3.5(e) ($W = 1.00$ at $T \le 510^\circ\text{C}$)
- $Y$ = Temperature coefficient from Table 304.1.1 ($Y = 0.40$ for ferritic steels at $T < 482^\circ\text{C}$; $Y = 0.50$ for austenitic steels)
- $c$ = Sum of mechanical allowances (thread depth or groove depth) plus corrosion and erosion allowance ($c = 3.00 \text{ mm}$ for sour crude service)

### Table 2.1: Material Allowable Stresses ($S$) per ASME B31.3 Table A-1
| Material Specification | Material Grade / Type | Min Tensile Strength (MPa) | Min Yield Strength (MPa) | Allowable Stress $S$ at 100°C (MPa) | Allowable Stress $S$ at 200°C (MPa) | Allowable Stress $S$ at 300°C (MPa) |
|------------------------|-----------------------|----------------------------|--------------------------|-------------------------------------|-------------------------------------|-------------------------------------|
| ASTM A106              | Grade B (CS Seamless) | 415 MPa                    | 240 MPa                  | 137.9 MPa (20.0 ksi)                | 137.9 MPa (20.0 ksi)                | 132.4 MPa (19.2 ksi)                |
| ASTM A333              | Grade 6 (Low Temp CS) | 415 MPa                    | 240 MPa                  | 137.9 MPa (20.0 ksi)                | 137.9 MPa (20.0 ksi)                | 128.2 MPa (18.6 ksi)                |
| ASTM A312              | Grade TP304L (SS)     | 485 MPa                    | 170 MPa                  | 115.1 MPa (16.7 ksi)                | 99.3 MPa (14.4 ksi)                 | 88.9 MPa (12.9 ksi)                 |
| ASTM A312              | Grade TP316L (SS)     | 485 MPa                    | 170 MPa                  | 115.8 MPa (16.8 ksi)                | 102.7 MPa (14.9 ksi)                | 93.1 MPa (13.5 ksi)                 |
| ASTM A516              | Grade 70 (PV Plate CS)| 485 MPa                    | 260 MPa                  | 137.9 MPa (20.0 ksi)                | 137.9 MPa (20.0 ksi)                | 132.4 MPa (19.2 ksi)                |

## 2.2 Hydrostatic Leak Testing Criteria

### Clause 345.4.2: Test Pressure Formula
Prior to initial operation, each piping system shall be tested hydrostatically to a test pressure $P_T$ calculated per Equation (2):

$$P_T = 1.5 \cdot P \cdot \frac{S_T}{S}$$

Where:
- $P_T$ = Minimum hydrostatic test pressure (bar or MPa)
- $P$ = Internal design pressure of the piping system (bar or MPa)
- $S_T$ = Allowable stress value at test temperature (ambient, typically 20°C to 30°C) (MPa)
- $S$ = Allowable stress value at design temperature (MPa)
- The ratio $S_T / S$ shall not exceed 6.5. If the calculated test pressure produces a stress exceeding the yield strength at test temperature, the test pressure may be reduced to the maximum pressure that will not exceed yield strength.

## 2.3 Non-Destructive Examination (NDE) Acceptance Criteria

### Table 2.2: Acceptance Limits for Welds per ASME B31.3 Table 341.3.2
| Imperfection Type           | Normal Fluid Service (Category D/N) | Severe Cyclic Conditions            | Elevated Temperature Fluid Service  |
|-----------------------------|-------------------------------------|-------------------------------------|-------------------------------------|
| Cracks                      | Zero (None Allowable)               | Zero (None Allowable)               | Zero (None Allowable)               |
| Lack of Fusion              | Zero (None Allowable)               | Zero (None Allowable)               | Zero (None Allowable)               |
| Incomplete Penetration (LOP)| $\le 1.0\text{ mm}$ or $0.2\cdot t_w$ | Zero (None Allowable)               | $\le 0.5\text{ mm}$                 |
| Internal Slag Inclusion     | Length $\le 2.5\text{ mm}$ or $t_w/3$| Length $\le 1.5\text{ mm}$          | Length $\le 2.0\text{ mm}$          |
| Undercutting                | Depth $\le 1.0\text{ mm}$ or $t_w/4$| Depth $\le 0.5\text{ mm}$           | Depth $\le 0.8\text{ mm}$           |
| Surface Porosity Cluster    | Zero in weld face                   | Zero in weld face                   | Zero in weld face                   |

> **CRITICAL COMPLIANCE NOTE [ASME-B313-N04]**:
> Any longitudinal or circumferential weld exhibiting linear crack indications under Magnetic Particle Testing (MT) or Radiographic Testing (RT) is categorized as an IMMEDIATE UNCONDITIONAL REJECTION. Grinding and re-welding shall be conducted strictly under Qualified Welding Procedure Specification WPS-BRL-042 followed by 100% volumetric re-examination.
""",
}


# ============================================================================
# 30-QUERY GOLDEN BENCHMARK BATTERY
# ============================================================================

BENCHMARK_GOLDEN_QUERIES: List[Dict[str, Any]] = [
    # Category 1: P&ID Equipment & Line Connectivity (10 Queries)
    {
        "query_id": "PID-Q01",
        "query": "Which piping line connects Furnace F-101 crude heater outlet to Column C-101 distillation tower?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["12\"-HC-1001-A1A-CS-H", "F-101", "C-101"],
        "category": "PID_CONNECTIVITY",
    },
    {
        "query_id": "PID-Q02",
        "query": "What are the instrumentation tag IDs for the crude feed flow control loop on line 12-HC-1001?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["FT-101", "FIC-101", "FCV-101"],
        "category": "PID_INSTRUMENTATION",
    },
    {
        "query_id": "PID-Q03",
        "query": "What is the tag ID, set pressure, and destination header for the safety relief valve protecting Reflux Drum V-102?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["PSV-301", "22.0 bar", "FLARE-100"],
        "category": "PID_SAFETY",
    },
    {
        "query_id": "PID-Q04",
        "query": "Identify the emergency shutdown valve on the fuel gas line to furnace F-101 and its fail position.",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["ESD-XV-204", "2\"-FG-2005-C1A-SS-N", "Fail-Close"],
        "category": "PID_SAFETY",
    },
    {
        "query_id": "PID-Q05",
        "query": "What pump tags take suction from Reflux Drum V-102 and what are their discharge lines?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["P-101A", "P-101B", "4\"-RFLX-1003", "4\"-DIST-1004"],
        "category": "PID_EQUIPMENT",
    },
    {
        "query_id": "PID-Q06",
        "query": "Which compressor handles overhead wet gas off Reflux Drum V-102 line 4-VAP-1005?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["K-101A", "Wet Gas Compressor"],
        "category": "PID_EQUIPMENT",
    },
    {
        "query_id": "PID-Q07",
        "query": "How is overhead vapor temperature from C-101 controlled and what control valve is actuated?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["TT-301", "TIC-301", "TCV-301", "4\"-RFLX-1003"],
        "category": "PID_INSTRUMENTATION",
    },
    {
        "query_id": "PID-Q08",
        "query": "What level transmitter monitors liquid level in the boot of Reflux Drum V-102?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["LT-102", "LIC-102", "LCV-102"],
        "category": "PID_INSTRUMENTATION",
    },
    {
        "query_id": "PID-Q09",
        "query": "What is the line specification and size for column overhead vapor entering condenser E-101A/B?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["8\"-OVHD-1002-B1A-CS-N", "8 inch"],
        "category": "PID_PIPING",
    },
    {
        "query_id": "PID-Q10",
        "query": "What is the pressure control loop tag on the overhead vapor line off V-102?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["PT-201", "PIC-201", "PCV-201"],
        "category": "PID_INSTRUMENTATION",
    },

    # Category 2: OISD-118 Facility Layout & Separation Distances (10 Queries)
    {
        "query_id": "OISD-Q01",
        "query": "What is the mandatory minimum safety separation distance between Fired Heater F-101 and Reflux Drum V-102 per OISD-118 Table 1.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["20.0 m", "Fired Heater", "Reflux Drum V-102"],
        "category": "OISD_SEPARATION",
    },
    {
        "query_id": "OISD-Q02",
        "query": "What is the required minimum distance between Fired Heater F-101 and Distillation Column C-101 in OISD-118?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["15.0 m", "F-101", "C-101"],
        "category": "OISD_SEPARATION",
    },
    {
        "query_id": "OISD-Q03",
        "query": "What is the minimum separation distance between Central Control Room and process units in OISD-118?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["30.0 m", "Blast-Proof", "Control Room"],
        "category": "OISD_SEPARATION",
    },
    {
        "query_id": "OISD-Q04",
        "query": "What is the minimum distance required between Flare Stack and process equipment per OISD-118?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["90.0 m", "Flare Stack"],
        "category": "OISD_SEPARATION",
    },
    {
        "query_id": "OISD-Q05",
        "query": "What are the orientation rules regarding prevailing wind direction for fired heaters in OISD-118 Clause 1.2.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["upwind or cross-wind", "Clause 1.2.1", "wind rose data"],
        "category": "OISD_LAYOUT",
    },
    {
        "query_id": "OISD-Q06",
        "query": "What are the road width and vertical clearance requirements for emergency access in OISD-118 Clause 1.2.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["6.0 meters", "5.0 meters", "Clause 1.2.2"],
        "category": "OISD_SAFETY",
    },
    {
        "query_id": "OISD-Q07",
        "query": "What is the maximum spacing between fire water hydrants and monitors under OISD-118 Clause 1.4.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["30.0 meters", "Clause 1.4.1", "perimeter"],
        "category": "OISD_FIRE_WATER",
    },
    {
        "query_id": "OISD-Q08",
        "query": "What residual pressure and flow capacity must be maintained in the fire water ring main per OISD-118 Clause 1.4.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["7.0 kg/cm2", "4100 Litres Per Minute", "0.70 MPa"],
        "category": "OISD_FIRE_WATER",
    },
    {
        "query_id": "OISD-Q09",
        "query": "What is the separation distance between Atmospheric Storage Tank Farm and Fired Heaters per OISD-118 Table 1.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["45.0 m", "Storage Tank Farm", "Fired Heater"],
        "category": "OISD_SEPARATION",
    },
    {
        "query_id": "OISD-Q10",
        "query": "What authority must grant permission if physical distance between F-101 and V-102 is less than 20 meters per OISD-118-W01?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["PESO", "Chief Controller of Explosives", "OISD Safety Directorate"],
        "category": "OISD_MANDATE",
    },

    # Category 3: ASME B31.3 Piping Design & Inspection Code (10 Queries)
    {
        "query_id": "ASME-Q01",
        "query": "What is the formula for straight pipe pressure design thickness in ASME B31.3 Clause 304.1.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["P * D", "2 * (S * E * W + P * Y)", "Clause 304.1.2", "t_m = t + c"],
        "category": "ASME_FORMULA",
    },
    {
        "query_id": "ASME-Q02",
        "query": "What is the basic allowable stress S for ASTM A106 Grade B carbon steel at 200 deg C per ASME B31.3 Table 2.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["137.9 MPa", "20.0 ksi", "ASTM A106"],
        "category": "ASME_STRESS",
    },
    {
        "query_id": "ASME-Q03",
        "query": "What is the quality factor E for seamless pipe vs electric resistance welded (ERW) pipe in ASME B31.3?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["Seamless = 1.00", "ERW = 0.85", "Quality factor"],
        "category": "ASME_QUALITY",
    },
    {
        "query_id": "ASME-Q04",
        "query": "What is the formula for calculating hydrostatic leak test pressure in ASME B31.3 Clause 345.4.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["P_T = 1.5 * P * (S_T / S)", "Clause 345.4.2", "Hydrostatic Leak Testing"],
        "category": "ASME_HYDROTEST",
    },
    {
        "query_id": "ASME-Q05",
        "query": "What is the allowable length of crack indications in welds under ASME B31.3 Table 2.2 for all service categories?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["Zero", "None Allowable", "Table 2.2"],
        "category": "ASME_WELD_LIMIT",
    },
    {
        "query_id": "ASME-Q06",
        "query": "What is the maximum allowable incomplete penetration LOP in Normal Fluid Service welds per ASME B31.3 Table 2.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["1.0 mm", "0.2 * t_w", "Incomplete Penetration"],
        "category": "ASME_WELD_LIMIT",
    },
    {
        "query_id": "ASME-Q07",
        "query": "What is the temperature coefficient Y for ferritic steels below 482 deg C in ASME B31.3 Clause 304.1.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["Y = 0.40", "ferritic steels", "482"],
        "category": "ASME_FORMULA",
    },
    {
        "query_id": "ASME-Q08",
        "query": "What is the allowable stress value S for ASTM A312 Grade TP316L stainless steel at 200 deg C?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["102.7 MPa", "14.9 ksi", "TP316L"],
        "category": "ASME_STRESS",
    },
    {
        "query_id": "ASME-Q09",
        "query": "What is the mandatory action upon detecting linear crack indications in weld seams per ASME-B313-N04?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["IMMEDIATE UNCONDITIONAL REJECTION", "WPS-BRL-042", "100% volumetric"],
        "category": "ASME_REPAIR",
    },
    {
        "query_id": "ASME-Q10",
        "query": "What corrosion and erosion allowance c is specified for sour crude service in ASME B31.3 Clause 304.1.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["3.00 mm", "sour crude service", "c = 3.00"],
        "category": "ASME_DESIGN",
    },
]


def create_synthetic_industrial_corpus():
    """
    Generates structured DocumentChunks for the pre-seeded industrial corpus.
    """
    from sovereign_workbench.rag.chunking import HierarchicalChunker
    chunker = HierarchicalChunker(chunk_size=300, chunk_overlap=40)
    
    chunks = []
    # 1. Standards suite
    chunks.extend(chunker.chunk_document(
        text=STANDARDS_KNOWLEDGE_SUITE["text"],
        doc_id=STANDARDS_KNOWLEDGE_SUITE["doc_id"],
        doc_name=STANDARDS_KNOWLEDGE_SUITE["doc_name"],
    ))

    # 2. NDT Scan report
    chunks.extend(chunker.chunk_document(
        text=NDT_INSPECTION_SCAN_SUITE["text"],
        doc_id=NDT_INSPECTION_SCAN_SUITE["doc_id"],
        doc_name=NDT_INSPECTION_SCAN_SUITE["doc_name"],
    ))

    # 3. P&ID Unit spec
    chunks.extend(chunker.chunk_document(
        text=PID_REFINERY_UNIT_SUITE["text"],
        doc_id=PID_REFINERY_UNIT_SUITE["doc_id"],
        doc_name=PID_REFINERY_UNIT_SUITE["doc_name"],
    ))

    return chunks
