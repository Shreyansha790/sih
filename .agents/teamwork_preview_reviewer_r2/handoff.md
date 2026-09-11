# Round 2 Adversarial Review & Quality Assurance Report

**Subsystem:** Multimodal P&ID Vision Analyzer & Schematic Equipment Tag Cross-Referencing Engine  
**Agent:** teamwork_preview_reviewer_r2 (reviewer@swe_light, qa@swe_light)  
**Date:** 2026-09-11  
**Integrity Mode:** 100% Offline Air-Gapped Verification  
**Repository Root:** `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`  

---

> [!WARNING] **Skepticism Disclaimer**
> High confidence in vector SVG parsing, multi-unit piping specs, and 100% air-gapped zero-egress enforcement; moderate caution remains on un-digitized handwritten sketches without OCR binary installations.

---

## 1. What the Prior Attempt Got Wrong

Through deliberate adversarial stress-testing, 10 critical bugs and omissions were identified in the prior attempt:

1. **[FATAL FUNCTIONAL BUG] False Fired Heater Tag Collision on Engineering Standards Notes (`ASME B31.3` -> `B-31`, `ANSI B16.5` -> `B-16`):**
   - **Input:** Any drawing text or annotation referencing design standards, e.g. `<text>Designed per ASME B31.3 Section 304.1.1 and ANSI B16.5 Class 300</text>`.
   - **Expected:** Text recognized as code compliance references; only genuine equipment tags extracted.
   - **Actual:** `RefineryTagNormalizer` extracted `B-31` and `B-16` as FIRED HEATER equipment tags (`category: FIRED_HEATER`), creating phantom equipment, false compliance alerts, and drawing erroneous highlight boxes.
   - **Root Cause:** Prefix `"B"` is mapped to `EquipmentCategory.FIRED_HEATER`. The regex `(?<![a-zA-Z0-9])B[-_ ]*(\d{2,5})(?![a-zA-Z0-9])` treated periods as word boundaries, matching `B31` from `B31.3` and `B16` from `B16.5`. It also failed to look behind for `ASME ` or `ANSI `.

2. **[FATAL FUNCTIONAL BUG] Severe Pipe Dimension Distortion on Metric (DN) Line Specifications:**
   - **Input:** P&ID process piping lines using metric nominal diameter (standard in MRPL/Indian refineries), e.g. `DN100-HC-1001-A1A-CS-N 24.5 bar Sch 80` or `DN50`, `DN25`, `DN150`.
   - **Expected:** `nominal_size_inch` correctly converted from DN to inches (e.g. DN100 -> 4.0", DN50 -> 2.0", DN25 -> 1.0", DN150 -> 6.0").
   - **Actual:** Extracted `nominal_size_inch = 100.0` (an 8.3-foot diameter pipe!) and `50.0`.
   - **Root Cause:** `size_num = float(re.search(r'\d+(\.\d+)?', m_line.group(1)).group(0))` extracted raw digits `100` and assigned them directly to `nominal_size_inch` without DN-to-inch conversion.

3. **[FUNCTIONAL BUG] Fractional Pipe Sizes Truncated and Misidentified (3/4" misidentified as 4" Pipe):**
   - **Input:** Small bore refinery line specs with fractional inches, e.g. `3/4"-STM-2001-A1A-CS-N` or `1 1/2"-HC-1002-A1A/B` or `1/2"-DR-1003`.
   - **Expected:** Line tag recognized with size 0.75" (or 1.5", 0.5").
   - **Actual:** The `3/` was skipped and `4"-STM-2001...` was matched, identifying a 3/4" steam pipe as a 4-inch pipe with `nominal_size_inch = 4.0`.
   - **Root Cause:** `line_regex` used `(\d+(?:\.\d+)?\"?|DN\d+)`, failing on fractions like `3/4"` or `1 1/2"`.

4. **[FUNCTIONAL BUG] Piping Specification Truncation on Slashes (`/`):**
   - **Input:** Line specs with slashes in material/piping codes, e.g. `6"-HC-1001-A1A/CS-N` or `1 1/2"-HC-1002-A1A/B`.
   - **Expected:** Complete spec code `A1A/CS-N` and `A1A/B` captured in `line_tag` and `piping_spec`.
   - **Actual:** Truncated to `6"-HC-1001-A1A`, dropping `/CS-N` and all material metallurgy specification.
   - **Root Cause:** Group 4 regex `([A-Z0-9\-]+)` lacked `/`.

