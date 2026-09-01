# Technical Specification & Algorithmic Design: P&ID Drawing Intelligence, Refinery Normalization & Multi-Tier SOP Chunker

**Document ID**: SPEC-EXP2-PID-SOP-001  
**Author**: Explorer 2 (P&ID & Industrial Drawing Spec Miner)  
**Target Milestone**: Phase 3 Industrial Multimodal & RAG Enhancement  
**Status**: APPROVED SPECIFICATION  
**Security / Sovereignty**: RESTRICTED / 100% AIR-GAPPED LOCAL OPERATION  

---

## 1. Executive Summary & Problem Scope

Industrial process facilities—such as crude oil refineries, petrochemical plants, gas processing terminals, and power stations—rely heavily on Piping and Instrumentation Diagrams (P&IDs) and Standard Operating Procedures (SOPs). Existing generic multimodal document parsers fail when processing industrial drawings and technical specifications due to:
1. **Unstructured P&ID Visuals**: Complex overlapping vector/raster lines, dense ISA-5.1 instrument bubbles, non-standard valve symbols, and disconnected alphanumeric tag annotations.
2. **Refinery Jargon & Tag Fragmentation**: Non-standard equipment tags (`01-K101A`, `K-101 A`, `COMP-101A`), OCR noise (`P-I0IA` vs `P-101A`), and plant-specific naming variations across unit trains.
3. **Naive SOP Chunking**: Arbitrary token-window splitting that fractures critical safety/warning banners (`DANGER`, `WARNING`), splits mathematical retirement equations ($t_{\text{min}}$ calculations), and breaks table rows across chunks without header context.

This specification delivers the complete mathematical, algorithmic, and data model designs for an air-gapped, zero-network-egress industrial document intelligence engine within the **Sovereign AI Workbench**.

```
+----------------------------------------------------------------------------------------------------------------+
|                                    Phase 3 Industrial Multimodal Engine                                        |
+----------------------------------------------------------------------------------------------------------------+
|  +-------------------------------------+   +------------------------------------+   +-----------------------+  |
|  |     Scanned P&ID Intelligence       |   |   Refinery Tag Normalizer Engine   |   | Multi-Tier SOP Chunker|  |
|  |  - ISA-5.1 Bubble Detector          |   |  - Regex Grammar & Tokenizer       |   | - 4-Tier Hierarchy    |  |
|  |  - Valve / Equipment Symbology      |   |  - OCR Error Correction Matrix     |   | - Atomic Alert Blocks |  |
|  |  - Line Tag & Spec Parser           |   |  - Category Canonicalizer (K,V,E)  |   | - Table Re-headering  |  |
|  +------------------+------------------+   +-----------------+------------------+   +-----------+-----------+  |
|                     |                                        |                                  |              |
|  +------------------v----------------------------------------v----------------------------------v-----------+  |
|  |                              Coordinate-Grounded Spatial & Connectivity Graph                            |  |
|  |  - Bounding Box Normalization [0, 1000]       - Radial & Ray-Cast Spatial Association                    |  |
|  |  - Directed Flow Graph G = (V, E)             - Upstream / Downstream Isolation Path Tracing             |  |
|  +----------------------------------------------------------------------------------------------------------+  |
+----------------------------------------------------------------------------------------------------------------+
```

---

## 2. Scanned P&ID Drawing Intelligence & Symbol Extraction

### 2.1 Industrial Standards & Symbology Baseline
The P&ID intelligence engine adheres to the following core engineering standards:
- **ISA-5.1 (2009)**: *Instrumentation Symbols and Identification*
- **ISO 10628-1/2**: *Flow diagrams for process plants — General rules & Graphical symbols*
- **PIP PIC001**: *Process Industry Practices — Piping and Instrumentation Diagram Documentation Criteria*
- **API 570 / ASME B31.3**: *Process Piping Inspection & Design Nomenclature*

### 2.2 Industrial Component Catalog & Visual Signatures

| Component Category | Standard Prefix / Code | Visual Feature Geometry | Geometric & OCR Signature |
|:---|:---|:---|:---|
| **Gate Valve** | `HV`, `V`, `XV` | Bow-tie / two opposing triangles touching at apex | Triangular apex-to-apex contour `⧓`, aspect ratio $\approx 1.0$, in-line with pipe vector |
| **Globe Valve** | `HV`, `FCV`, `PCV` | Bow-tie with solid or open center circular disc | Two triangles with central circle, indicative of throttling service |
| **Check Valve** | `NRV`, `CKV` | Bow-tie with directional flap/bar or triangle arrow | Asymmetric bow-tie or single triangle with perpendicular retaining line |
| **Ball Valve** | `XV`, `BV` | Bow-tie with circle in center and actuator bar | Opposing triangles + solid dot in center |
| **Control Valve** | `FCV`, `PCV`, `TCV`, `LCV`, `XV` | Valve body symbol topped with actuator diaphragm | Diaphragm dome (half-circle/mushroom) or motor box (`M`) connected via stem |
| **Safety / Relief Valve** | `PSV`, `PRV`, `TSV` | Angled discharge 90° nozzle with spring/weight top | Angle-body valve with right-angle discharge vector and spring cap |
| **Centrifugal Pump** | `P-`, `GA-`, `PMP-` | Circle with tangential discharge & center suction | Circle contour ($\varnothing \ge 24\text{px}$) with orthogonal suction and tangential discharge |
| **Reciprocating Pump** | `P-`, `GA-` | Trapezoid/rectangle with dual opposing piston rods | Rectangular box with stroke indicator lines |
| **Positive Displacement** | `P-`, `PD-` | Dual interlocking circles or eccentric rotor | Twin overlapping circular contours with interior flow direction arrows |
| **Centrifugal Compressor** | `K-`, `GB-`, `C-` | Trapezoid tapering in the direction of flow | Asymmetric quadrilateral with narrow discharge indicating gas compression |
| **Reciprocating Compressor**| `K-`, `GB-` | Stepped cylinder with piston / connecting rod | Cylinder block with crankshaft / driver housing |
| **Separation Column / Tower**| `C-`, `T-`, `DA-` | Tall vertical cylinder with tray dash-lines | High aspect-ratio rectangle ($H/W \ge 3.0$) with internal horizontal dashes |
| **Pressure Vessel / Drum** | `V-`, `D-`, `FA-` | Horizontal or vertical cylinder with dished heads | Rectangle with semi-elliptical ends (2:1 ASME torispherical heads) |
| **Heat Exchanger** | `E-`, `HEX-`, `EA-` | Shell circle with internal U-tube / wavy line | Shell-and-tube circle with internal bundle lines or double-pipe concentric arcs |
| **Storage Tank** | `TK-`, `FB-` | Broad flat-bottom cylinder with conical/floating roof| Wide rectangle ($W/H \ge 1.5$) with flat bottom and pitched roof line |

