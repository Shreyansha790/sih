# Test Infrastructure & Industrial Dataset Evaluation Analysis

**Explorer**: Explorer 3 (Test Infrastructure & Dataset Evaluator)  
**Date**: 2026-09-01  
**Project**: Sovereign AI Workbench (SIH)  
**Working Directory**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\explorer_p3_3`  
**Target Scope**: Test Infrastructure Evaluation, Synthetic Industrial Datasets Design (NDT Scans, Complex P&ID, OISD/ASME Standards), and Automated Evaluation & Regression Benchmark Harness.

---

## 1. Executive Summary & Existing Test Suite Audit

### 1.1 Test Suite Inventory & Baseline Performance
The existing Sovereign AI Workbench test suite encompasses **142 automated test cases** across Unit (Tier 1 & Tier 2), Integration/Pairwise (Tier 3), and Quantitative Benchmark/Workload (Tier 4) suites.

```
+----------------------------------------------------------------------------------------------------+
|                                SOVEREIGN AI WORKBENCH TEST MATRIX                                  |
+----------------------------------------------------------------------------------------------------+
| Suite Tier     | File Count | Test Count | Key Invariants Verified                                 |
+----------------+------------+------------+---------------------------------------------------------+
| Tier 1 (Unit)  | 18 files   | 112 tests  | AST security, FSM states, mock gateway, BM25, chunking  |
| Tier 2 (Bound) | (Co-loc)   | (In Tier1) | Zero/null inputs, token boundaries, cycle prevention    |
| Tier 3 (Integ) | 5 files    | 24 tests   | Pairwise profile x task permutations, pipeline E2E      |
| Tier 4 (Bench) | 2 files    | 6 tests    | >=40% token reduction, 100% 0-LLM, 0 egress network     |
+----------------+------------+------------+---------------------------------------------------------+
| TOTAL          | 24 files   | 142 tests  | 100% Pass (Elapsed: 10.48s, 0 Failures, 0 Egress)       |
+----------------+------------+------------+---------------------------------------------------------+
```

### 1.2 Existing Test Infrastructure Architecture
1. **Execution Model**: Pure local execution using Python standard library `unittest` and `python -m tests.run_all_tests`. Zero external internet access or third-party cloud API dependencies.
2. **Deterministic Offline Mocking**: `OfflineMockProvider` simulates realistic LLM responses, tool calls, and token usages with millisecond latencies, allowing 100% reproducible CI runs.
3. **Active Egress Trap**: `SovereigntySocketInterceptor` intercepts all low-level socket operations (`socket.socket.connect`, `connect_ex`, `sendto`), permitting only loopback addresses (`127.0.0.1`, `::1`, `localhost`) and recording cryptographic SHA-256 audit hash chains.
4. **Current RAG Test Coverage**:
   - `test_chunking_provenance.py`: Verifies hierarchical breadcrumb headers (`Doc > Section > Subsection`), token slicing, table header preservation, and provenance registry citation verification.
   - `test_hybrid_retriever.py`: Verifies BM25Okapi sparse scoring ($k_1=1.5, b=0.75$), Dense cosine similarity with seeded random projections, and Reciprocal Rank Fusion (RRF $k=60$).
   - `test_multimodal_parser.py`: Verifies regular expression extraction of basic engineering fields (`asset_id`, `wall_thickness_measured`, `verdict`) and markdown table parsing.
   - `test_e2e_industrial_inspection_workflow.py`: Verifies full 8-state FSM workflow (`RECEIVED -> CLASSIFY -> PLAN -> PREPARE -> OPTIMIZE -> EXECUTE -> REVIEW -> COMPLETE`) ingesting a synthetic single-point NDT scan and producing valid OpenXML `.docx` and `.xlsx` artifacts.

### 1.3 Identified Expansion Gaps for Industrial Golden Demo (Phase 3)
To elevate the system to industrial Golden Demo capability for refinery operations, three critical dimensions require expansion:
1. **Multi-Domain Industrial Datasets**: Existing tests use a simplistic 4-row single-pipe scan. Industrial refinery operations require:
   - High-noise multi-method NDT inspection scans (Ultrasonic Thickness grid, Magnetic Particle surface cracks, Radiographic weld flaws with OCR artifacts).
   - Complex P&ID drawings with coordinate bounding boxes, ISA-5.1 control loops, and topological equipment connectivity.
   - Authoritative multi-page OISD-118 and ASME B31.3 standards with complex formula clauses and multi-column separation tables.
2. **Quantitative Benchmark Harness**: Automated evaluation script measuring exact retrieval metrics ($MRR@10$, $P@1$, $P@3$, $P@5$, $MAP$, $NDCG$) enforcing $P@3 \ge 95\%$, and OCR confidence metrics ($CER$, $WER$, Key-Value $F_1$).
3. **Zero-Regression Gate**: Seamless regression harness ensuring deliverable OpenXML fidelity and 100% pass rate across the baseline 142 tests.

---

## 2. Industrial Synthetic Test Datasets Design

### 2.1 Dataset A: High-Noise Scanned NDT Inspection Report Suite (`NDT_INSPECTION_SCAN_SUITE`)

#### 2.1.1 Engineering Scope & Defect Modalities
The NDT dataset models a comprehensive turnaround inspection report for a critical refinery asset: **Overhead Reflux Drum `V-102` & Associated Feedwater Piping Spool**. It encompasses three non-destructive inspection modalities:
1. **Ultrasonic Thickness (UT) Grid**: 12-point grid covering top, middle, bottom shell courses across 4 circumferential quadrants ($0^\circ, 90^\circ, 180^\circ, 270^\circ$).
2. **Magnetic Particle Testing (MT) & Liquid Penetrant (PT)**: Surface and sub-surface examination of circumferential weld seams `W-01`, `W-02`, and nozzle weld `N-01`. Models linear crack indications in the Heat Affected Zone (HAZ) vs rounded porosity.
3. **Radiographic Testing (RT) / Weld Defect Log**: Volumetric examination detailing flaw coordinates, slag inclusion dimensions, incomplete penetration (LOP), and ASME Section VIII Div 1 App 4 acceptance decisions.

#### 2.1.2 OCR Noise Injection Model
To test parser resilience, the raw text simulates real scanner artifacts:
- **Character Confusions**: `0` $\leftrightarrow$ `O`, `1` $\leftrightarrow$ `l` / `I`, `5` $\leftrightarrow$ `S`, `8` $\leftrightarrow$ `B`, `.` $\leftrightarrow$ `,`.
- **Structural Noise**: Misaligned column delimiters, stray speckle symbols (`*`, `~`, `'`), header stamp text (`CERTIFIED TRUE COPY - QA/QC REFINERY DEPT`), and handwritten signature markers (`[Signed: R. Sharma, ASNT Level-II]`).

