# Challenger 2 Adversarial Verification & Integrity Report

**Agent Archetype**: Empirical Challenger / Critic / Specialist  
**Working Directory**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\challenger_2`  
**Workspace Root**: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`  
**Timestamp**: 2026-09-01T05:22:00Z  
**Handoff Type**: Hard  
**Verdict**: ❌ **REQUEST_CHANGES**

---

## 1. Observation

Adversarial stress testing of the LLM Efficiency Core (`ContextPruner`, `SemanticDedup`, and `TaskAwareCompressor` in `sovereign_workbench/efficiency/`) was conducted against real-world industrial engineering specifications (tight unilateral/bilateral tolerances, limits and fits ISO 286, GD&T geometric constraints, complex physical units, international industrial standards, nested conditional clauses, and equipment setpoints).

The automated stress test suite `tests/integration/test_adversarial_factual_retention.py` was constructed and executed locally via `python -m unittest tests.integration.test_adversarial_factual_retention -v`.

### 1.1 Verbatim Failure Evidence

#### A. Comprehensive Commissioning Dossier Test (`test_end_to_end_engineering_dossier_compression_and_retention`)
```
AssertionError: 9 != 0 : FACTUAL RETENTION FAILURE! The following 9 critical invariants were dropped:
['0.20 Ω', 'IEEE 802.3cg', 'ASTM A516', 'ASME Section VIII Div 1', 'DIN EN 10204', '7 ppb', '10 ppm', '35 ppm', '68 dBA']
```
- **File**: `sovereign_workbench/efficiency/compressor.py:23-32`
- **Result**: In an end-to-end industrial turbine commissioning dossier, 9 critical engineering specifications spanning grounding resistance, telemetry standards, metallurgy grades, weld certifications, water purity, and environmental emissions were discarded during compression because their units and standard prefixes were not recognized as factual anchors.

#### B. Complex Units Test (`test_complex_and_diverse_engineering_units`)
```
AssertionError: '185 N·m' not found in 'Lube oil viscosity at 40°C is 46.0 cSt and at 100°C is 6.8 cSt. Pump delivery flow rate is 45.0 L/min at 210.0 bar operating at 3600 RPM.'
```
- **File**: `sovereign_workbench/efficiency/compressor.py:27`
- **Result**: Torque specification `"Flange studs must be tightened to 185 N·m"` was entirely dropped because `N·m` (and `Nm`) is absent from `ANCHOR_PATTERNS`.

#### C. International Standards Test (`test_international_standards_and_codes`)
```
AssertionError: 'ASTM A36' not found in 'Information security is governed by ISO/IEC 27001:2022 and ISO 13485:2016. 2. 3. Pressure vessel hull design must strictly comply with ASME Section VIII Div 1. 4. Functional safety instrumentation is rated SIL-3 under IEC 61508-1 and IEC 61511. 5. Field telemetry uses IEEE 802.3cg 10BASE-T1L and structural welding follows AWS D1.1.'
```
- **File**: `sovereign_workbench/efficiency/compressor.py:160` & `sovereign_workbench/efficiency/compressor.py:25`
- **Result**: Sentence `"2. Structural steel plate must conform to ASTM A36 / A36M with 3.1 inspection certificate per DIN EN 10204."` was split into fragments at `"3."` due to `(?<=[.!?\n])\s+`. The non-anchored fragment containing `"ASTM A36"` was discarded, leaving an orphaned `"2. "` followed by `"3. "`.

#### D. Disclaimer Greedy Regex Catastrophic Over-Matching (`ContextPruner`)
Empirical command:
```python
text = """Disclaimer: All engineers must review the following parameters before startup.

Section 1: Operating pressure is 45.0 MPa.
Section 2: Maximum allowable temperature is 350 deg C.
Section 3: Emergency shutoff valve response time is 120 ms.

Contractual note: No other performance warranties are granted express or implied."""
```
Output of `ContextPruner.prune(text)`:
```
Pruned text: ""  (Empty string - 100% data loss)
```
- **File**: `sovereign_workbench/efficiency/context_pruner.py:15-16`
- **Result**: Regex `r"Disclaimer:[\s\S]*?(?:express or implied|without warranty)\.?"` matches greedily across multiple sections and paragraphs, deleting all valid engineering parameters between `"Disclaimer:"` and `"express or implied"`. Similarly, `r"Confidentiality Notice:[\s\S]*?(?:strictly prohibited|delete this message)\.?"` deletes all content up to any engineering rule containing `"strictly prohibited"`.

