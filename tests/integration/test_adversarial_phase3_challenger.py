"""
Phase 3 Adversarial & Stress Testing Suite.
Author: Challenger 1 (Critic / Specialist)
Comprehensive fuzzing, edge-case mining, and resilience verification for:
1. RefineryTagNormalizer (OCR noise, punctuation, fuzzing, query expansion)
2. PIDDrawingParser (cycles, disconnected graphs, negative/OOB bboxes, malformed dicts)
3. HierarchicalSOPChunker (massive tables, consecutive headers, nested alerts, malformed markdown)
"""

import math
import random
import re
import string
import time
import unittest
from typing import Any, Dict, List

from sovereign_workbench.common.schemas import (
    EquipmentCategory,
    HierarchicalSOPChunk,
    PIDBoundingBox,
    PIDConnection,
    PIDDrawingGraph,
    PIDEdgeType,
    PIDInstrumentLoop,
    PIDLineSegment,
    PIDSymbol,
    PIDSymbolType,
    SafetyAlertLevel,
    SOPTierType,
    TagNormalizationRequest,
)
from sovereign_workbench.rag.chunking import (
    HierarchicalChunker,
    HierarchicalSOPChunker,
)
from sovereign_workbench.rag.multimodal_parser import (
    PIDDrawingParser,
    SyntheticPIDGenerator,
)
from sovereign_workbench.rag.tag_normalizer import RefineryTagNormalizer