#### 2.1.3 Dataset A: Formatted Scanned Report Content

```text
================================================================================
           BHARAT REFINERY LTD. - CENTRAL QUALITY & INSPECTION DIVISION
                  NON-DESTRUCTIVE TESTING & INTEGRITY AUDIT REPORT
================================================================================
Report Ref No : BRL/NDT/2026/UT-MT-8841           Date of Inspection: 2026-08-28
Facility Name : Mathura Refined Products Unit      Unit ID           : CDU-02
Asset Tag     : V-102 (Overhead Reflux Drum)      Equipment Class   : Pressure Vessel (Class 300)
Drawing Ref   : PID-CDU-102-REV4                  Material Spec     : ASTM A516 Gr 70 (CS)
Design Press  : 18.50 bar                         Operating Press   : 14.20 bar
Design Temp   : 160.0 deg C                       Operating Temp    : 118.5 deg C
Corrosion All : 3.00 mm                           Nominal Thickness : 16.00 mm
Retirement Lmt: 11.50 mm (Min Allowable)          Corrosion Rate    : 0.42 mm/yr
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
- Minimum Measured Thickness : 11.90 mm (At Grid Point UT-V102-11)
- Code Minimum Allowable     : 11.50 mm (Per ASME Sec VIII Div 1 UG-27)
- Net Corrosion Margin       : 11.90 mm - 11.50 mm = 0.40 mm
- Measured Corrosion Rate    : 0.42 mm/year
- Calculated Remaining Life  : 0.40 mm / 0.42 mm/yr = 0.95 years (11.4 months)
- MANDATORY REMEDIAL ACTION  : Perform local weld repair on W-01-SH1 linear defect per SOP-WLD-404.
  Re-rate operating pressure or schedule shell replacement within 6 months.
Inspector Signature: [Digitally signed by R. Sharma on 2026-08-28T14:32:00Z]
Audit Verification Hash: 9f8a4b2c81e3d7a6e5b4c3d2e1f0
================================================================================
```

#### 2.1.4 Ground-Truth Extraction Annotations for Dataset A
```json
{
  "doc_id": "SCAN_NDT_BRL_8841",
  "document_type": "NDT_INSPECTION_REPORT",
  "metadata": {
    "report_ref": "BRL/NDT/2026/UT-MT-8841",
    "inspection_date": "2026-08-28",
    "facility": "Mathura Refined Products Unit",
    "unit_id": "CDU-02",
    "asset_id": "V-102",
    "equipment_type": "Overhead Reflux Drum",
    "material": "ASTM A516 Gr 70",
    "design_pressure_bar": 18.50,
    "operating_pressure_bar": 14.20,
    "nominal_thickness_mm": 16.00,
    "retirement_limit_mm": 11.50,
    "min_measured_thickness_mm": 11.90,
    "corrosion_rate_mm_yr": 0.42,
    "calculated_remaining_life_years": 0.95,
    "overall_verdict": "CONDITIONAL",
    "critical_defects": [
      {
        "joint_id": "W-01-SH1",
        "method": "MT",
        "type": "Linear (Crack)",
        "length_mm": 4.20,
        "verdict": "REJECT"
      },
      {
        "joint_id": "W-01-A",
        "method": "RT",
        "type": "Incomplete Penetration",
        "size_mm": "1.10 x 0.40",
        "verdict": "REJECT"
      }
    ]
  },
  "tables_count": 3,
  "total_ut_points": 12,
  "critical_ut_point": "UT-V102-11"
}
```

---

### 2.2 Dataset B: Complex P&ID Diagram Specification & Topological Dataset (`PID_REFINERY_UNIT_SUITE`)