#### E. Equipment Setpoint False-Positive Deletion (`SemanticDedup`)
Empirical test:
```python
c1 = "Please ensure that according to standard plant safety protocols and general guidance, the operating speed of Turbine Unit 1 is strictly maintained at 3600 RPM."
c2 = "Please ensure that according to standard plant safety protocols and general guidance, the operating speed of Turbine Unit 2 is strictly maintained at 1800 RPM."
```
Output of `SemanticDedup.deduplicate([c1, c2], threshold=0.82)`:
```
Similarity: 0.8767
Deduplicated Output: ['Please ensure that according to standard plant safety protocols and general guidance, the operating speed of Turbine Unit 1 is strictly maintained at 3600 RPM.']
```
- **File**: `sovereign_workbench/efficiency/semantic_dedup.py:48-60`, `140-161`
- **Result**: `Turbine Unit 2` operating at `1800 RPM` is completely erased. Because `RPM` and `Turbine Unit 2` are not in `_merge_cluster`'s anchor regex (`r"(?:SOP-Clause\s+\d+(?:\.\d+)*|ISO\s+\d+(?:\:\d+)?|\b\d+(?:\.\d+)?\s*(?:MPa|bar|psi|mm|cm|kg|°C|%))"`), the entire secondary equipment unit is eliminated with 0 preserved reference.

---

## 2. Logic Chain

1. **Requirement & Standard of Verification**:
   The sovereign workbench specifies in `PROJECT.md` and `ORIGINAL_REQUEST.md` (Acceptance Criteria R1 & Acceptance Criteria 3) that context optimization must achieve $\ge 40\%$ token reduction **without losing critical factual details**, maintaining 100% factual integrity on engineering specifications.

2. **Inference 1 — Incomplete Domain Anchor Registry**:
   `TaskAwareCompressor.ANCHOR_PATTERNS` (`compressor.py:23-32`) and `SemanticDedup._merge_cluster` (`semantic_dedup.py:150-154`) only whitelist a narrow subset of units (`MPa|kPa|bar|psi|mm|cm|m|kg|g|°C|K|%|V|A|Hz|ms|s`) and only the standard prefix `ISO`.
   In industrial specifications, units such as `N·m`, `cSt`, `µm`, `nm`, `Ω`, `MOhm`, `kVA`, `ppm`, `ppb`, `dBA`, `RPM`, and standards such as `ASTM`, `ASME`, `DIN EN`, `IEC`, `IEEE`, `AWS` are routine. Because they are not recognized as anchors, their host sentences receive low importance scores and are dropped during token-budget enforcement.

3. **Inference 2 — Sentence Boundary Splitting on Decimal Numbers & Abbreviations**:
   `TaskAwareCompressor._split_sentences` (`compressor.py:160`) uses `re.split(r"(?<=[.!?\n])\s+", text)`.
   This splits on decimals in certificates (e.g. `DIN EN 10204 3.1`), abbreviations (`dia.`, `ref.`, `rev.`, `e.g.`, `approx.`), and numbered lists (`1. `, `2. `). The resulting fragmented clauses fail anchor matching and are dropped or re-ordered, corrupting sentence grammar and losing vital qualifiers.

4. **Inference 3 — Catastrophic Multi-Line Greedy Disclaimer Stripping**:
   `ContextPruner.DISCLAIMER_PATTERNS` (`context_pruner.py:15-16`) uses multi-line wildcard patterns `[\s\S]*?` between `"Disclaimer:"` and `"express or implied"` / `"without warranty"`.
   When a document opens with a disclaimer or notice and contains common phrases like `"express or implied"` or `"strictly prohibited"` paragraphs later, the regex deletes all intervening text, resulting in total data loss (0 tokens, empty string).

5. **Inference 4 — High Similarity False Deduplication on Equipment Setpoints**:
   `SemanticDedup` computes hybrid TF-IDF + containment similarity. Distinct equipment units (e.g. `Unit 1` vs `Unit 2`, `Reactor R-101` vs `R-102`) embedded in standard procedural descriptions exceed the `0.82` similarity threshold. When deduplicated, `_merge_cluster` drops the second unit entirely because the anchor extraction regex is hardcoded to only 8 units.

---

## 3. Caveats

- **Existing Passing Tests**: The existing 60 tests in `tests/` pass because they only test the specific unit names (`MPa`, `MOhm`, `mm/s`) and exact `SOP-Clause` patterns that the author wrote into the test fixtures.
- **AST Code Pruning**: Python comment stripping in `ContextPruner` works properly for standard code blocks and docstrings; the defect is in narrative text/disclaimer regexes and text splitting.
- **Arithmetic Engine**: Zero-LLM deterministic math evaluation in `ZeroLLMEngine` is sound and unaffected by these text-processing issues.