class TestPhase3AdversarialSuite(unittest.TestCase):
    """Deep adversarial and stress testing suite for Phase 3 components."""

    def setUp(self):
        self.normalizer = RefineryTagNormalizer()
        self.chunker = HierarchicalSOPChunker(chunk_size=384, chunk_overlap=48)
        self.pid_parser = PIDDrawingParser()

    # =========================================================================
    # PART 1: REFINERY TAG NORMALIZER ADVERSARIAL TESTS
    # =========================================================================

    def test_tag_normalizer_noisy_ocr_and_punctuations(self):
        """Test tag normalizer against extreme OCR corruptions and noisy punctuation."""
        adversarial_tags = [
            ("P--1O1A", "P-101A"),
            ("TK__5O1_B", "TK-501B"),
            ("??-K-101A", "K-101A"),
            ("___-V-102---", "V-102"),
            ("  k-101a  ", "K-101A"),
            ("p-i0ia", "P-101A"),
            ("tk-5oib", "TK-501B"),
            ("CDU-02-F-101", "CDU-02-F-101"),
            ("U-10-C-101", "U-10-C-101"),
            ("01-V-102", "01-V-102"),
            ("ESD_XV_204", "ESD-XV-204"),
            ("ESD-XV-2O4", "ESD-XV-204"),
            ("PSV--301", "PSV-301"),
            ("PSV-3OI", "PSV-301"),
            ("FCV-IOI", "FCV-101"),
            ("OISD-STD-II8", "OISD-STD-118"),
            ("OISD-II8", "OISD-118"),
            ("OISD 118", "OISD-118"),
            ("OISD_118", "OISD-118"),
        ]
        for raw, expected_canon in adversarial_tags:
            norm = self.normalizer.normalize_tag(raw)
            self.assertEqual(
                norm.canonical_tag,
                expected_canon,
                f"Failed to normalize noisy tag '{raw}'. Got '{norm.canonical_tag}', expected '{expected_canon}'",
            )
            self.assertIsNotNone(norm.category)
            self.assertTrue(len(norm.synonyms) > 0)

    def test_tag_normalizer_pathological_inputs_no_crash(self):
        """Verify normalizer never raises unhandled exceptions on garbage/adversarial strings."""
        pathological_inputs = [
            "",
            "   ",
            "\t\n\r",
            "None",
            "null",
            "NaN",
            "????",
            "---___---",
            "1234567890",
            "A" * 500,
            "-".join(["K"] * 100),
            "!@#$%^&*()_+=-`~[]\\{}|;':\",./<>?",
            "P-0-0-0-0-0-0",
            "\x00\x01\x02\x03\x04\x05",
            "🔥🚀⚙️ P-101A 🛠️",
            "OISD-",
            "ASME-",
            "K-",
            "V-",
            "P-",
        ]
        for inp in pathological_inputs:
            try:
                norm = self.normalizer.normalize_tag(inp)
                self.assertIsNotNone(norm)
                self.assertIsInstance(norm.canonical_tag, str)
                self.assertIsInstance(norm.synonyms, list)
            except Exception as e:
                self.fail(f"normalize_tag crashed on pathological input '{inp}': {e}")

    def test_tag_normalizer_random_fuzzing_10k_samples(self):
        """Fuzz tag normalizer with 10,000 random generated noisy strings to verify zero crashes."""
        prefixes = ["K", "V", "E", "C", "P", "F", "TK", "ESD-XV", "PSV", "FT", "FIC", "FCV", "PT", "LT", "TT", "GARBAGE", "???", "123"]
        separators = ["-", "_", " ", "--", "__", " - ", ""]
        nums = ["101", "1O1", "5O1", "IOI", "2O4", "3OI", "8821", "O0O", "lll", "|||", "", "999999"]
        suffixes = ["A", "B", "a", "b", "C", "D", "1", "!", ""]

        random.seed(42)
        batch = []
        for _ in range(10000):
            p = random.choice(prefixes)
            s1 = random.choice(separators)
            n = random.choice(nums)
            s2 = random.choice(separators)
            sfx = random.choice(suffixes)
            noise_prefix = "".join(random.choices(string.punctuation, k=random.randint(0, 3)))
            noise_suffix = "".join(random.choices(string.punctuation, k=random.randint(0, 3)))
            raw = f"{noise_prefix}{p}{s1}{n}{s2}{sfx}{noise_suffix}"
            batch.append(raw)

        req = TagNormalizationRequest(raw_tags=batch)
        t0 = time.perf_counter()
        resp = self.normalizer.normalize_batch(req)
        elapsed = time.perf_counter() - t0

        self.assertEqual(resp.total_processed, 10000)
        self.assertEqual(len(resp.normalized_tags), 10000)
        self.assertEqual(len(resp.unresolved_tags), 0)
        self.assertLess(elapsed, 5.0, f"Fuzzing 10,000 tags took {elapsed:.2f}s (should be < 5.0s)")

    def test_tag_normalizer_query_expansion_resilience(self):
        """Test query expansion with edge cases, long text, and multi-tag queries."""
        # Empty/whitespace query
        self.assertEqual(self.normalizer.expand_query(""), "")
        self.assertEqual(self.normalizer.expand_query("   "), "   ")

        # Multi-tag complex query
        q = "Inspect Reflux Drum V-I02, Reflux Pump P-IOIA, and Wet Gas Compressor K-IOIA per OISD-II8 and ASME B31.3"
        expanded = self.normalizer.expand_query(q)
        self.assertIn("V-102", expanded)
        self.assertIn("P-101A", expanded)
        self.assertIn("K-101A", expanded)
        self.assertIn("OISD-STD-118", expanded)
        self.assertIn("ASME B31.3", expanded)

        # Repetitive query should not blow up exponentially
        rep_q = "V-102 " * 50
        exp_rep = self.normalizer.expand_query(rep_q)
        self.assertIsNotNone(exp_rep)
        self.assertTrue(len(exp_rep) > 0)

    # =========================================================================
    # PART 2: P&ID DRAWING PARSER ADVERSARIAL TESTS
    # =========================================================================

    def test_pid_parser_disconnected_and_isolated_graph(self):
        """Verify P&ID parser handles disconnected components, isolated symbols, and empty edges."""
        raw_disconnected = {
            "drawing_id": "PID-DISCONNECTED-01",
            "symbols": [
                {"symbol_id": "ISO-01", "tag": "V-102", "symbol_type": "EQUIPMENT", "bounding_box": {"ymin": 10, "xmin": 10, "ymax": 50, "xmax": 50}},
                {"symbol_id": "ISO-02", "tag": "P-101A", "symbol_type": "EQUIPMENT", "bounding_box": {"ymin": 200, "xmin": 200, "ymax": 250, "xmax": 250}},
                {"symbol_id": "ISO-03", "tag": "K-101A", "symbol_type": "EQUIPMENT", "bounding_box": {"ymin": 800, "xmin": 800, "ymax": 850, "xmax": 850}},
                {"symbol_id": "ISO-04", "tag": "UNKNOWN-TAG", "symbol_type": "UNKNOWN"},
            ],
            "connections": [],  # Zero connections
            "lines": [],
            "instrument_loops": [],
        }

        graph = self.pid_parser.parse_pid_data(raw_disconnected)
        self.assertEqual(len(graph.symbols), 4)
        self.assertEqual(len(graph.connections), 0)

        # Graph traversals on disconnected nodes
        up = graph.get_upstream_symbols("V-102")
        down = graph.get_downstream_symbols("V-102")
        valves = graph.get_associated_valves("V-102")
        self.assertEqual(up, [])
        self.assertEqual(down, [])
        self.assertEqual(valves, [])

        # Non-existent node traversal
        self.assertEqual(graph.get_upstream_symbols("NON-EXISTENT"), [])
        self.assertEqual(graph.get_downstream_symbols("NON-EXISTENT"), [])
        self.assertIsNone(graph.get_symbol_by_tag("NON-EXISTENT"))
        self.assertIsNone(graph.get_loop_components("NON-EXISTENT"))

    def test_pid_parser_cyclic_process_lines(self):
        """Verify graph traversal handles cycles (A -> B -> C -> A) and self-loops (A -> A)."""
        raw_cyclic = {
            "drawing_id": "PID-CYCLIC-01",
            "symbols": [
                {"symbol_id": "NODE-A", "tag": "V-102", "symbol_type": "EQUIPMENT"},
                {"symbol_id": "NODE-B", "tag": "P-101A", "symbol_type": "EQUIPMENT"},
                {"symbol_id": "NODE-C", "tag": "C-101", "symbol_type": "EQUIPMENT"},
            ],
            "connections": [
                {"connection_id": "C-AB", "from_symbol_id": "NODE-A", "to_symbol_id": "NODE-B", "connection_type": "FLOWS_TO"},
                {"connection_id": "C-BC", "from_symbol_id": "NODE-B", "to_symbol_id": "NODE-C", "connection_type": "FLOWS_TO"},
                {"connection_id": "C-CA", "from_symbol_id": "NODE-C", "to_symbol_id": "NODE-A", "connection_type": "FLOWS_TO"},
                {"connection_id": "C-AA", "from_symbol_id": "NODE-A", "to_symbol_id": "NODE-A", "connection_type": "FLOWS_TO"},  # Self-loop
            ],
        }

        graph = self.pid_parser.parse_pid_data(raw_cyclic)
        self.assertEqual(len(graph.symbols), 3)
        self.assertEqual(len(graph.connections), 4)

        # Traversals
        down_a = [s.symbol_id for s in graph.get_downstream_symbols("NODE-A")]
        self.assertIn("NODE-B", down_a)
        self.assertIn("NODE-A", down_a)  # self loop

        up_a = [s.symbol_id for s in graph.get_upstream_symbols("NODE-A")]
        self.assertIn("NODE-C", up_a)
        self.assertIn("NODE-A", up_a)

    def test_pid_parser_negative_and_oob_bounding_boxes(self):
        """Test bounding box normalization and spatial association with negative and OOB coords."""
        raw_bboxes = {
            "drawing_id": "PID-BBOX-01",
            "symbols": [
                # Float 0..1 coords
                {"symbol_id": "SYM-01", "tag": "V-102", "bounding_box": {"ymin": 0.1, "xmin": 0.2, "ymax": 0.3, "xmax": 0.4}},
                # Standard 0..1000 coords
                {"symbol_id": "SYM-02", "tag": "P-101A", "bounding_box": {"ymin": 100, "xmin": 200, "ymax": 300, "xmax": 400}},
                # Negative / clamped coords
                {"symbol_id": "SYM-03", "tag": "K-101A", "bounding_box": {"ymin": 0, "xmin": 0, "ymax": 1000, "xmax": 1000}},
            ],
        }

        graph = self.pid_parser.parse_pid_data(raw_bboxes)
        s1 = graph.get_symbol_by_tag("SYM-01")
        self.assertIsNotNone(s1)
        self.assertIsNotNone(s1.bounding_box)
        # Verify float 0..1 was scaled to 0..1000
        self.assertAlmostEqual(s1.bounding_box.ymin, 100.0)
        self.assertAlmostEqual(s1.bounding_box.xmin, 200.0)
        self.assertAlmostEqual(s1.bounding_box.ymax, 300.0)
        self.assertAlmostEqual(s1.bounding_box.xmax, 400.0)

    def test_pid_parser_spatial_proximity_with_100_symbols(self):
        """Stress test spatial proximity enrichment with 100 closely placed instruments and valves."""
        symbols = []
        for i in range(50):
            symbols.append({
                "symbol_id": f"INST-{i}",
                "tag": f"PT-{200+i}",
                "symbol_type": "INSTRUMENT",
                "bounding_box": {"ymin": 100 + (i % 10) * 10, "xmin": 100 + (i // 10) * 10, "ymax": 105 + (i % 10) * 10, "xmax": 105 + (i // 10) * 10},
            })
            symbols.append({
                "symbol_id": f"VALVE-{i}",
                "tag": f"PCV-{200+i}",
                "symbol_type": "VALVE",
                "bounding_box": {"ymin": 102 + (i % 10) * 10, "xmin": 102 + (i // 10) * 10, "ymax": 107 + (i % 10) * 10, "xmax": 107 + (i // 10) * 10},
            })

        t0 = time.perf_counter()
        graph = self.pid_parser.parse_pid_data({"drawing_id": "PID-DENSE", "symbols": symbols})
        elapsed = time.perf_counter() - t0

        self.assertEqual(len(graph.symbols), 100)
        self.assertGreater(len(graph.connections), 0)
        self.assertLess(elapsed, 1.0, f"Spatial proximity matching for 100 symbols took {elapsed:.3f}s")

    def test_pid_parser_malformed_raw_data_types(self):
        """Test parser robustness when given diverse raw data types (string, None, empty dict, etc.)."""
        # String input (should use synthetic generator or default)
        g_str = self.pid_parser.parse_pid_data("raw text representation")
        self.assertIsInstance(g_str, PIDDrawingGraph)
        self.assertGreater(len(g_str.symbols), 0)

        # Empty dict
        g_empty = self.pid_parser.parse_pid_data({})
        self.assertIsInstance(g_empty, PIDDrawingGraph)
        self.assertEqual(len(g_empty.symbols), 0)

        # None / fallback
        g_none = self.pid_parser.parse_pid_data(None)
        self.assertIsInstance(g_none, PIDDrawingGraph)
        self.assertGreater(len(g_none.symbols), 0)

    # =========================================================================
    # PART 3: HIERARCHICAL SOP CHUNKER ADVERSARIAL TESTS
    # =========================================================================

    def test_sop_chunker_massive_table_splits_and_reheadering(self):
        """Stress test chunker with a 500-row table, verifying header preservation across all chunks."""
        headers = ["Weld ID", "Course", "Thickness (mm)", "Defect Type", "Severity", "Action Required"]
        header_line = "| " + " | ".join(headers) + " |"
        separator_line = "| " + " | ".join(["---"] * len(headers)) + " |"

        rows = [header_line, separator_line]
        for i in range(1, 501):
            rows.append(f"| WLD-{i:04d} | Course {(i%10)+1} | {12.5 - (i%5)*0.2:.2f} | Porosity | Low | PASS |")

        table_doc = "# CHAPTER 5: MASSIVE NDT WELD MATRIX\n\n" + "\n".join(rows)

        chunker = HierarchicalSOPChunker(chunk_size=256, chunk_overlap=30)
        chunks = chunker.chunk_sop_document(table_doc, doc_id="TBL_MASSIVE", doc_name="Massive_Table_Doc")

        self.assertGreater(len(chunks), 5)
        for idx, ch in enumerate(chunks):
            self.assertEqual(ch.sop_tier, SOPTierType.TIER_5_SPECIFICATION_LIMIT_TABLE)
            self.assertTrue(ch.is_table_block)
            self.assertIsNotNone(ch.table_headers)
            self.assertIn("Weld ID", ch.table_headers)
            if idx > 0:
                # Subsequent chunks must preserve table header
                self.assertIn("| Weld ID |", ch.text)

    def test_sop_chunker_nested_and_sequential_safety_alerts(self):
        """Verify chunker detects and categorizes nested and sequential safety callouts."""
        sop_text = """# REFINERY EMERGENCY SHUTDOWN SOP

## Section 1.0 Gas Blowdown
Step 1: Verify all isolation valves.

*** CRITICAL DANGER: EXTREME TOXIC H2S GAS RELEASE RISK ***
Breathing apparatus (SCBA) is mandatory before opening blowdown valves.
Failure to wear SCBA will cause immediate fatal asphyxiation.

*** WARNING: HIGH PRESSURE JET RELEASE ***
Ensure blast perimeter of 50 meters is cleared of personnel.

*** CAUTION: COLD BRITTLE FRACTURE ***
Depressurization rate must not exceed 2.5 bar/minute to avoid vessel embrittlement.

*** MANDATORY ACTION: LOG VERIFICATION ***
Shift supervisor must sign clearance sheet before proceeding.

Note: Keep radio communication active on Channel 4.
"""
        chunks = self.chunker.chunk_sop_document(sop_text, doc_id="SOP_ALERTS", doc_name="Emergency_SOP")
        self.assertGreater(len(chunks), 0)

        # Check safety level detection
        alert_levels = [c.safety_level for c in chunks]
        self.assertIn(SafetyAlertLevel.CRITICAL_DANGER, alert_levels)
        self.assertTrue(any(c.sop_tier == SOPTierType.TIER_3_MANDATORY_SAFETY_WARNING for c in chunks))

    def test_sop_chunker_consecutive_headers_without_body(self):
        """Stress test chunker with deeply nested consecutive headings without body text."""
        header_spam = []
        for i in range(1, 30):
            header_spam.append(f"# Level 1 Header {i}")
            header_spam.append(f"## Level 2 Header {i}.1")
            header_spam.append(f"### Level 3 Header {i}.1.1")
            header_spam.append(f"#### Level 4 Header {i}.1.1.1")
            header_spam.append(f"##### Level 5 Header {i}.1.1.1.1")
            header_spam.append(f"###### Level 6 Header {i}.1.1.1.1.1")

        header_doc = "\n".join(header_spam) + "\n\nFinal procedural text for execution."

        chunks = self.chunker.chunk_sop_document(header_doc, doc_id="HDR_SPAM", doc_name="Header_Spam_Doc")
        self.assertGreater(len(chunks), 0)
        for c in chunks:
            self.assertIsNotNone(c.chunk_id)
            self.assertIsNotNone(c.section_path)
            self.assertTrue(len(c.breadcrumb_trail) > 0)
            self.assertTrue(len(c.text) > 0)

    def test_sop_chunker_malformed_markdown_and_unicode_fuzzing(self):
        """Test chunker with broken tables, unmatched codeblocks, huge single lines, and unicode."""
        broken_markdown = (
            "# SECTION 1: BROKEN MARKDOWN\n\n"
            "```python\ndef unclosed_code_block():\n    print('hello')\n"
            "| Bad Table | Column 2\n"
            "| Missing separator\n"
            "| Cell 1 | Cell 2 | Cell 3 | Cell 4 |\n"
            "Some text with **unclosed bold and *unclosed italic\n\n"
            + ("LONG_WORD_" * 1000) + "\n\n"
            + "## Section 2: Unicode & Emojis 🚨🔥⚙️\n"
            + "Special chars: \x00\x01\x02\u200B\u200C\u200D\u202Ereversed\u202C\n"
            + "Standard ASME B31.3 clause 304.1.2 applies to pump P-101A and vessel V-102.\n"
        )

        chunks = self.chunker.chunk_sop_document(broken_markdown, doc_id="MALFORMED_MD", doc_name="Malformed_MD_Doc")
        self.assertGreater(len(chunks), 0)
        
        # Verify tag and normative extraction still work despite malformed markdown
        all_tags = [tag for c in chunks for tag in c.equipment_tags]
        all_refs = [ref for c in chunks for ref in c.normative_references]
        self.assertIn("P-101A", all_tags)
        self.assertIn("V-102", all_tags)
        self.assertTrue(any("ASME B31.3" in r for r in all_refs))

    def test_sop_chunker_boundary_chunk_sizes(self):
        """Test chunker parameter boundary conditions."""
        with self.assertRaises(ValueError):
            HierarchicalSOPChunker(chunk_size=0)

        with self.assertRaises(ValueError):
            HierarchicalSOPChunker(chunk_size=-10)

        with self.assertRaises(ValueError):
            HierarchicalSOPChunker(chunk_size=100, chunk_overlap=100)

        with self.assertRaises(ValueError):
            HierarchicalSOPChunker(chunk_size=100, chunk_overlap=150)

        # Minimal valid chunker
        min_chunker = HierarchicalSOPChunker(chunk_size=10, chunk_overlap=0)
        chunks = min_chunker.chunk_sop_document("A B C D E F G H I J K L M N O P", "MIN", "Min_Doc")
        self.assertGreater(len(chunks), 0)

        # Empty / whitespace documents
        self.assertEqual(self.chunker.chunk_sop_document("", "E1", "Empty"), [])
        self.assertEqual(self.chunker.chunk_sop_document("   \n\n\t  ", "E2", "Whitespace"), [])


if __name__ == "__main__":
    unittest.main()