#### 2.2.1 Process Description: Atmospheric Crude Distillation Train (`UNIT-10`)
The P&ID dataset models an industrial Piping and Instrumentation Diagram for a refinery Crude Distillation Overhead and Feed Train.

```
                                    +-----------------------+
                                    |    Furnace F-101      |
                                    | (Crude Charge Heater) |
                                    +-----------+-----------+
                                                |
                                    Line: 12"-HC-1001-A1A-CS-H
                                    [FT-101] -> [FIC-101] -> [FCV-101]
                                                |
                                                v
                                    +-----------------------+
                                    |     Column C-101      |
                                    | (Distillation Tower)  |
                                    +-----------+-----------+
                                                |
                              Overhead Vapor Line: 8"-OVHD-1002-B1A-CS-N
                                                |
                                                v
                                    +-----------------------+
                                    |    Condenser E-101    |
                                    | (Shell & Tube Cooler) |
                                    +-----------+-----------+
                                                |
                                    Line: 8"-COND-1002-B1A-CS-N
                                                |
                                                v
                                    +-----------------------+ <--- [PSV-301] (Set: 22 bar)
                                    |   Reflux Drum V-102   | <--- [PT-201] -> [PIC-201] -> [PCV-201]
                                    |  (3-Phase Separator)  | <--- [LT-102] -> [LIC-102] -> [LCV-102]
                                    +---+---------------+---+
                                        |               |
                         Hydrocarbon    |               |  Vapor Off-Gas Line: 4"-VAP-1005
                         Draw           v               v
                         +--------------------+    +-----------------------+
                         | Reflux Pump P-101  |    | Compressor K-101A     |
                         | (Centrifugal P-101)|    | (Wet Gas Compressor)  |
                         +---------+----------+    +-----------------------+
                                   |
                  +----------------+----------------+
                  |                                 |
                  v                                 v
          Reflux Line to C-101              Distillate Product Out
          4"-RFLX-1003-A1A-CS-C             4"-DIST-1004-A1A-CS-N
```

#### 2.2.2 Equipment, Tags, and ISA-5.1 Instrumentation Loops

```
+--------------------------------------------------------------------------------------------------------+
|                                    P&ID ASSET & TAG INVENTORY                                          |
+--------------------------------------------------------------------------------------------------------+
| Tag ID    | Classification      | Subtype / Spec           | Connected Line / Parent Asset | Bounding Box [ymin, xmin, ymax, xmax] |
+-----------+---------------------+--------------------------+-------------------------------+---------------------------------------+
| F-101     | Equipment: Furnace  | Crude Charge Fired Heater| 12"-HC-1001-A1A-CS-H          | [0.10, 0.05, 0.28, 0.22]              |
| C-101     | Equipment: Column   | Atmospheric Distillation | 12"-HC-1001, 8"-OVHD-1002     | [0.20, 0.35, 0.85, 0.50]              |
| E-101A/B  | Equipment: Exchanger| Overhead Condenser (S&T) | 8"-OVHD-1002, 8"-COND-1002    | [0.10, 0.60, 0.22, 0.75]              |
| V-102     | Equipment: Vessel   | Reflux Drum (Horizontal) | 8"-COND-1002, 4"-RFLX-1003    | [0.32, 0.62, 0.48, 0.82]              |
| P-101A/B  | Equipment: Pump     | Centrifugal Reflux Pump  | 4"-RFLX-1003, 4"-DIST-1004    | [0.58, 0.65, 0.70, 0.78]              |
| K-101A    | Equipment: Compr    | Wet Gas Compressor       | 4"-VAP-1005                   | [0.32, 0.86, 0.46, 0.98]              |
+-----------+---------------------+--------------------------+-------------------------------+---------------------------------------+
| FT-101    | Instrument: Flow    | Orifice Flow Transmitter | 12"-HC-1001                   | [0.18, 0.24, 0.22, 0.28]              |
| FIC-101   | Instrument: Flow    | Flow Ind. Controller     | Signal to FCV-101             | [0.23, 0.24, 0.27, 0.28]              |
| FCV-101   | Valve: Control      | Globe Pneumatic Valve    | 12"-HC-1001                   | [0.18, 0.29, 0.22, 0.33]              |
| PT-201    | Instrument: Pressure| Electronic Press. Trans. | V-102 Overhead Vapor Space    | [0.28, 0.66, 0.32, 0.70]              |
| PIC-201   | Instrument: Pressure| Pressure Controller      | Signal to PCV-201             | [0.24, 0.66, 0.28, 0.70]              |
| PCV-201   | Valve: Control      | Angle Pressure Valve     | 4"-VAP-1005                   | [0.28, 0.74, 0.32, 0.78]              |
| PSV-301   | Valve: Safety       | Safety Relief Valve      | V-102 Top Nozzle              | [0.26, 0.60, 0.31, 0.64]              |
| LT-102    | Instrument: Level   | Displacer Level Trans.   | V-102 Boot                    | [0.49, 0.68, 0.53, 0.72]              |
| LIC-102   | Instrument: Level   | Level Ind. Controller    | Signal to LCV-102             | [0.54, 0.68, 0.58, 0.72]              |
| LCV-102   | Valve: Control      | Diaphragm Control Valve  | 4"-DIST-1004                  | [0.62, 0.80, 0.66, 0.84]              |
| TT-301    | Instrument: Temp    | Duplex RTD Temperature   | C-101 Overhead Vapor (Tray 40)| [0.22, 0.44, 0.26, 0.48]              |
| TIC-301   | Instrument: Temp    | Temperature Controller   | Signal to TCV-301             | [0.16, 0.44, 0.20, 0.48]              |
| TCV-301   | Valve: Control      | 3-Way Diverter Valve     | 4"-RFLX-1003                  | [0.45, 0.40, 0.49, 0.44]              |
| ESD-XV-204| Valve: Emergency    | Fail-Close Ball Valve    | 2"-FG-2005 (Fuel Gas F-101)   | [0.14, 0.12, 0.18, 0.16]              |
+-----------+---------------------+--------------------------+-------------------------------+---------------------------------------+
```

