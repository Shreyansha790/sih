# Dispatch: Phase 1 Remediation Worker (Iteration 2)

## Objective
Apply the 5 precision fixes identified during adversarial challenge review by Challenger 1 and Challenger 2 to harden `sovereign_workbench/efficiency/` against data loss, ensure 100% factual anchor retention on engineering specifications, fix multi-line regex handling, fix sentence splitting, and handle whitespace-only token counts.

## Working Directory
`C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\worker_phase1_2`

## Workspace Root
`C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih`

## References
- Challenger 1 Handoff: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\challenger_1\handoff.md`
- Challenger 2 Handoff: `C:\Users\Shreyansh Agrawal\.gemini\antigravity\scratch\sih\.agents\challenger_2\handoff.md`
- Adversarial Test Suite 1: `tests/integration/test_adversarial_challenger_1.py`
- Adversarial Test Suite 2: `tests/integration/test_adversarial_factual_retention.py`

## Mandatory Fixes
1. **`sovereign_workbench/efficiency/context_pruner.py`**:
   - In `DISCLAIMER_PATTERNS`, fix the disclaimer and confidentiality notice regex patterns so they NEVER match across multiple paragraphs or blank lines `\n\s*\n`. Replace unbounded `[\s\S]*?` with bounded single/double line or paragraph-scoped matching (e.g. `r"Disclaimer:\s*[^\n]+(?:\n[^\n]+){0,2}?(?:express or implied|without warranty)\.?"`). Ensure text after disclaimer headers is never deleted.
2. **`sovereign_workbench/efficiency/compressor.py`**:
   - Expand `ANCHOR_PATTERNS` to include all engineering units: `µm`, `um`, `nm`, `N·m`, `Nm`, `kN`, `MN`, `N`, `cSt`, `cP`, `RPM`, `rpm`, `m/s`, `mm/s`, `L/min`, `m³/h`, `gpm`, `cfm`, `Ω`, `Ohm`, `kOhm`, `MOhm`, `µF`, `uF`, `nF`, `kVA`, `MVA`, `kW`, `MW`, `W`, `ppm`, `ppb`, `dBA`, `dB`, `pH`, `mbar`, `torr`, `deg C`, `°F`, `deg F`.
   - Add international standards regex to `ANCHOR_PATTERNS`: `r"\b(?:ISO(?:\/IEC)?|IEC|ASTM|ASME(?:\s+Section)?|DIN(?:\s+EN)?|IEEE|AWS|BS(?:\s+EN)?|EN|API|SAE)\s+[A-Z0-9\.\:\-]+(?:\s+[A-Z0-9\.\:\-]+)*\b"`.
   - Add unilateral/bilateral tolerances and ISO limits & fits to `ANCHOR_PATTERNS`.
   - Fix `_split_sentences`: Use robust splitting that does not split on periods preceded by abbreviations (`dia.`, `ref.`, `rev.`, `e.g.`, `approx.`, `max.`, `min.`, `No.`, `Drg.`, `Fig.`, `Sec.`) or decimal standards/numbers (`3.1`, `1. `).
3. **`sovereign_workbench/efficiency/semantic_dedup.py`**:
   - Update anchor extraction in `_merge_cluster` and deduplication logic with the comprehensive unit, standard, and equipment regexes (e.g. `\b(?:Unit|Turbine|Reactor|Pump|Motor|Compressor|Boiler)\s+\d+[A-Z0-9\-]*\b` and `\b[A-Z]+-[0-9]+[A-Z0-9\-]*\b`) so distinct equipment setpoints are never dropped.
4. **`sovereign_workbench/efficiency/zero_llm_engine.py`**:
   - Enable `re.DOTALL` flags where needed so multi-line text queries (e.g. `sort lines:\n...`) match and process properly.
5. **`sovereign_workbench/efficiency/accounting.py`**:
   - In `count_tokens(text)`, ensure that if `not text or not text.strip(): return 0`.

## Verification Instructions
1. Run `python -m unittest tests.integration.test_adversarial_factual_retention -v` -> MUST PASS 100%.
2. Run `python -m unittest tests.integration.test_adversarial_challenger_1 -v` -> MUST PASS 100%.
3. Run `python tests/run_all_tests.py` -> All discovered tests MUST PASS 100%.
4. Update `handoff.md` with test output evidence and report completion.

## Mandatory Integrity Warning
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A teamwork_preview_auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.