5. **[FUNCTIONAL BUG] Non-bar Pressure Units (`psig`, `psi`, `MPa`, `kPa`, `kg/cm2`) Ignored:**
   - **Input:** Line or safety relief valve specifying non-bar pressure units, e.g. `300 psig`, `350 psi`, `2.5 MPa`, `2200 kPa`, or `18.5 kg/cm2`.
   - **Expected:** Pressure parsed and converted to bar (e.g. 300 psig -> 20.68 bar, 2.5 MPa -> 25.0 bar, 2200 kPa -> 22.0 bar, 350 psig -> 24.13 bar).
   - **Actual:** Completely missed; defaulted to hardcoded 18.5 bar / 22.0 bar.
   - **Root Cause:** Regex strictly required `\s*bar`.

6. **[FUNCTIONAL BUG] Multi-Train Equipment Tags Truncated (`P-101A/B/C`, `E-101A/B/C/D`):**
   - **Input:** 3-train pump tag `P-101A/B/C` (standard crude feed 2-duty, 1-standby arrangement).
   - **Expected:** Extracted individual units `P-101A`, `P-101B`, `P-101C`, and compound tag.
   - **Actual:** Only `P-101A` and `P-101B` extracted; `P-101C` dropped.
   - **Root Cause:** Dual-train regex was hardcoded to exactly two suffixes `([A-Za-z])\s*/\s*([A-Za-z])`.

7. **[FUNCTIONAL BUG] Multi-Line Bubble Pairing Failure on High-Res (4K) Drawings & Hyphenated Prefixes:**
   - **Input 1:** 4000x3000 drawing where `<text>PT</text>` and `<text>302</text>` had `dy = 70px`.
   - **Input 2:** Bubble with hyphenated prefix `<text>ESD-XV</text>` above `<text>204</text>`.
   - **Expected:** Multi-line bubbles correctly paired into `PT-302` and `ESD-XV-204`.
   - **Actual:** Unpaired and ignored; fell back to synthetic demo schematic.
   - **Root Cause:** `dy <= 50.0` was hardcoded in unscaled pixel space. And `prefix_pattern = ^[A-Za-z]{1,4}$` rejected hyphens.

8. **[ROBUSTNESS BUG] Non-Zero ViewBox Origin Coordinate Displacement:**
   - **Input:** SVGs with offset viewBox, e.g. `viewBox="-500 -500 1000 1000"`.
   - **Expected:** Bounding box center correctly normalized to (500, 500).
   - **Actual:** Normalized to (0, 0), displacing bounding boxes.
   - **Root Cause:** `_compute_safe_bounding_box` assumed (0, 0) origin and ignored `min_x` and `min_y`.

9. **[ROBUSTNESS BUG] Duplicate Element IDs in Custom SVG Overlays:**
   - **Input:** Custom SVG with duplicate tag occurrences (e.g. `FV-101` in bubble and on line).
   - **Expected:** Unique DOM element IDs (`tag-FV-101`, `tag-FV-101-2`).
   - **Actual:** Duplicate elements created with identical `id="tag-FV-101"`, violating SVG/HTML DOM uniqueness.
   - **Root Cause:** Deduplication check only inspected `svg_content` before merging `overlay_tags_markup`.

10. **[ROBUSTNESS BUG] Corrupt Non-Image Bytes Wrapped as Broken PNG in SVG Overlay:**
    - **Input:** Non-image binary or corrupted file bytes passed to `analyze_pid`.
    - **Expected:** Graceful fallback to synthetic schematic without rendering broken base64 images.
    - **Actual:** Blindly encoded bytes and generated `<image href="data:image/png;base64,...">` with invalid data.
    - **Root Cause:** `if not raster_b64:` blindly encoded bytes when PIL inspection failed.

---

## 2. What I Changed

1. **`sovereign_workbench/rag/tag_normalizer.py`:**
   - Added ASME/ANSI/API B-series standard code check in `normalize_tag` to prevent standard references (e.g. `ASME B31.3`, `B16.5`, `B16.34`, `B73.1`) from being normalized as FIRED HEATERS.
   - Enhanced `extract_tags` to inspect context boundaries: skips matches where prefix `B` is followed by decimal numbers or preceded by `ASME`, `ANSI`, or `ISO` standard prefixes.