#### 2.2.3 Topological Connectivity Graph & Relationship Tuples
```json
{
  "drawing_id": "PID-CDU-102-REV4",
  "drawing_title": "Atmospheric Distillation Unit - Feed & Overhead Section",
  "facility": "Mathura Refined Products Unit",
  "equipment_nodes": [
    {"id": "F-101", "type": "FURNACE", "name": "Crude Charge Heater"},
    {"id": "C-101", "type": "COLUMN", "name": "Atmospheric Distillation Column"},
    {"id": "E-101A", "type": "HEAT_EXCHANGER", "name": "Overhead Condenser A"},
    {"id": "E-101B", "type": "HEAT_EXCHANGER", "name": "Overhead Condenser B"},
    {"id": "V-102", "type": "VESSEL", "name": "Overhead Reflux Drum"},
    {"id": "P-101A", "type": "PUMP", "name": "Reflux Pump A (Lead)"},
    {"id": "P-101B", "type": "PUMP", "name": "Reflux Pump B (Lag)"},
    {"id": "K-101A", "type": "COMPRESSOR", "name": "Wet Gas Compressor"}
  ],
  "piping_lines": [
    {"line_tag": "12\"-HC-1001-A1A-CS-H", "from_node": "F-101", "to_node": "C-101", "fluid": "Crude Hydrocarbon", "size_in": 12},
    {"line_tag": "8\"-OVHD-1002-B1A-CS-N", "from_node": "C-101", "to_node": "E-101A/B", "fluid": "Overhead Vapor", "size_in": 8},
    {"line_tag": "8\"-COND-1002-B1A-CS-N", "from_node": "E-101A/B", "to_node": "V-102", "fluid": "Condensed Liquid", "size_in": 8},
    {"line_tag": "4\"-RFLX-1003-A1A-CS-C", "from_node": "V-102", "to_node": "C-101", "fluid": "Hydrocarbon Reflux", "size_in": 4},
    {"line_tag": "4\"-DIST-1004-A1A-CS-N", "from_node": "P-101A/B", "to_node": "BATTERY_LIMIT", "fluid": "Naphtha Distillate", "size_in": 4},
    {"line_tag": "4\"-VAP-1005-B1A-CS-N", "from_node": "V-102", "to_node": "K-101A", "fluid": "Wet Hydrocarbon Gas", "size_in": 4},
    {"line_tag": "2\"-FG-2005-C1A-SS-N", "from_node": "FUEL_GAS_HEADER", "to_node": "F-101", "fluid": "Fuel Gas", "size_in": 2}
  ],
  "control_loops": [
    {
      "loop_id": "LOOP-101",
      "function": "Feed Flow Control",
      "sensor": "FT-101",
      "controller": "FIC-101",
      "final_element": "FCV-101",
      "monitored_line": "12\"-HC-1001-A1A-CS-H"
    },
    {
      "loop_id": "LOOP-201",
      "function": "Reflux Drum Pressure Control",
      "sensor": "PT-201",
      "controller": "PIC-201",
      "final_element": "PCV-201",
      "monitored_line": "4\"-VAP-1005-B1A-CS-N"
    },
    {
      "loop_id": "LOOP-102",
      "function": "Reflux Drum Hydrocarbon Level Control",
      "sensor": "LT-102",
      "controller": "LIC-102",
      "final_element": "LCV-102",
      "monitored_line": "4\"-DIST-1004-A1A-CS-N"
    },
    {
      "loop_id": "LOOP-301",
      "function": "Overhead Vapor Temperature Control",
      "sensor": "TT-301",
      "controller": "TIC-301",
      "final_element": "TCV-301",
      "monitored_line": "4\"-RFLX-1003-A1A-CS-C"
    }
  ],
  "safety_interlocks": [
    {
      "interlock_id": "ESD-INT-01",
      "trigger": "Low Low Pressure in Fuel Gas OR High High Temperature in F-101",
      "action": "Trip ESD-XV-204 to CLOSED state within 1000ms",
      "valve_tag": "ESD-XV-204",
      "line_tag": "2\"-FG-2005-C1A-SS-N"
    },
    {
      "interlock_id": "PSV-RELIEF-01",
      "trigger": "Pressure in V-102 >= 22.0 bar",
      "action": "Relieve to Flare Header FLARE-100",
      "valve_tag": "PSV-301",
      "set_pressure_bar": 22.0
    }
  ]
}
```