### 2.3 ISA-5.1 Instrument Loop & Bubble Grammar

Instrument bubbles encode variable, function, and mounting location:

1. **Bubble Geometry**:
   - *Field Mounted*: Plain circular contour `○`.
   - *Primary Control Room / DCS*: Circular contour with solid horizontal center chord `⦵`.
   - *Auxiliary / Behind Panel*: Circular contour with dashed horizontal chord.
   - *Shared Display / PLC / DCS*: Circle inscribed inside a square box `⊡`.

2. **Letter Coding Rules (ISA-5.1 Table 1)**:
   - **First Letter (Measured/Initiating Variable)**:
     - `F`: Flow rate
     - `P`: Pressure / Vacuum
     - `T`: Temperature
     - `L`: Level
     - `A`: Analysis (pH, O2, GC, conductivity)
     - `X`: Emergency / Unclassified (e.g. `XV` = Emergency Shutdown Valve)
     - `D`: Density / Differential (modifier: `PD` = Pressure Differential)
     - `Z`: Position / Dimension (e.g. `ZT` = Valve Position Transmitter)
   - **Succeeding Letters (Readout / Output Function)**:
     - `T`: Transmitter
     - `I`: Indicator
     - `C`: Controller
     - `V`: Valve (Control / Actuated)
     - `S`: Switch
     - `A`: Alarm (e.g. `PAH` = Pressure Alarm High, `LALL` = Level Alarm Low-Low)
     - `E`: Element (Primary Sensor, e.g. Orifice Plate, RTD)
     - `Y`: Auxiliary Computing Relay / Converter (e.g. `FY` = I/P Converter)
   - **Loop Identifier**: Numeric sequence (e.g. `101`, `204`, `3001`, suffix `A`/`B`).