---

## 4. Conclusion & Required Remediations

**Verdict**: ❌ **REQUEST_CHANGES**

The LLM efficiency pipeline in its current state **fails the 100% factual integrity retention invariant** on realistic engineering specifications.

### Actionable Required Changes for the Worker Agent:

1. **Fix `ContextPruner.DISCLAIMER_PATTERNS` (`context_pruner.py`)**:
   - Replace unbounded multi-line `[\s\S]*?` matches with bounded single-line / paragraph-scoped patterns (e.g. `r"Disclaimer:\s*[^\n]+(?:\n[^\n]+){0,2}(?:express or implied|without warranty)\.?"`). Never match across multiple paragraphs or blank lines `\n\s*\n`.

2. **Expand `TaskAwareCompressor.ANCHOR_PATTERNS` (`compressor.py`)**:
   - Add comprehensive engineering units: `µm`, `um`, `nm`, `N·m`, `Nm`, `kN`, `MN`, `N`, `cSt`, `cP`, `RPM`, `rpm`, `m/s`, `mm/s`, `L/min`, `m³/h`, `gpm`, `cfm`, `Ω`, `Ohm`, `kOhm`, `MOhm`, `µF`, `uF`, `nF`, `kVA`, `MVA`, `kW`, `MW`, `W`, `ppm`, `ppb`, `dBA`, `dB`, `pH`, `mbar`, `torr`.
   - Add international standards regex: `r"\b(?:ISO(?:\/IEC)?|IEC|ASTM|ASME|DIN(?:\s+EN)?|IEEE|AWS|BS(?:\s+EN)?|EN|API|SAE)\s+[A-Z0-9\.\:\-]+(?:\s+[A-Z0-9\.\:\-]+)*\b"`.
   - Support unilateral/bilateral tolerances with negative bounds: `r"[±\+\-]\s*\d+(?:\.\d+)?(?:\s*\/\s*[\+\-]\s*\d+(?:\.\d+)?)?\s*(?:[a-zA-ZµΩ°/%]+)?"`.
   - Support limits and fits: `r"\b\d+\s+[A-Z][0-9]+(?:\/[a-z][0-9]+)?\b"`.

3. **Fix Sentence Splitting in `TaskAwareCompressor._split_sentences` (`compressor.py`)**:
   - Do not split on periods preceded by abbreviations (`ref.`, `dia.`, `rev.`, `e.g.`, `approx.`, `max.`, `min.`, `No.`, `Drg.`) or single digits in numbered lists / decimal standards (e.g. `3.1`, `1. `).
   - Use negative lookbehind regex: `r"(?<!\b(?:dia|ref|rev|e\.g|approx|max|min|No|Drg|Fig|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec))\s*(?<!\b\d)\.\s+(?=[A-Z0-9])"`.

4. **Synchronize `SemanticDedup._merge_cluster` Anchor Regex (`semantic_dedup.py`)**:
   - Ensure `_merge_cluster` uses the exact same exhaustive anchor regex as `TaskAwareCompressor`, including equipment identifiers (`\b[A-Z]+-[0-9]+[A-Z0-9\-]*\b`), so no distinct equipment setpoint is dropped during cluster consolidation.

---

## 5. Verification Method

To reproduce all findings independently, run the following commands from the workspace root:

```powershell
# 1. Run the adversarial stress test suite (Demonstrates the 3 failed test cases)
python -m unittest tests.integration.test_adversarial_factual_retention -v

# 2. Reproduce the catastrophic disclaimer over-match (100% document deletion)
python -c "from sovereign_workbench.efficiency.context_pruner import ContextPruner; p = ContextPruner(); text = '''Disclaimer: Notice.\n\nSection 1: Operating pressure 45 MPa.\n\nNote: warranties express or implied.'''; print('Result:', repr(p.prune(text).pruned_text))"

# 3. Reproduce false deduplication of distinct equipment units
python -c "from sovereign_workbench.efficiency.semantic_dedup import SemanticDedup; d = SemanticDedup(); c1 = 'Procedure for Turbine Unit 1 at 3600 RPM.'; c2 = 'Procedure for Turbine Unit 2 at 1800 RPM.'; print('Dedup:', d.deduplicate([c1, c2], threshold=0.82))"
```