---

### 2.3 Dataset C: Multi-Page OISD / ASME Standard Excerpt (`STANDARDS_KNOWLEDGE_SUITE`)

#### 2.3.1 Structure & Scope of Standards Document
This multi-page technical specification combines two gold-standard engineering codes governing Indian and international petrochemical refineries:
- **OISD-STD-118**: *Layouts for Oil and Gas Installations* (Ministry of Petroleum and Natural Gas, Govt. of India).
- **ASME B31.3-2022**: *Process Piping Design & Inspection Code*.

#### 2.3.2 Dataset C: Complete Document Content

```markdown
# SOVEREIGN INDUSTRIAL COMPLIANCE MANUAL: REFINERY PROCESS PIPING & FACILITY LAYOUT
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
```

---

## 3. Automated Evaluation & Benchmark Harness Architecture

### 3.1 Three-Pillar Benchmark Architecture

```
+----------------------------------------------------------------------------------------------------+
|                       INDUSTRIAL EVALUATION & BENCHMARK HARNESS (Phase 3)                          |
+----------------------------------------------------------------------------------------------------+
|                                                                                                    |
|  +--------------------------------+  +--------------------------------+  +----------------------+  |
|  |     PILLAR 1: OCR & Vision     |  |    PILLAR 2: Retrieval RAG     |  | PILLAR 3: Deliverable|  |
|  |       Extraction Scoring       |  |      MRR & Precision@k         |  |   & Zero Regression  |  |
|  +--------------------------------+  +--------------------------------+  +----------------------+  |
|  | - Character Error Rate (CER)   |  | - Mean Reciprocal Rank (MRR@10)|  | - OpenXML .docx Val  |  |
|  | - Key-Value F1 (Asset, Wall, P)|  | - Top-3 Precision >= 95% (P@3) |  | - OpenXML .xlsx Val  |  |
|  | - Table Cell Parsing Match %   |  | - MAP@10 & NDCG@10             |  | - 142/142 Regression |  |
|  | - Symbol Bounding Box IoU>=0.70|  | - Chunk Provenance Coverage    |  | - Zero Network Egress|  |
|  +--------------------------------+  +--------------------------------+  +----------------------+  |
|                                                  |                                                 |
|                                       +----------v----------+                                      |
|                                       | Quantitative Audit  |                                      |
|                                       | Metric JSON Ledger  |                                      |
|                                       +---------------------+                                      |
+----------------------------------------------------------------------------------------------------+
```

### 3.2 Pillar 1: OCR & Vision Confidence Scoring Metrics
1. **Key Field Extraction Metrics**:
   - $\text{Precision} = \frac{TP}{TP + FP}$, $\text{Recall} = \frac{TP}{TP + FN}$, $F_1 = 2 \cdot \frac{P \cdot R}{P + R}$.
   - Evaluated across: `asset_id`, `inspection_date`, `nominal_wall_mm`, `measured_wall_mm`, `hydrostatic_pressure_bar`, `corrosion_rate_mm_yr`, `overall_verdict`. Target: $F_1 \ge 0.98$.
2. **Table Parsing Matrix Accuracy**:
   - Exact cell match percentage: $\text{Cell Accuracy} = \frac{\text{Correct Cells}}{\text{Total Cells}} \times 100\%$. Target: $\ge 96.0\%$.
3. **P&ID Visual Symbol & Tag Bounding Box IoU**:
   - $\text{IoU} = \frac{\text{Area of Overlap}}{\text{Area of Union}} = \frac{|B_{\text{pred}} \cap B_{\text{gt}}|}{|B_{\text{pred}} \cup B_{\text{gt}}|}$. Target: $\text{Mean IoU} \ge 0.75$, with 100% tag recall.

### 3.3 Pillar 2: Retrieval Benchmark Suite (MRR & Top-3 Precision $\ge 95\%$)

#### 3.3.1 Mathematical Formulations
1. **Precision@k ($P@k$)**:
   $$P@k = \frac{|\text{Relevant Chunks in Top-}k|}{k}$$
   For a query set $Q$:
   $$\text{Mean } P@k = \frac{1}{|Q|} \sum_{q \in Q} P_q@k$$
   **Acceptance Target**: $\text{Mean } P@3 \ge 0.95$ ($95.0\%$).

2. **Mean Reciprocal Rank ($MRR@k$)**:
   $$MRR@k = \frac{1}{|Q|} \sum_{q \in Q} \frac{1}{\text{rank}_q}$$
   Where $\text{rank}_q$ is the rank position of the *first* relevant chunk in the retrieval list. Target: $MRR \ge 0.90$.

3. **Normalized Discounted Cumulative Gain ($NDCG@k$)**:
   $$DCG@k = \sum_{i=1}^k \frac{2^{rel_i} - 1}{\log_2(i + 1)}, \quad NDCG@k = \frac{DCG@k}{IDCG@k}$$
   Target: $NDCG@3 \ge 0.92$.

4. **Provenance Citation Coverage**:
   $$\text{Citation Coverage} = \frac{\text{Verified Grounded Citations}}{\text{Total Generated Claim Assertions}} \times 100\%$$
   Target: $100.0\%$.