### 2.4 Process Line Tagging Grammar
Line tags follow the standardized petrochemical format:
$$\underbrace{\text{6"}}_{\text{Nominal Size}} - \underbrace{\text{HC}}_{\text{Fluid Service}} - \underbrace{\text{10402}}_{\text{Line Number}} - \underbrace{\text{A1A}}_{\text{Piping Spec}} - \underbrace{\text{H}}_{\text{Insulation / Tracing}}$$

- **Fluid Service Codes**: `HC` (Hydrocarbon), `CWS` / `CWR` (Cooling Water Supply/Return), `STM` / `HPSTM` / `LPSTM` (Steam), `IA` / `PA` (Instrument/Plant Air), `N2` (Nitrogen), `FLR` (Flare Header), `BD` (Blowdown), `SLOP` (Slop Oil), `FO` / `FG` (Fuel Oil/Gas).
- **Piping Spec Codes**: `A1A` (ANSI 150# Carbon Steel), `B1` (ANSI 300# Carbon Steel), `C1` (ANSI 600# Alloy Steel), `S1` (Stainless Steel 316L).
- **Insulation Codes**: `H` (Hot Conservation), `C` (Cold Conservation), `P` (Personnel Protection), `ET` (Electric Traced), `ST` (Steam Traced), `N` (None).

---

## 3. Coordinate-Grounded Bounding Boxes & Spatial Connectivity Graph

### 3.1 Coordinate System & Bounding Box Representation
To support uniform spatial reasoning across heterogeneous drawing resolutions (from 72 DPI screen previews to 600 DPI vector engineering plots), all bounding boxes are normalized to an integer grid $[0, 1000] \times [0, 1000]$:

$$\text{Normalized Box: } B = [y_{\min}, x_{\min}, y_{\max}, x_{\max}] \quad \text{where } 0 \le y_{\min} \le y_{\max} \le 1000, \; 0 \le x_{\min} \le x_{\max} \le 1000$$

Center point $(c_x, c_y)$ and dimensions $(w, h)$:
$$c_x = \frac{x_{\min} + x_{\max}}{2}, \quad c_y = \frac{y_{\min} + y_{\max}}{2}, \quad w = x_{\max} - x_{\min}, \quad h = y_{\max} - y_{\min}$$

### 3.2 Spatial Proximity & Multi-Stage Association

Tags and instrument bubbles are spatially associated with process lines and equipment through a 3-tier proximity engine:

```
+----------------------------------------------------------------------------------------+
|                                Spatial Association Stages                              |
+----------------------------------------------------------------------------------------+
|  Stage 1: Inscribed Bubble Containment                                                 |
|  - Checks if OCR text bounding box is inside circle contour: Dist(Text_center, C) < R  |
+-------------------------------------------+--------------------------------------------+
                                            |
|  Stage 2: Leader-Line Ray-Casting & Vector Intersection                                |
|  - Traces solid/dashed leader lines extending from bubble boundary to pipe/valve body   |
+-------------------------------------------+--------------------------------------------+
                                            |
|  Stage 3: Bounded Euclidean Edge Distance Fallback                                     |
|  - Computes edge-to-edge distance d_edge(B1, B2) <= Threshold_prox (default 45 units)  |
+----------------------------------------------------------------------------------------+
```

1. **Edge-to-Edge Distance Metric**:
   $$d_x = \max(0, |c_{x,1} - c_{x,2}| - \frac{w_1 + w_2}{2}), \quad d_y = \max(0, |c_{y,1} - c_{y,2}| - \frac{h_1 + h_2}{2})$$
   $$d_{\text{edge}}(B_1, B_2) = \sqrt{d_x^2 + d_y^2}$$

2. **Directional Leader-Line Tracking**:
   - Extract line skeletons using Zhang-Suen morphological thinning.
   - Detect line segments terminating within $\epsilon = 5\text{ units}$ of an instrument bubble perimeter.
   - Follow the segment path until it intersects an equipment boundary or valve node.

### 3.3 Directed Connectivity Graph Topology $G = (V, E)$

The full P&ID is parsed into a directed property graph:
- **Vertices $V$**:
  - $V_{\text{equip}}$: Process vessels, pumps, compressors, columns, tanks, heat exchangers.
  - $V_{\text{valve}}$: Manual, actuated, control, and relief valves.
  - $V_{\text{instrument}}$: Transmitters, indicators, controllers, logic elements (PLC/DCS).
  - $V_{\text{pipe\_segment}}$: Line segments tagged with diameter, service, and piping spec.
  - $V_{\text{junction}}$: Tees, branch points, reducers, and blind flanges.

- **Edges $E$**:
  - $E_{\text{flows\_to}}$: Process flow direction between equipment nozzles, valves, and pipes.
  - $E_{\text{monitors}}$: Instrument sensor monitoring physical state of pipe/vessel (e.g. `TT-301` $\xrightarrow{\text{monitors}}$ `E-102` outlet).
  - $E_{\text{actuates}}$: Controller or safety system signal driving a valve actuator (e.g. `FIC-101` $\xrightarrow{\text{actuates}}$ `FCV-101`, `ESD-PLC` $\xrightarrow{\text{actuates}}$ `XV-204`).
  - $E_{\text{attached\_to}}$: Direct mechanical mounting (e.g. `PSV-405A` mounted on `V-102` top nozzle).

---

## 4. Tag & Equipment Normalization Engine for Refinery Jargon

### 4.1 Refinery Prefix Standard & Canonical Mapping

Refineries use diverse, legacy, or multi-lingual tagging systems. The normalization engine translates all variants into an authoritative canonical schema:

| Equipment Prefix | Category Enum | Canonical Category Name | Description & Unit Context |
|:---|:---|:---|:---|
| `K-`, `GB-`, `C-`, `COMP-` | `COMPRESSOR` | Centrifugal / Reciprocating Compressor | Gas compression machines (Cracked gas, Wet gas, H2 make-up) |
| `V-`, `D-`, `FA-`, `DRUM-` | `VESSEL` | Pressure Vessel / Flash Drum / Separator | 2-phase/3-phase separators, knock-out pots, reflux drums |
| `E-`, `HEX-`, `EA-`, `HE-` | `HEAT_EXCHANGER` | Shell & Tube / Plate / Reboiler / Condenser | Heat transfer equipment, crude preheat trains, coolers |
| `C-`, `T-`, `DA-`, `TWR-` | `COLUMN` | Fractionation Column / Distillation Tower | Atmospheric/Vacuum columns, Strippers, Stabilizers, De-ethanizers |
| `TK-`, `FB-`, `ST-` | `STORAGE_TANK` | Atmospheric / Low-Pressure Storage Tank | Crude oil tanks, intermediate product storage, slop tanks |
| `P-`, `GA-`, `PMP-` | `PUMP` | Centrifugal / Positive Displacement Pump | Liquid fluid transfer pumps, boiler feedwater, reflux pumps |
| `F-`, `H-`, `BA-`, `FURN-`| `FIRED_HEATER` | Fired Heater / Process Furnace / Boiler | Atmospheric crude furnace, vacuum furnace, cracking heaters |
| `R-`, `DC-`, `REACT-` | `REACTOR` | Chemical Reactor / Hydrotreater / Reformer | Fixed-bed catalytic reactors, hydrocracking, CCR units |
| `FL-`, `FLR-` | `FLARE` | Flare Stack / Knock-out System | Emergency pressure relief & thermal oxidizer flares |
| `XV-`, `SDV-`, `BDV-`, `ESDV-` | `SHUTDOWN_VALVE` | Emergency Shutdown / Blowdown Valve | Automated safety isolation & emergency depressuring valves |
| `PSV-`, `PRV-`, `TSV-` | `SAFETY_VALVE` | Pressure Safety Valve / Thermal Relief Valve | Autonomous spring-loaded overpressure relief devices |
| `MOV-`, `GOV-` | `MOTOR_VALVE` | Motor-Operated Valve / Gear-Operated Valve | High-torque remote electric or gear driven block valves |
| `SP-`, `STR-`, `FLT-` | `STRAINER` | Strainer / Basket Filter / Cartridge Filter | Particulate separation strainers on pump suction |

### 4.2 OCR Character Confusion & Error Repair Matrix
Scanned documents frequently suffer from optical noise, character degradation, and resolution blurring. The normalizer applies deterministic character correction based on syntactic position:

$$\mathbf{M}_{\text{repair}} = \begin{cases} 
\text{Prefix Position (Alphabetic):} & \text{'0'} \to \text{'O'}, \; \text{'1'} \to \text{'I'}, \; \text{'5'} \to \text{'S'}, \; \text{'8'} \to \text{'B'} \\
\text{Numeric Sequence (Digits):} & \text{'O'/'o'} \to \text{'0'}, \; \text{'I'/'l'/'|'} \to \text{'1'}, \; \text{'S'/'s'} \to \text{'5'}, \; \text{'B'} \to \text{'8'}, \; \text{'Z'} \to \text{'2'} \\
\text{Suffix Suffix (Letters):} & \text{'0'} \to \text{'O'}, \; \text{'1'} \to \text{'I'}, \; \text{'8'} \to \text{'B'}
\end{cases}$$

**Examples**:
- `P-I0IA` $\to$ Prefix: `P`, Digits: `I` $\to$ `1`, `0` $\to$ `0`, `I` $\to$ `1`, Suffix: `A` $\implies$ `P-101A`
- `TK-5OIB` $\to$ Prefix: `TK`, Digits: `5` $\to$ `5`, `O` $\to$ `0`, `I` $\to$ `1`, Suffix: `B` $\implies$ `TK-501B`
- `K 101 A` $\to$ Stripped whitespace & hyphens inserted $\implies$ `K-101A`
- `01-V-102` $\to$ Unit: `01`, Category: `VESSEL`, Tag: `V-102` $\implies$ Canonical Tag: `01-V-102`

### 4.3 Disambiguation Rules for Contextual Conflicts
Some letters are ambiguous across standards (e.g. `C-` can denote a *Compressor* or a *Column*):
1. **Geometric Contour Clues**: If the bounding box aspect ratio $H/W \ge 2.5$ or contains internal horizontal tray dashes $\implies$ `COLUMN`. If bounded by a trapezoid or motor housing $\implies$ `COMPRESSOR`.
2. **Surrounding Instrumentation Clues**: If connected to `TI-` (temperature indicator) across multiple vertical elevation levels $\implies$ `COLUMN`. If connected to `ST-` (suction strainer) and `KO-` (knockout drum) $\implies$ `COMPRESSOR`.
3. **P&ID Title Block / Plant Section**: Unit 11 (Crude Distillation) defaults `C-` to `COLUMN`; Unit 22 (Gas Compression) defaults `C-` to `COMPRESSOR`.

---

## 5. Multi-Tier SOP Chunker & Critical Clause Preservation

### 5.1 4-Tier Document Hierarchy Model
Industrial Standard Operating Procedures (SOPs), OISD guidelines, and ASME/API engineering codes possess a deep nested logical hierarchy. Naive fixed-size chunking strips parent context. The **Multi-Tier SOP Chunker** preserves hierarchical ancestry breadcrumbs across 4 tiers:

```
[Tier 1: Document Root]
   └── OISD-STD-118: Safety in Lay-out and Design of Petroleum Refineries
         │
         ├── [Tier 2: Chapter / Major Section - H1]
         │     └── Section 4.0: Layout of Process Units
         │           │
         │           ├── [Tier 3: Sub-Section - H2]
         │           │     └── Section 4.2: Distances between Process Equipment
         │           │           │
         │           │           ├── [Tier 4: Operative Clause / Step - H3 / H4]
         │           │           │     └── Clause 4.2.1: Minimum Separation for Fired Heaters
         │           │           │           └── Text + Table: "Clearance >= 15.0 meters from Hydrocarbon Pumps"
```

**Breadcrumb Ancestry String**:
`"OISD-STD-118 > Section 4.0 Layout of Process Units > Section 4.2 Distances between Process Equipment > Clause 4.2.1 Minimum Separation for Fired Heaters"`

### 5.2 Atomic Safety & Alert Block Preservation
Industrial safety directives (OSHA 1910.119 Process Safety Management, OISD, NFPA) specify non-negotiable life-safety boundaries. 

1. **Safety Level Classification**:
   - `DANGER`: Immediate hazard leading to loss of life or catastrophic explosion (e.g. pyrophoric iron ignition during vessel opening).
   - `WARNING`: Serious hazard leading to severe injury or equipment destruction (e.g. overpressure above design margin).
   - `CAUTION`: Hazard leading to minor injury or process trip (e.g. thermal burns, seal flush loss).
   - `MANDATORY`: Regulatory or normative requirement (`SHALL`, `MUST`, `REQUIRED`).
   - `INFO` / `NOTE`: Operational tips or non-binding recommendations.

2. **Atomic Integrity Rules**:
   - **Pre-Chunking Detection**: Regex / AST scanner identifies safety headers: `r"^(DANGER|WARNING|CAUTION|MANDATORY|SAFETY NOTICE)\s*[:\-].*"`
   - **Zero-Split Invariant**: An alert block, including all of its bulleted sub-conditions and consequence descriptions, must be treated as a single indivisible token unit.
   - **Parent Step Binding**: If an alert block qualifies a specific operational step (e.g. *Step 3.2: Open bypass valve HV-101* followed by *WARNING: Rapid opening will cause cavitation*), the step and its safety warning are bound together in the same chunk.

### 5.3 Table Structure & Sub-Chunk Header Re-Injection Protocol
Engineering tables contain multi-parameter criteria (e.g. wall thickness retirement tables, pressure ratings, separation distances).

- **Rule 1 (Table Integrity)**: When a table fits within the maximum token budget ($N_{\text{table\_tokens}} \le 512$), the table is maintained in its entirety without splitting rows.
- **Rule 2 (Re-Headering Split Protocol)**: When a massive table spans multiple chunks ($N_{\text{table\_tokens}} > 512$), the chunker:
  1. Preserves the table title and column header definition (`| Asset ID | Min Thickness (mm) | Test Pressure (bar) | ... |`).
  2. Preserves the markdown alignment separator row (`|---|---|---|`).
  3. Re-injects the complete header block at the start of every generated sub-chunk, prepending `[Table Continued - Part K]`.
  4. Never splits an individual table row across chunks.

### 5.4 Normative Reference & Cross-Standard Extractor
The chunker scans and tags cross-standard normative references in chunk metadata:
- **Standards Patterns**: `ASME (?:Section\s+[IVXLCDM]+|B31\.\d|B16\.\d+)`, `OISD-(?:STD|RP|GDN)-\d+`, `API\s+(?:510|570|653|520|521|650|610)`, `ISO\s+\d+`, `NFPA\s+\d+`.
- Stored directly in `DocumentChunk.metadata["normative_references"] = ["ASME B31.3", "API 570 Section 5.3", "OISD-STD-118"]`.

---

## 6. Data Models & Schema Extensions

The following schemas extend `sovereign_workbench/common/schemas.py` to support full P&ID intelligence and hierarchical chunking while maintaining 100% backwards compatibility with existing Phase 0-2 data contracts.

```python
"""
Data models for Industrial P&ID Intelligence, Tag Normalization, and Multi-Tier SOP Chunking.
File: sovereign_workbench/common/schemas.py (Extensions)
"""

from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field


# ============================================================================
# 1. P&ID Drawing & Symbology Schemas
# ============================================================================

class PIDComponentCategory(str, Enum):
    """Refinery equipment and component classifications."""
    COMPRESSOR = "COMPRESSOR"
    VESSEL = "VESSEL"
    HEAT_EXCHANGER = "HEAT_EXCHANGER"
    COLUMN = "COLUMN"
    STORAGE_TANK = "STORAGE_TANK"
    PUMP = "PUMP"
    FIRED_HEATER = "FIRED_HEATER"
    REACTOR = "REACTOR"
    FLARE = "FLARE"
    VALVE_GATE = "VALVE_GATE"
    VALVE_GLOBE = "VALVE_GLOBE"
    VALVE_CHECK = "VALVE_CHECK"
    VALVE_BALL = "VALVE_BALL"
    VALVE_CONTROL = "VALVE_CONTROL"
    VALVE_SAFETY = "VALVE_SAFETY"
    VALVE_SHUTDOWN = "VALVE_SHUTDOWN"
    INSTRUMENT_BUBBLE = "INSTRUMENT_BUBBLE"
    LINE_SEGMENT = "LINE_SEGMENT"
    JUNCTION = "JUNCTION"
    UNKNOWN = "UNKNOWN"


class EdgeRelationshipType(str, Enum):
    """Directed topological connectivity edge types."""
    FLOWS_TO = "FLOWS_TO"                  # Process fluid piping connection
    MONITORS = "MONITORS"                  # Sensor reading process variable
    ACTUATES = "ACTUATES"                  # Controller or ESD signal actuating valve
    ATTACHED_TO = "ATTACHED_TO"            # Inline or nozzle mechanical mounting
    ASSOCIATED_TAG = "ASSOCIATED_TAG"      # Spatial label proximity linkage


class SafetyAlertLevel(str, Enum):
    """SOP critical safety clause severity."""
    NONE = "NONE"
    INFO = "INFO"
    MANDATORY = "MANDATORY"
    CAUTION = "CAUTION"
    WARNING = "WARNING"
    DANGER = "DANGER"


class BoundingBox(BaseModel):
    """Normalized coordinate bounding box on [0, 1000] integer grid."""
    ymin: int = Field(ge=0, le=1000, description="Top edge coordinate (0-1000)")
    xmin: int = Field(ge=0, le=1000, description="Left edge coordinate (0-1000)")
    ymax: int = Field(ge=0, le=1000, description="Bottom edge coordinate (0-1000)")
    xmax: int = Field(ge=0, le=1000, description="Right edge coordinate (0-1000)")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @property
    def center_x(self) -> float:
        return (self.xmin + self.xmax) / 2.0

    @property
    def center_y(self) -> float:
        return (self.ymin + self.ymax) / 2.0

    @property
    def width(self) -> int:
        return self.xmax - self.xmin

    @property
    def height(self) -> int:
        return self.ymax - self.ymin


class PIDSymbolNode(BaseModel):
    """Individual extracted equipment, valve, or instrument bubble node."""
    node_id: str = Field(description="Unique node identifier in drawing graph")
    category: PIDComponentCategory
    tag_label: Optional[str] = None
    canonical_tag: Optional[str] = None
    loop_number: Optional[str] = None
    variable_code: Optional[str] = None       # e.g., 'F', 'P', 'T', 'L'
    function_code: Optional[str] = None       # e.g., 'T', 'C', 'V', 'I'
    bounding_box: BoundingBox
    mounting_type: str = "FIELD"              # FIELD, DCS_PANEL, AUX_PANEL, PLC
    attributes: Dict[str, Any] = Field(default_factory=dict)


class PIDLineSegment(BaseModel):
    """Piping line or instrument signal segment in drawing."""
    line_id: str
    line_tag: Optional[str] = None            # e.g., '6"-HC-10402-A1A-H'
    nominal_size_inch: Optional[float] = None # e.g., 6.0
    fluid_service: Optional[str] = None       # e.g., 'HC', 'CWS', 'STM'
    line_sequence_no: Optional[str] = None    # e.g., '10402'
    piping_spec: Optional[str] = None         # e.g., 'A1A'
    insulation_type: Optional[str] = None     # e.g., 'H', 'ET', 'N'
    signal_type: str = "PROCESS_PIPING"       # PROCESS_PIPING, PNEUMATIC, ELECTRICAL, SOFTWARE
    start_point: Tuple[int, int]
    end_point: Tuple[int, int]
    bounding_box: Optional[BoundingBox] = None


class PIDConnectivityEdge(BaseModel):
    """Directed edge in topological P&ID connectivity graph."""
    source_node_id: str
    target_node_id: str
    edge_type: EdgeRelationshipType
    line_ref_id: Optional[str] = None
    signal_medium: Optional[str] = None       # e.g., 'FLUID', '4-20mA', 'MODBUS', 'AIR'
    attributes: Dict[str, Any] = Field(default_factory=dict)


class PIDDrawingGraph(BaseModel):
    """Complete structured representation of a parsed P&ID engineering drawing."""
    drawing_id: str
    drawing_number: str                       # e.g., 'DWG-REF-01-PID-104'
    title: str
    unit_area: str                            # e.g., 'Unit 01 - Crude Distillation'
    revision: str = "0"
    image_resolution_dpi: int = 300
    nodes: List[PIDSymbolNode] = Field(default_factory=list)
    lines: List[PIDLineSegment] = Field(default_factory=list)
    edges: List[PIDConnectivityEdge] = Field(default_factory=list)
    ocr_raw_tokens: List[Dict[str, Any]] = Field(default_factory=list)
    processing_time_ms: float = 0.0


# ============================================================================
# 2. Tag & Equipment Normalization Schemas
# ============================================================================

class NormalizedEquipmentTag(BaseModel):
    """Standardized representation of a refinery equipment tag."""
    raw_tag: str
    canonical_tag: str                        # e.g., 'K-101A'
    unit_code: Optional[str] = None           # e.g., '01', 'U-100'
    category: PIDComponentCategory
    prefix: str                               # e.g., 'K', 'V', 'E', 'P', 'XV'
    sequence_number: str                      # e.g., '101'
    suffix_train: Optional[str] = None        # e.g., 'A', 'B', 'X'
    standard_name: str                        # e.g., 'Cracked Gas Compressor K-101A'
    ocr_repaired: bool = False
    repair_log: List[str] = Field(default_factory=list)


class TagNormalizationRequest(BaseModel):
    """Request to normalize a single tag or batch of raw refinery strings."""
    raw_tags: List[str]
    context_unit_hint: Optional[str] = None


class TagNormalizationResponse(BaseModel):
    """Response containing normalized equipment tag mappings."""
    total_processed: int
    normalized_tags: List[NormalizedEquipmentTag]
    unresolved_tags: List[str] = Field(default_factory=list)


# ============================================================================
# 3. Multi-Tier Hierarchical SOP Chunker Schemas
# ============================================================================

class HierarchicalSOPChunk(BaseModel):
    """Enriched document chunk preserving deep document hierarchy and safety bounds."""
    chunk_id: str
    doc_id: str
    doc_name: str
    doc_hash: str
    tier_level: int = Field(ge=1, le=4, description="Hierarchy tier: 1=Doc, 2=Chapter, 3=Section, 4=Clause")
    breadcrumb_trail: List[str] = Field(default_factory=list)
    section_path: str
    page_number: Optional[int] = None
    chunk_index: int
    start_char: int = 0
    end_char: int = 0
    token_count: int = 0
    text: str
    safety_level: SafetyAlertLevel = SafetyAlertLevel.NONE
    safety_alerts: List[str] = Field(default_factory=list)
    normative_references: List[str] = Field(default_factory=list)
    is_table_block: bool = False
    table_headers: Optional[List[str]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SOPChunkingConfig(BaseModel):
    """Configuration governing hierarchical chunking and safety safeguards."""
    max_chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 50
    enforce_atomic_alerts: bool = True
    preserve_table_headers: bool = True
    extract_normative_refs: bool = True
    min_clause_length_chars: int = 20
```

---

## 7. Algorithmic Designs & Implementation Flows

### 7.1 Algorithm 1: Scanned P&ID Symbol Extraction & OCR Parsing Pipeline

```
Algorithm 1: ParseScannedPIDDrawing
Input: Image bytes / Path I, Drawing metadata (ID, Unit, Title)
Output: PIDDrawingGraph

1. Preprocessing:
   a. GrayImage = ConvertToGrayscale(I)
   b. CleanImage = AdaptiveThresholding(GrayImage, window=15, C=2)
   c. DeskewAngle = DetectHoughLinesAngle(CleanImage)
   d. RotatedImage = Rotate(CleanImage, -DeskewAngle)

2. Multi-Pass OCR & Token Extraction:
   a. RawTokens = LocalOCR.ExtractWordsWithBoxes(RotatedImage)
   b. NormalizedTokens = []
   c. for token in RawTokens:
        box = NormalizeBox(token.bbox, width=I.width, height=I.height) # map to [0, 1000]
        NormalizedTokens.append({text: token.text, bbox: box})

3. ISA-5.1 Instrument Bubble Detection:
   a. Circles = HoughCircles(GrayImage, minRadius=10, maxRadius=40)
   b. Bubbles = []
   c. for circle in Circles:
        c_box = BoundingBox(ymin=circle.y-circle.r, xmin=circle.x-circle.r, 
                            ymax=circle.y+circle.r, xmax=circle.x+circle.r)
        enclosed_tokens = [t for t in NormalizedTokens if InsideCircle(t.bbox.center, circle)]
        combined_text = JoinTokens(enclosed_tokens)
        parsed_tag = ParseISABubbleText(combined_text) # e.g. "FT-101", "XV-204"
        Bubbles.append(CreateBubbleNode(c_box, parsed_tag))

4. Valve & Rotating Equipment Detection:
   a. ValveContours = FindBowtieContourTemplates(CleanImage)
   b. PumpContours = FindPumpCirclesAndNozzles(CleanImage)
   c. EquipmentNodes = []
   d. for contour in (ValveContours + PumpContours):
        cat = ClassifyComponentCategory(contour)
        box = NormalizeBox(contour.bbox, I.width, I.height)
        nearby_tag = FindNearestTokenByRadius(box, NormalizedTokens, max_dist=45)
        canonical = TagNormalizer.Normalize(nearby_tag.text) if nearby_tag else None
        EquipmentNodes.append(PIDSymbolNode(category=cat, bounding_box=box, 
                                            tag_label=nearby_tag.text, canonical_tag=canonical))

5. Process Piping Line Tracing:
   a. Skeleton = ZhangSuenThinning(CleanImage)
   b. Segments = ProbabilisticHoughLines(Skeleton, minLineLength=30, maxLineGap=5)
   c. LineNodes = []
   d. for seg in Segments:
        nearby_line_tag = FindMatchingLinePattern(seg, NormalizedTokens)
        LineNodes.append(CreatePIDLineSegment(seg, nearby_line_tag))

6. Return ConstructPIDDrawingGraph(DrawingID, Bubbles, EquipmentNodes, LineNodes)
```

---

### 7.2 Algorithm 2: Spatial Proximity & Topological Connectivity Graph Construction

```
Algorithm 2: BuildSpatialConnectivityGraph
Input: Nodes V_symbols, Lines L_piping, Tokens T_ocr
Output: List[PIDConnectivityEdge]

1. Initialize Edges = []

2. Process Flow Connectivity (Equipment -> Line -> Valve -> Equipment):
   a. for line in L_piping:
        src_nodes = FindNodesIntersectingPoint(line.start_point, V_symbols, tolerance=8)
        tgt_nodes = FindNodesIntersectingPoint(line.end_point, V_symbols, tolerance=8)
        for s in src_nodes:
            for t in tgt_nodes:
                if s.node_id != t.node_id:
                    Edges.append(PIDConnectivityEdge(
                        source_node_id=s.node_id,
                        target_node_id=t.node_id,
                        edge_type=EdgeRelationshipType.FLOWS_TO,
                        line_ref_id=line.line_id,
                        signal_medium="FLUID"
                    ))

3. Instrument Monitoring & Control Association:
   a. for bubble in [n for n in V_symbols if n.category == INSTRUMENT_BUBBLE]:
        # Check direct leader lines
        leader_line = TraceLeaderLineFromBubble(bubble, Skeleton)
        if leader_line:
            target_target = FindNearestEquipmentOrPipe(leader_line.end_point, V_symbols, L_piping)
            if target_target:
                rel = EdgeRelationshipType.ACTUATES if bubble.variable_code == 'X' or 'V' in bubble.function_code else EdgeRelationshipType.MONITORS
                Edges.append(PIDConnectivityEdge(
                    source_node_id=bubble.node_id,
                    target_node_id=target_target.node_id,
                    edge_type=rel,
                    signal_medium="4-20mA"
                ))
                continue

        # Fallback to bounded radial Euclidean proximity
        nearest_node = FindNearestNodeByEdgeDistance(bubble.bounding_box, V_symbols, max_distance=50)
        if nearest_node:
            rel = EdgeRelationshipType.ACTUATES if 'V' in (bubble.function_code or "") else EdgeRelationshipType.MONITORS
            Edges.append(PIDConnectivityEdge(
                source_node_id=bubble.node_id,
                target_node_id=nearest_node.node_id,
                edge_type=rel
            ))

4. Deduplicate and validate acyclic control paths.
5. Return Edges
```

---

### 7.3 Algorithm 3: Tag & Equipment Normalization Engine with OCR Repair

```
Algorithm 3: NormalizeRefineryEquipmentTag
Input: raw_string, context_unit_hint
Output: NormalizedEquipmentTag

1. Clean String:
   a. s = StripSurroundingWhitespace(raw_string)
   b. s = ReplaceMultipleSpacesWithSingleSpace(s)

2. Syntax Tokenization & OCR Error Repair:
   a. Check if raw matches prefix-digits-suffix pattern:
      Match = Regex(r"^([0-9]{2}-)?([A-Za-z0-9]+)[-_ ]?([A-Za-z0-9]+?)(?:[-_ ]?([A-Za-z]))?$").match(s)
   b. if not Match:
        return FallbackUnknownTag(raw_string)

   c. Extract parts: unit_raw, prefix_raw, num_raw, suffix_raw = Match.groups()
   
   d. Repair Prefix (Alphabetic priority):
      prefix_repaired = ApplyMatrixRepair(prefix_raw, mode="ALPHA") # e.g. "01"->"01" for unit, "P"->"P"
   
   e. Repair Numeric Sequence (Digit priority):
      num_repaired = ApplyMatrixRepair(num_raw, mode="DIGITS") # e.g. "I0I" -> "101", "5O1" -> "501"
   
   f. Repair Suffix (Letter priority):
      suffix_repaired = ApplyMatrixRepair(suffix_raw, mode="ALPHA") if suffix_raw else None

3. Category Resolution:
   a. Category = LookupCategoryMap(prefix_repaired)
   b. if Category is Ambiguous (e.g. 'C'):
        Category = DisambiguateCategory(prefix_repaired, context_unit_hint)

4. Formulate Canonical Representation:
   a. unit_str = f"{unit_raw.strip('-')}-" if unit_raw else ""
   b. suffix_str = suffix_repaired if suffix_repaired else ""
   c. canonical_tag = f"{unit_str}{prefix_repaired}-{num_repaired}{suffix_str}".upper()
   d. standard_name = GenerateStandardName(Category, canonical_tag)

5. Return NormalizedEquipmentTag(
       raw_tag=raw_string,
       canonical_tag=canonical_tag,
       unit_code=unit_raw,
       category=Category,
       prefix=prefix_repaired,
       sequence_number=num_repaired,
       suffix_train=suffix_repaired,
       standard_name=standard_name,
       ocr_repaired=(canonical_tag != raw_string)
   )
```

---

### 7.4 Algorithm 4: Multi-Tier SOP Hierarchy Chunker with Atomic Table & Alert Safeguards

```
Algorithm 4: ChunkHierarchicalSOP
Input: text, doc_id, doc_name, config (SOPChunkingConfig)
Output: List[HierarchicalSOPChunk]

1. Initialize:
   a. Chunks = []
   b. BreadcrumbStack = [doc_name]
   c. DocHash = SHA256(text)
   d. Lines = SplitLines(text)
   e. CurrentTier = 1

2. Section Hierarchy Parsing:
   a. HeadingPattern = Regex(r"^(#{1,4})\s+(.+)$")
   b. ClausePattern = Regex(r"^((?:Section|Clause|Article|Chapter|\d+\.)\s*[\d\.]*\b.*)$", IGNORECASE)
   c. Sections = [] # (tier_level, breadcrumb_path, lines, start_char, end_char)

   for line in Lines:
       h_match = HeadingPattern.match(line.strip())
       c_match = ClausePattern.match(line.strip())
       if h_match or (c_match and len(line) < 90 and not IsTableRow(line)):
           FlushCurrentSection(Sections)
           if h_match:
               tier = len(h_match.group(1)) # 1 to 4
               title = h_match.group(2).strip()
           else:
               tier = ComputeClauseTier(c_match.group(1))
               title = line.strip()
           UpdateBreadcrumbStack(BreadcrumbStack, tier, title)
           StartNewSection(tier, " > ".join(BreadcrumbStack))
       else:
           AppendToCurrentSection(line)
   FlushCurrentSection(Sections)

3. Sub-Section Chunker with Atomic Constraints:
   for sec in Sections:
       Paragraphs = SplitParagraphs(sec.lines)
       CurrentSlice = []
       CurrentTokens = 0

       for p in Paragraphs:
           p_tokens = EstimateTokens(p)
           safety_level = DetectSafetyAlertLevel(p) # DANGER, WARNING, CAUTION, etc.
           norm_refs = ExtractNormativeReferences(p)

           # Handle Large Table Block (> max_chunk_size)
           if IsTableBlock(p) and p_tokens > config.max_chunk_size_tokens:
               FlushSlice(CurrentSlice, Chunks)
               SubTableChunks = SplitTablePreservingHeader(p, config.max_chunk_size_tokens)
               for sub_t in SubTableChunks:
                   Chunks.append(CreateChunk(sub_t, sec, is_table=True, headers=sub_t.headers))
               continue

           # Atomic Safety Alert Rule: Do not split alert away from next/prev step
           if safety_level in [DANGER, WARNING, CAUTION] and config.enforce_atomic_alerts:
               # Ensure current slice has space or flush
               if CurrentTokens + p_tokens > config.max_chunk_size_tokens:
                   FlushSlice(CurrentSlice, Chunks)
               CurrentSlice.append(p)
               CurrentTokens += p_tokens
               continue

           # Standard Token-Bounded Sliding Accumulation
           if CurrentTokens + p_tokens > config.max_chunk_size_tokens and CurrentSlice:
               FlushSlice(CurrentSlice, Chunks)
               CurrentSlice = [p]
               CurrentTokens = p_tokens
           else:
               CurrentSlice.append(p)
               CurrentTokens += p_tokens

       FlushSlice(CurrentSlice, Chunks)

4. Return Chunks
```

---

## 8. Synthetic Golden Test Cases & Evaluation Harness

To verify the Phase 3 implementation in isolation with zero regression on existing suites, three specialized synthetic industrial test sets must be deployed:

1. **High-Noise Scanned NDT Ultrasonic Inspection Report (`SyntheticScanGenerator`)**:
   - Contains corrupted character tokens (`P-I0IA`, `t_nom: I2.Omm`), multi-angle pipe ultrasonic grid tables, conditional verdict triggers, and exact retirement calculation requirements.
2. **Complex Multi-Loop P&ID Drawing Vector/Raster (`SyntheticPIDGenerator`)**:
   - Contains 5 distinct equipment items (`K-101A`, `V-102`, `E-102`, `C-101`, `P-702-HX`), 8 valves (`XV-204`, `FCV-101`, `PSV-405A`, gate/check valves), 6 instrument loops (`FT-101`, `PT-201`, `TT-301`, `LT-401`, `XV-204`), and 4 process lines (`6"-HC-10402-A1A-H`).
3. **Multi-Page OISD-STD-118 / ASME B31.3 Standard Excerpt**:
   - 4-Tier nested hierarchy with 3 `DANGER`/`WARNING` life-safety alert boxes, 2 large separation distance tables spanning 15+ rows, and 12 normative standard cross-citations.

### Target Performance & Acceptance Criteria
- **P&ID Tag Detection & Normalization Precision**: $\ge 98.0\%$ on OCR noise dataset.
- **Bounding Box Spatial Association Accuracy**: $\ge 96.0\%$ link accuracy between bubbles and valves/lines.
- **SOP Chunker Safety Alert Retention**: $100\%$ zero-split retention on `DANGER`/`WARNING` blocks.
- **Table Integrity**: $100\%$ column header presence in all table sub-chunks.
- **Retrieval Precision@3**: $\ge 95.0\%$ top-3 MRR on industrial standard queries.
- **Test Suite Continuity**: 142/142 existing unit and integration tests passing green with 0 regression.
- **Network Sovereignty**: 0 outbound network requests verified by active socket interceptor.

---

## 9. Conclusion & Implementation Handoff
This specification provides an exhaustive, mathematically rigorous, and concrete blueprint for implementing:
1. P&ID Drawing Symbol Extractor and Graph Builder (`sovereign_workbench/rag/pid_extractor.py`).
2. Tag and Equipment Normalization Engine (`sovereign_workbench/rag/tag_normalizer.py`).
3. Hierarchical SOP Chunker with Atomic Safety Safeguards (`sovereign_workbench/rag/hierarchical_sop_chunker.py`).
4. Schema Extensions in `sovereign_workbench/common/schemas.py`.

Proceeding to record handoff report in `handoff.md`.