2. **`sovereign_workbench/vision/pid_analyzer.py`:**
   - Added `DN_TO_INCH_TABLE` and `_parse_pipe_nominal_size()` supporting metric DN sizes (`DN15` to `DN1000`), fractional sizes (`3/4"`, `1 1/2"`, `1/2"`), and decimals.
   - Added `_parse_pressure_bar()` supporting `bar`, `barg`, `psi`, `psig`, `MPa`, `kPa`, `kg/cm2`, `kg/cm2g`.
   - Enhanced `_compute_safe_bounding_box()` with `min_x` and `min_y` origin translation.
   - Enhanced `_extract_drawing_entities_from_svg()`:
     - Extracts `svg_min_x` and `svg_min_y` from `viewBox`.
     - Scales multi-line bubble `dx`/`dy` tolerance with SVG canvas resolution (`max_dx = 50.0 * scale_x`, `max_dy = 65.0 * scale_y`).
     - Supports hyphenated and underscore prefixes (`ESD-XV`, `ESD_XV`) in bubble pairing.
     - Supports multi-train equipment tags (`P-101A/B/C`, `E-101A/B/C/D`).
     - Enhanced `line_regex` with fractional, DN, and slash support (`A1A/CS-N`).
   - Fixed raster image fallback to prevent non-image bytes from being wrapped in broken base64 PNG tags.
   - Added `seen_overlay_ids` tracking for guaranteed unique SVG DOM IDs (`tag-{canonical_tag}-{idx}`).
   - Merged `sovereign_store_asset` dictionaries when both asset and pipe inspection records exist.
   - Added ASME B31.3 RAG citation to generic `PUMP` and `COMPRESSOR` branches.

3. **`tests/unit/test_pid_analyzer.py`:**
   - Added 10 new adversarial unit tests (31 tests total) covering metric DN conversions, fractional sizes, pressure units, multi-train tags, standards filtering, offset viewBox, 4K multi-line bubbles, duplicate DOM IDs, corrupt bytes fallback, and active zero-egress socket interceptor enforcement.

4. **`tests/integration/test_pid_vision_integration.py`:**
   - Added 4 new adversarial REST integration tests (25 tests total) verifying metric/fractional line parsing via API, standards text filtering via API, corrupt multipart upload fallback, and zero socket egress during vision REST execution.

---

## 3. Verification Record

- **Deep Verification (ran actual test suites):**
  - `python -m unittest tests/unit/test_pid_analyzer.py`
    - **Result:** 31/31 passed in 0.328s.
  - `python -m unittest tests/integration/test_pid_vision_integration.py`
    - **Result:** 25/25 passed in 0.670s.
  - `python tests/run_all_tests.py`
    - **Result:** 474/474 passed in ~79s (0 failures, 0 errors, 0 skipped).
- **Shallow Verification (manual inspection):**
  - Verified SVG DOM element IDs are unique and click handlers connect to `selectPIDTag`.
  - Verified Agent Studio 1-click dispatch prompt generation formats ASME B31.3 thickness formulas accurately.
- **Unverified aspects:**
  - Live client-side pan-and-zoom rendering under extreme concurrent browser tabs (requires interactive browser automation).
  - Physical camera photographs of crumpled blueprints with low contrast and 45-degree skew (pure raster without embedded text or OCR binary relies on synthetic heuristics in air-gapped demo mode).

---

## 4. Known Issues

- `Minor Robustness Risk`: Pure raster blueprint scans without digital vector text rely on synthetic vision heuristics when external OCR engines (Tesseract / EasyOCR) are not installed in the air-gapped environment.
- `Minor Robustness Risk`: Highly unusual proprietary vendor symbology outside ISA-5.1 standards may require localized dictionary mapping in `RefineryTagNormalizer`.

---

## 5. Remaining Risk & Next Step

The Multimodal P&ID Vision Analyzer & Schematic Cross-Referencing engine is hardened, resilient against complex industrial line specs, standards collisions, and resolution extremes, and enforces 100% air-gapped sovereignty. The subsystem is verified, completely green, and ready for deployment.