#### 3.3.2 30-Query Benchmark Test Suite (`BENCHMARK_GOLDEN_QUERIES`)

```python
BENCHMARK_GOLDEN_QUERIES = [
    # Category 1: P&ID Equipment & Line Connectivity (10 Queries)
    {
        "query_id": "PID-Q01",
        "query": "Which piping line connects Furnace F-101 crude heater outlet to Column C-101 distillation tower?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["12\"-HC-1001-A1A-CS-H", "F-101", "C-101"],
        "category": "PID_CONNECTIVITY"
    },
    {
        "query_id": "PID-Q02",
        "query": "What are the instrumentation tag IDs for the crude feed flow control loop on line 12-HC-1001?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["FT-101", "FIC-101", "FCV-101"],
        "category": "PID_INSTRUMENTATION"
    },
    {
        "query_id": "PID-Q03",
        "query": "What is the tag ID, set pressure, and destination header for the safety relief valve protecting Reflux Drum V-102?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["PSV-301", "22.0 bar", "FLARE-100"],
        "category": "PID_SAFETY"
    },
    {
        "query_id": "PID-Q04",
        "query": "Identify the emergency shutdown valve on the fuel gas line to furnace F-101 and its fail position.",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["ESD-XV-204", "2\"-FG-2005-C1A-SS-N", "Fail-Close"],
        "category": "PID_SAFETY"
    },
    {
        "query_id": "PID-Q05",
        "query": "What pump tags take suction from Reflux Drum V-102 and what are their discharge lines?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["P-101A", "P-101B", "4\"-RFLX-1003", "4\"-DIST-1004"],
        "category": "PID_EQUIPMENT"
    },
    {
        "query_id": "PID-Q06",
        "query": "Which compressor handles overhead wet gas off Reflux Drum V-102 line 4-VAP-1005?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["K-101A", "Wet Gas Compressor"],
        "category": "PID_EQUIPMENT"
    },
    {
        "query_id": "PID-Q07",
        "query": "How is overhead vapor temperature from C-101 controlled and what control valve is actuated?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["TT-301", "TIC-301", "TCV-301", "4\"-RFLX-1003"],
        "category": "PID_INSTRUMENTATION"
    },
    {
        "query_id": "PID-Q08",
        "query": "What level transmitter monitors liquid level in the boot of Reflux Drum V-102?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["LT-102", "LIC-102", "LCV-102"],
        "category": "PID_INSTRUMENTATION"
    },
    {
        "query_id": "PID-Q09",
        "query": "What is the line specification and size for column overhead vapor entering condenser E-101A/B?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["8\"-OVHD-1002-B1A-CS-N", "8 inch"],
        "category": "PID_PIPING"
    },
    {
        "query_id": "PID-Q10",
        "query": "What is the pressure control loop tag on the overhead vapor line off V-102?",
        "expected_doc": "PID_CDU_102",
        "ground_truth_anchors": ["PT-201", "PIC-201", "PCV-201"],
        "category": "PID_INSTRUMENTATION"
    },

    # Category 2: OISD-118 Facility Layout & Separation Distances (10 Queries)
    {
        "query_id": "OISD-Q01",
        "query": "What is the mandatory minimum safety separation distance between Fired Heater F-101 and Reflux Drum V-102 per OISD-118 Table 1.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["20.0 m", "Fired Heater", "Reflux Drum V-102"],
        "category": "OISD_SEPARATION"
    },
    {
        "query_id": "OISD-Q02",
        "query": "What is the required minimum distance between Fired Heater F-101 and Distillation Column C-101 in OISD-118?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["15.0 m", "F-101", "C-101"],
        "category": "OISD_SEPARATION"
    },
    {
        "query_id": "OISD-Q03",
        "query": "What is the minimum separation distance between Central Control Room and process units in OISD-118?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["30.0 m", "Blast-Proof", "Control Room"],
        "category": "OISD_SEPARATION"
    },
    {
        "query_id": "OISD-Q04",
        "query": "What is the minimum distance required between Flare Stack and process equipment per OISD-118?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["90.0 m", "Flare Stack"],
        "category": "OISD_SEPARATION"
    },
    {
        "query_id": "OISD-Q05",
        "query": "What are the orientation rules regarding prevailing wind direction for fired heaters in OISD-118 Clause 1.2.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["upwind or cross-wind", "Clause 1.2.1", "wind rose data"],
        "category": "OISD_LAYOUT"
    },
    {
        "query_id": "OISD-Q06",
        "query": "What are the road width and vertical clearance requirements for emergency access in OISD-118 Clause 1.2.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["6.0 meters", "5.0 meters", "Clause 1.2.2"],
        "category": "OISD_SAFETY"
    },
    {
        "query_id": "OISD-Q07",
        "query": "What is the maximum spacing between fire water hydrants and monitors under OISD-118 Clause 1.4.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["30.0 meters", "Clause 1.4.1", "perimeter"],
        "category": "OISD_FIRE_WATER"
    },
    {
        "query_id": "OISD-Q08",
        "query": "What residual pressure and flow capacity must be maintained in the fire water ring main per OISD-118 Clause 1.4.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["7.0 kg/cm2", "4100 Litres Per Minute", "0.70 MPa"],
        "category": "OISD_FIRE_WATER"
    },
    {
        "query_id": "OISD-Q09",
        "query": "What is the separation distance between Atmospheric Storage Tank Farm and Fired Heaters per OISD-118 Table 1.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["45.0 m", "Storage Tank Farm", "Fired Heater"],
        "category": "OISD_SEPARATION"
    },
    {
        "query_id": "OISD-Q10",
        "query": "What authority must grant permission if physical distance between F-101 and V-102 is less than 20 meters per OISD-118-W01?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["PESO", "Chief Controller of Explosives", "OISD Safety Directorate"],
        "category": "OISD_MANDATE"
    },

    # Category 3: ASME B31.3 Piping Design & Inspection Code (10 Queries)
    {
        "query_id": "ASME-Q01",
        "query": "What is the formula for straight pipe pressure design thickness in ASME B31.3 Clause 304.1.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["P * D / (2 * (S * E * W + P * Y))", "Clause 304.1.2", "t_m = t + c"],
        "category": "ASME_FORMULA"
    },
    {
        "query_id": "ASME-Q02",
        "query": "What is the basic allowable stress S for ASTM A106 Grade B carbon steel at 200 deg C per ASME B31.3 Table 2.1?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["137.9 MPa", "20.0 ksi", "ASTM A106"],
        "category": "ASME_STRESS"
    },
    {
        "query_id": "ASME-Q03",
        "query": "What is the quality factor E for seamless pipe vs electric resistance welded (ERW) pipe in ASME B31.3?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["Seamless = 1.00", "ERW = 0.85", "Quality factor"],
        "category": "ASME_QUALITY"
    },
    {
        "query_id": "ASME-Q04",
        "query": "What is the formula for calculating hydrostatic leak test pressure in ASME B31.3 Clause 345.4.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["P_T = 1.5 * P * (S_T / S)", "Clause 345.4.2", "Hydrostatic Leak Testing"],
        "category": "ASME_HYDROTEST"
    },
    {
        "query_id": "ASME-Q05",
        "query": "What is the allowable length of crack indications in welds under ASME B31.3 Table 2.2 for all service categories?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["Zero", "None Allowable", "Table 2.2"],
        "category": "ASME_WELD_LIMIT"
    },
    {
        "query_id": "ASME-Q06",
        "query": "What is the maximum allowable incomplete penetration LOP in Normal Fluid Service welds per ASME B31.3 Table 2.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["1.0 mm", "0.2 * t_w", "Incomplete Penetration"],
        "category": "ASME_WELD_LIMIT"
    },
    {
        "query_id": "ASME-Q07",
        "query": "What is the temperature coefficient Y for ferritic steels below 482 deg C in ASME B31.3 Clause 304.1.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["Y = 0.40", "ferritic steels", "482"],
        "category": "ASME_FORMULA"
    },
    {
        "query_id": "ASME-Q08",
        "query": "What is the allowable stress value S for ASTM A312 Grade TP316L stainless steel at 200 deg C?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["102.7 MPa", "14.9 ksi", "TP316L"],
        "category": "ASME_STRESS"
    },
    {
        "query_id": "ASME-Q09",
        "query": "What is the mandatory action upon detecting linear crack indications in weld seams per ASME-B313-N04?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["IMMEDIATE UNCONDITIONAL REJECTION", "WPS-BRL-042", "100% volumetric"],
        "category": "ASME_REPAIR"
    },
    {
        "query_id": "ASME-Q10",
        "query": "What corrosion and erosion allowance c is specified for sour crude service in ASME B31.3 Clause 304.1.2?",
        "expected_doc": "STD_OISD_ASME",
        "ground_truth_anchors": ["3.00 mm", "sour crude service", "c = 3.00"],
        "category": "ASME_DESIGN"
    }
]
```

---

## 4. Benchmark Harness Implementation Design

### 4.1 Evaluation Script Architecture (`tests/benchmark_industrial_rag_harness.py`)
The benchmark harness is designed as a standalone, zero-dependency, automated evaluation module that can run both as part of `unittest` and as a quantitative CLI evaluation reporting JSON scorecards.

#### 4.1.1 Class Hierarchy & Components
```python
class IndustrialEvaluationHarness:
    """
    Automated Quantitative Evaluation & Regression Benchmark Harness for Sovereign AI Workbench.
    Evaluates:
      1. OCR & Key-Value Extraction Fidelity
      2. Hybrid RAG Retrieval (MRR@10, P@1, P@3, P@5, MAP@10, NDCG@10, Provenance Coverage)
      3. OpenXML Deliverables Validation (.docx / .xlsx)
      4. Zero Regression over 142 Baseline Tests & Zero External Network Egress
    """

    def __init__(self, output_dir: Optional[str] = None):
        self.chunker = HierarchicalChunker(chunk_size=384, chunk_overlap=48)
        self.retriever = HybridRetriever()
        self.ocr_parser = ScannedDocumentParser()
        self.auditor = SovereigntyAuditor(auto_install_interceptor=True)
        self.results_ledger: Dict[str, Any] = {}
```

#### 4.1.2 Evaluation Algorithm Logic
1. **Indexing Ground-Truth Knowledge Base**:
   - Ingest `NDT_INSPECTION_SCAN_SUITE` (Scanned inspection report), `PID_REFINERY_UNIT_SUITE` (P&ID diagram text & topology specification), and `STANDARDS_KNOWLEDGE_SUITE` (OISD-118 & ASME B31.3 standard document).
   - Generates deterministic chunks with hierarchical ancestry (`STD-OISD-ASME > Chapter 1 > Table 1.1`).
2. **Executing 30-Query Retrieval Battery**:
   - For each query $q \in Q$:
     - Query Hybrid Retriever with RRF ($\alpha = 0.5, k_{\text{RRF}} = 60, \text{top\_k} = 5$).
     - For retrieved chunks at rank $1 \dots 5$:
       - Check if chunk text contains all required `ground_truth_anchors` and belongs to `expected_doc`.
       - Compute binary relevance indicator $rel_i \in \{0, 1\}$.
     - Compute $P_q@1, P_q@3, P_q@5$.
     - Find first rank $r$ where $rel_r = 1$, compute $\text{RR}_q = \frac{1}{r}$ (or $0$ if not found).
     - Compute Average Precision $AP_q = \frac{1}{\sum rel_i} \sum_{k=1}^5 P_q@k \cdot rel_k$.
     - Compute $NDCG_q@3$ and $NDCG_q@10$.
3. **Aggregate Metric Computation & Target Verification**:
   - Calculate Mean $P@3$:
     $$\bar{P}@3 = \frac{1}{30} \sum_{i=1}^{30} P_i@3$$
     Assert $\bar{P}@3 \ge 0.95$ ($95.0\%$).
   - Calculate MRR@10:
     $$\text{MRR} = \frac{1}{30} \sum_{i=1}^{30} \text{RR}_i$$
     Assert $\text{MRR} \ge 0.90$.
   - Calculate Mean $NDCG@3 \ge 0.92$.
4. **Deliverable & Regression Verification**:
   - Run end-to-end multi-step workflow on NDT scan + OISD/ASME standard -> Generate `.docx` Approval Note + `.xlsx` Audit Workbook.
   - Inspect `.docx` OpenXML archive (`word/document.xml`, `word/styles.xml`) verifying table structure, findings, citations, and compliance remarks.
   - Inspect `.xlsx` OpenXML archive verifying sheets, KPI summary, and provenance log.
   - Execute all 142 baseline tests via `unittest.TestLoader().discover()` ensuring `result.wasSuccessful() == True` with 0 failures, 0 errors, and 0 external network egress blocked events.

---

## 5. Verification & Validation Plan

### 5.1 Verification Checklist
| # | Requirement | Metric / Criterion | Target | Verification Method |
|---|-------------|-------------------|--------|---------------------|
| 1 | Scanned NDT Dataset | Multi-point UT (12 pts), MT crack defect, RT weld table, noise simulation | Complete spec & data | Direct inspection & mock parsing |
| 2 | Complex P&ID Dataset | 8 equipment, 7 lines, 4 control loops, 2 ESD safety interlocks, 14 bounding boxes | Complete spec & graph | Graph validation test |
| 3 | OISD / ASME Standards | OISD-118 Table 1.1 matrix, ASME B31.3 Eq 1 wall thickness, Table 2.1 stress | Complete spec & text | Chunker & RAG test |
| 4 | Retrieval Precision | Mean Top-3 Precision ($P@3$) on 30 golden refinery queries | $\ge 95.0\%$ | Automated evaluation script |
| 5 | Retrieval MRR | Mean Reciprocal Rank ($MRR@10$) | $\ge 0.90$ | Automated evaluation script |
| 6 | Deliverable Fidelity | Valid OpenXML `.docx` and multi-sheet `.xlsx` files generated | 100% schema valid | Zip/XML parser inspection |
| 7 | Zero Regressions | Full existing test suite execution | 142/142 tests pass | `python -m tests.run_all_tests` |
| 8 | Network Sovereignty | External egress attempts during entire benchmark execution | Exactly 0 | Sovereignty socket auditor |

---

## 6. Recommendations for Implementer / Downstream Phases

1. **Tag & Equipment Normalization Engine**: Implement a regex and dictionary-based normalizer recognizing standard refinery equipment prefixes (`K-` Compressor, `V-` Vessel, `E-` Exchanger, `C-` Column, `F-` Furnace, `P-` Pump, `TK-` Storage Tank, `PSV-` Safety Valve, `XV-` Emergency Valve) to resolve fuzzy references in queries (e.g., `Compressor 101A` $\rightarrow$ `K-101A`).
2. **Multi-Tier Chunker Table Preservation**: Ensure the hierarchical chunker preserves markdown table headers across split table chunks, preventing table rows from losing column context.
3. **P&ID Graph Querying Extension**: Support hybrid graph-text retrieval combining vector semantic similarity with spatial connectivity hops (e.g. "What valve isolates line X?" traverses the graph from Line X to adjacent Valve Y).
4. **Continuous Benchmark Integration**: Add `test_benchmark_industrial_rag_harness.py` to `tests/integration/` so that future feature additions are continuously gated by the $P@3 \ge 95\%$ and 0-regression criteria.

---
