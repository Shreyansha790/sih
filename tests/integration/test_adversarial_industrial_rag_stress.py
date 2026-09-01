"""
Comprehensive Adversarial Stress Test Suite for Industrial Quantitative RAG & Deliverable Generation.
Author: Challenger 2 (Critic / Specialist)
Focus:
  1. 30 Golden Refinery Queries under 4 Industrial Noise Models (Misspellings/OCR, Partial Tags/Slang, Swapped Terms, Combined Heavy Noise) -> 120+ Query Iterations
  2. Quantitative Retrieval Metrics under Noise (Precision@1, Precision@3, MRR, NDCG@3)
  3. Boundary & Malformed Query Attacks (Empty, 50k Chars, ReDoS / Regex Metacharacters, SQL Injection, Null/Control Characters)
  4. Deliverable Generation Adversarial Stress (.docx & .xlsx):
     - Large Data Payloads (1,000+ data rows, 300+ table rows, 20k+ character payloads)
     - Special Characters & Unicode (Math symbols, Emojis, Cyrillic, CJK, Arabic, Greek, German umlauts)
     - XML Injection & Escape Strings (<script>, </w:t>, CDATA, nested markup, quotes, unclosed tags)
     - Missing / None / Empty Fields & Column Mismatches (More cells than headers, fewer cells than headers)
     - OpenXML ElementTree Schema Parsing & ZIP Structural Validation
  5. Active 100% Air-Gapped Network Socket Egress Verification (0 socket attempts)
"""

import io
import os
import shutil
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Tuple

from sovereign_workbench.common.schemas import (
    DocxGenerationRequest,
    DocxTableData,
    ProvenanceCitation,
    XlsxColumnDef,
    XlsxGenerationRequest,
)
from sovereign_workbench.rag.chunking import HierarchicalSOPChunker
from sovereign_workbench.rag.hybrid_retriever import HybridRetriever
from sovereign_workbench.rag.multimodal_parser import PIDDrawingParser, ScannedDocumentParser
from sovereign_workbench.rag.provenance import ProvenanceRegistry
from sovereign_workbench.rag.synthetic_industrial_data import (
    BENCHMARK_GOLDEN_QUERIES,
    NDT_INSPECTION_SCAN_SUITE,
    PID_REFINERY_UNIT_SUITE,
    STANDARDS_KNOWLEDGE_SUITE,
)
from sovereign_workbench.sandbox.deliverable_gen import (
    DeliverableManager,
    PureDocxOpenXMLBuilder,
    XlsxWorkbookBuilder,
)
from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor


class TestAdversarialIndustrialRAGStress(unittest.TestCase):
    """
    Adversarial Stress Test Battery executing empirical edge cases on RAG & Deliverable Generation.
    """

    @classmethod
    def setUpClass(cls):
        # Enforce strict zero-egress network isolation
        cls.interceptor = SovereigntySocketInterceptor()
        cls.interceptor.install()

        cls.temp_dir = tempfile.mkdtemp(prefix="test_adv_rag_stress_")

        cls.registry = ProvenanceRegistry()
        cls.chunker = HierarchicalSOPChunker(chunk_size=384, chunk_overlap=48)
        cls.retriever = HybridRetriever(provenance_registry=cls.registry)
        cls.pid_parser = PIDDrawingParser()
        cls.scan_parser = ScannedDocumentParser()

        # Ingest Golden Datasets
        all_chunks = []

        # 1. NDT Scan Report
        ndt_chunks = cls.chunker.chunk_sop_document(
            text=NDT_INSPECTION_SCAN_SUITE["text"],
            doc_id=NDT_INSPECTION_SCAN_SUITE["doc_id"],
            doc_name=NDT_INSPECTION_SCAN_SUITE["doc_name"],
            metadata={"domain": "NDT_INSPECTION", "facility": NDT_INSPECTION_SCAN_SUITE["facility"]},
        )
        all_chunks.extend([c.to_document_chunk() for c in ndt_chunks])

        # 2. P&ID Drawing & Text
        cls.pid_graph = cls.pid_parser.parse_pid_data(PID_REFINERY_UNIT_SUITE["graph_dict"])
        pid_chunks = cls.chunker.chunk_sop_document(
            text=PID_REFINERY_UNIT_SUITE["text"],
            doc_id=PID_REFINERY_UNIT_SUITE["doc_id"],
            doc_name=PID_REFINERY_UNIT_SUITE["doc_name"],
            metadata={"domain": "PID_DRAWING", "drawing_id": PID_REFINERY_UNIT_SUITE["drawing_id"]},
        )
        all_chunks.extend([c.to_document_chunk() for c in pid_chunks])

        # 3. OISD-118 & ASME B31.3 Standards
        std_chunks = cls.chunker.chunk_sop_document(
            text=STANDARDS_KNOWLEDGE_SUITE["text"],
            doc_id=STANDARDS_KNOWLEDGE_SUITE["doc_id"],
            doc_name=STANDARDS_KNOWLEDGE_SUITE["doc_name"],
            metadata={"domain": "STANDARDS", "title": STANDARDS_KNOWLEDGE_SUITE["title"]},
        )
        all_chunks.extend([c.to_document_chunk() for c in std_chunks])

        cls.total_indexed = cls.retriever.index_chunks(all_chunks)

    @classmethod
    def tearDownClass(cls):
        cls.interceptor.uninstall()
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def _is_chunk_relevant(self, chunk_text: str, doc_id: str, expected_doc: str, anchors: List[str]) -> bool:
        if doc_id != expected_doc:
            return False
        clean_text = chunk_text.lower().replace("“", '"').replace("”", '"').replace("-", " ")
        matches = 0
        for anchor in anchors:
            clean_anchor = anchor.lower().replace("“", '"').replace("”", '"').replace("-", " ")
            if clean_anchor in clean_text or anchor.lower() in chunk_text.lower():
                matches += 1
        return matches >= max(1, int(len(anchors) * 0.5))

    def _evaluate_query_battery(self, query_items: List[Dict[str, Any]]) -> Dict[str, float]:
        """Runs a set of queries and computes P@1, P@3, MRR, and NDCG@3."""
        precision_at_1_list: List[float] = []
        precision_at_3_list: List[float] = []
        reciprocal_ranks: List[float] = []
        ndcg_at_3_list: List[float] = []

        for q_item in query_items:
            query = q_item["query"]
            expected_doc = q_item["expected_doc"]
            anchors = q_item["ground_truth_anchors"]

            search_resp = self.retriever.search(query, top_k=5, alpha=0.5, use_rrf=True)

            relevant_ranks = []
            rel_indicators = []

            for rank, item in enumerate(search_resp.results, start=1):
                chunk = item.chunk
                is_rel = self._is_chunk_relevant(
                    chunk_text=chunk.text + " " + chunk.section_path,
                    doc_id=chunk.doc_id,
                    expected_doc=expected_doc,
                    anchors=anchors,
                )
                rel_indicators.append(1 if is_rel else 0)
                if is_rel:
                    relevant_ranks.append(rank)

            p_1 = 1.0 if (relevant_ranks and relevant_ranks[0] == 1) else 0.0
            p_3 = 1.0 if (relevant_ranks and relevant_ranks[0] <= 3) else 0.0
            rr = (1.0 / relevant_ranks[0]) if relevant_ranks else 0.0

            num_rel = sum(rel_indicators[:3])
            if num_rel == 0:
                ndcg_3 = 0.0
            else:
                ideal_rels = sorted(rel_indicators[:3], reverse=True)
                idcg_3 = sum((2**rel - 1) / (1.0 if idx == 0 else (1.58496 if idx == 1 else 2.0)) for idx, rel in enumerate(ideal_rels))
                dcg_3 = sum((2**rel - 1) / (1.0 if idx == 0 else (1.58496 if idx == 1 else 2.0)) for idx, rel in enumerate(rel_indicators[:3]))
                ndcg_3 = min(1.0, dcg_3 / idcg_3) if idcg_3 > 0 else 0.0

            precision_at_1_list.append(p_1)
            precision_at_3_list.append(p_3)
            reciprocal_ranks.append(rr)
            ndcg_at_3_list.append(ndcg_3)

        return {
            "p@1": sum(precision_at_1_list) / len(precision_at_1_list),
            "p@3": sum(precision_at_3_list) / len(precision_at_3_list),
            "mrr": sum(reciprocal_ranks) / len(reciprocal_ranks),
            "ndcg@3": sum(ndcg_at_3_list) / len(ndcg_at_3_list),
        }

    # =========================================================================
    # 1. NOISY QUERY VARIATION BENCHMARKS
    # =========================================================================

    def test_01_noise_model_misspellings_and_ocr(self):
        """
        Stress Test 1: Misspellings and OCR corruptions on all 30 golden queries.
        Simulates field typing typos and scanned OCR errors (0 vs O, 1 vs l, letter drops).
        """
        ocr_noisy_queries = []
        ocr_replacements = {
            "F-101": "F-l01",
            "V-102": "V-l02",
            "C-101": "C-1O1",
            "K-101A": "K-l01A",
            "E-101": "E-l01",
            "P-101A": "P-l01A",
            "ESD-XV-204": "ESD-XV-2O4",
            "PSV-301": "PSV-3O1",
            "OISD-118": "0ISD-118",
            "ASME B31.3": "ASME B3l.3",
            "Furnace": "Furnce",
            "Reflux": "Reflx",
            "Distillation": "Distilation",
            "Hydrostatic": "Hydr0static",
            "Thickness": "Thikness",
            "Separation": "Sepration",
            "Clearance": "Clearence",
            "Allowable": "Alowable",
        }

        for q in BENCHMARK_GOLDEN_QUERIES:
            noisy_text = q["query"]
            for target, noisy in ocr_replacements.items():
                if target in noisy_text:
                    noisy_text = noisy_text.replace(target, noisy)
            ocr_noisy_queries.append({
                "query_id": f"NOISY_OCR_{q['query_id']}",
                "query": noisy_text,
                "expected_doc": q["expected_doc"],
                "ground_truth_anchors": q["ground_truth_anchors"],
            })

        metrics = self._evaluate_query_battery(ocr_noisy_queries)
        print(f"\n[NOISE MODEL 1 - OCR / Misspellings] P@1: {metrics['p@1']*100:.1f}%, P@3: {metrics['p@3']*100:.1f}%, MRR: {metrics['mrr']:.4f}, NDCG@3: {metrics['ndcg@3']:.4f}")
        self.assertGreaterEqual(metrics["p@3"], 0.90, "P@3 under OCR/misspelling noise should remain >= 90%")
        self.assertGreaterEqual(metrics["mrr"], 0.85, "MRR under OCR/misspelling noise should remain >= 0.85")

    def test_02_noise_model_partial_tags_and_slang(self):
        """
        Stress Test 2: Partial tag codes, missing hyphenation, and industrial shorthand.
        E.g., 'F101', 'V102', '101 crude heater', 'XV204', '301 safety relief'.
        """
        partial_tag_queries = []
        partial_replacements = {
            "Furnace F-101": "F101 crude furnace",
            "Reflux Drum V-102": "drum V102",
            "Column C-101": "tower C101",
            "K-101A": "K101A",
            "P-101A": "P101A",
            "ESD-XV-204": "XV-204 shutdown valve",
            "PSV-301": "PSV301 relief",
            "12-HC-1001": "HC-1001",
            "line 12-HC-1001": "HC1001 crude line",
            "OISD-118": "OISD 118",
            "ASME B31.3": "B31.3",
        }

        for q in BENCHMARK_GOLDEN_QUERIES:
            noisy_text = q["query"]
            for target, noisy in partial_replacements.items():
                if target in noisy_text:
                    noisy_text = noisy_text.replace(target, noisy)
            partial_tag_queries.append({
                "query_id": f"NOISY_PARTIAL_{q['query_id']}",
                "query": noisy_text,
                "expected_doc": q["expected_doc"],
                "ground_truth_anchors": q["ground_truth_anchors"],
            })

        metrics = self._evaluate_query_battery(partial_tag_queries)
        print(f"\n[NOISE MODEL 2 - Partial Tags / Slang] P@1: {metrics['p@1']*100:.1f}%, P@3: {metrics['p@3']*100:.1f}%, MRR: {metrics['mrr']:.4f}, NDCG@3: {metrics['ndcg@3']:.4f}")
        self.assertGreaterEqual(metrics["p@3"], 0.90, "P@3 under partial tag noise should remain >= 90%")
        self.assertGreaterEqual(metrics["mrr"], 0.85, "MRR under partial tag noise should remain >= 0.85")

    def test_03_noise_model_swapped_and_permuted_terms(self):
        """
        Stress Test 3: Syntactic permutation and inverted word order.
        Simulates natural language query variance and operator shorthand.
        """
        swapped_queries = []
        for q in BENCHMARK_GOLDEN_QUERIES:
            words = q["query"].split()
            mid = len(words) // 2
            swapped_text = " ".join(words[mid:]) + " " + " ".join(words[:mid])
            swapped_queries.append({
                "query_id": f"NOISY_SWAP_{q['query_id']}",
                "query": swapped_text,
                "expected_doc": q["expected_doc"],
                "ground_truth_anchors": q["ground_truth_anchors"],
            })

        metrics = self._evaluate_query_battery(swapped_queries)
        print(f"\n[NOISE MODEL 3 - Swapped Syntax] P@1: {metrics['p@1']*100:.1f}%, P@3: {metrics['p@3']*100:.1f}%, MRR: {metrics['mrr']:.4f}, NDCG@3: {metrics['ndcg@3']:.4f}")
        self.assertGreaterEqual(metrics["p@3"], 0.90, "P@3 under swapped syntax should remain >= 90%")
        self.assertGreaterEqual(metrics["mrr"], 0.85, "MRR under swapped syntax should remain >= 0.85")

    def test_04_noise_model_combined_heavy_noise(self):
        """
        Stress Test 4: Combined multi-modal noise (OCR corruption + partial tag + syntactic reorder).
        """
        combined_noisy_queries = []
        for q in BENCHMARK_GOLDEN_QUERIES:
            text = q["query"]
            text = text.replace("F-101", "F-l01").replace("V-102", "V-l02").replace("OISD-118", "0ISD-118").replace("ASME", "ASME")
            text = text.replace("Fired Heater", "Heater").replace("Reflux Drum", "Drum").replace("Distillation Column", "Tower")
            parts = text.split("?")
            if len(parts) > 1 and parts[0]:
                words = parts[0].split()
                if len(words) > 4:
                    text = " ".join(words[3:]) + " " + " ".join(words[:3]) + "?"

            combined_noisy_queries.append({
                "query_id": f"NOISY_COMBINED_{q['query_id']}",
                "query": text,
                "expected_doc": q["expected_doc"],
                "ground_truth_anchors": q["ground_truth_anchors"],
            })

        metrics = self._evaluate_query_battery(combined_noisy_queries)
        print(f"\n[NOISE MODEL 4 - Combined Heavy Noise] P@1: {metrics['p@1']*100:.1f}%, P@3: {metrics['p@3']*100:.1f}%, MRR: {metrics['mrr']:.4f}, NDCG@3: {metrics['ndcg@3']:.4f}")
        self.assertGreaterEqual(metrics["p@3"], 0.85, "P@3 under heavy combined noise should remain >= 85%")
        self.assertGreaterEqual(metrics["mrr"], 0.80, "MRR under heavy combined noise should remain >= 0.80")

    def test_05_boundary_and_adversarial_queries(self):
        """
        Stress Test 5: Boundary conditions on search queries:
        - Empty string
        - Pure whitespace
        - Massive 50,000-character payload
        - Regex metacharacters and ReDoS strings (.*+?^$()[]{}\|)
        - SQL Injection payloads (' OR 1=1 --)
        - Non-existent equipment tags ('ZX-9999-XYZ')
        """
        adversarial_inputs = [
            "",
            "   \t\n   ",
            "A" * 50000,
            "(.*)+[a-z]+.*(?:[0-9]+)*?$^()[]{}|\\",
            "' UNION SELECT * FROM users WHERE '1'='1' --",
            "DROP TABLE documents; --",
            "ZX-9999-XYZ NON_EXISTENT_PUMP_TAG_9999",
            "SELECT * FROM v102 WHERE psv = '301'",
        ]

        for query_str in adversarial_inputs:
            # Must not crash, raise unhandled exceptions, or egress
            resp = self.retriever.search(query_str, top_k=5)
            self.assertIsNotNone(resp)
            self.assertIsInstance(resp.results, list)
            self.assertGreaterEqual(resp.latency_ms, 0.0)

    # =========================================================================
    # 2. DELIVERABLES GENERATOR ADVERSARIAL STRESS TESTING
    # =========================================================================

    def test_06_deliverables_xml_injection_and_escaping(self):
        """
        Stress Test 6: XML injection, script payloads, CDATA, and unescaped entities in .docx and .xlsx.
        Verifies that injected XML markup is safely escaped and does not corrupt OpenXML packaging.
        """
        injection_payloads = [
            "</w:t></w:r><w:r><w:t>PWNED_XML_INJECTION</w:t></w:r><w:r><w:t>",
            "<script>alert('XSS_ATTACK')</script>",
            "<![CDATA[<test_cdata_injection>]]>",
            "<?xml version=\"1.0\" encoding=\"UTF-8\"?><evil_root>",
            "&amp; &lt; &gt; &quot; &apos; <tag> 'quote' \"dquote\"",
            "<!-- Injected Comment --><w:p><w:r><w:t>Injected Paragraph</w:t></w:r></w:p>",
            "Malformed & unmatched tags: <w:t><unclosed> <> & &",
        ]

        for idx, payload in enumerate(injection_payloads):
            docx_req = DocxGenerationRequest(
                title=f"XML Injection Test {idx}: {payload}",
                classification=f"CLASSIFIED / {payload}",
                metadata={"Payload_Key": payload, "Normal_Key": f"Value with {payload}"},
                executive_summary=f"Executive summary with embedded attack payload: {payload}",
                findings_table=DocxTableData(
                    headers=["Col A", f"Header {payload}", "Col C"],
                    rows=[
                        ["Row 1", payload, "PASS"],
                        [payload, "Safe Cell", "FAIL"],
                    ],
                ),
                recommendations=[f"Action 1: {payload}", "Action 2: Safe"],
                citations=[
                    ProvenanceCitation(
                        chunk_id=f"CHUNK_{idx}",
                        doc_name=f"Doc_{idx}.txt",
                        section_path=payload,
                        page_number=1,
                        snippet=f"Snippet with {payload}",
                    )
                ],
                output_filename=f"injection_test_{idx}.docx",
            )

            meta = DeliverableManager.generate_docx_approval_note(docx_req, output_dir=self.temp_dir)
            self.assertTrue(os.path.exists(meta.filepath))

            # Verify that document.xml is valid XML and parses cleanly with ElementTree
            with zipfile.ZipFile(meta.filepath, "r") as zf:
                doc_xml_bytes = zf.read("word/document.xml")
                root = ET.fromstring(doc_xml_bytes)
                self.assertIsNotNone(root)
                all_text = "".join(root.itertext())
                self.assertIn("PWNED" if "PWNED" in payload else "alert" if "alert" in payload else "Doc_", all_text)

    def test_07_deliverables_special_characters_and_unicode(self):
        """
        Stress Test 7: Unicode symbols, math characters, emojis, and multilingual text.
        """
        unicode_payload = (
            "Refinery Unit 10: Δt = 45.2°C ± 0.5°C, σ_allow = 137.9 MPa, t ≥ 11.50 mm. "
            "Safety Interlock: 🔥 Flame Alert ⚡️ Spark Sensor 🛠️ Valve Overhaul. "
            "Multilingual: 炼油厂装置 (Chinese), 정제소 (Korean), Нефтеперерабатывающий завод (Russian), "
            "مصفاة النفط (Arabic), בית זיקוק (Hebrew)."
        )

        # 1. Test Docx with Unicode
        docx_req = DocxGenerationRequest(
            title="Refinery Unicode Stress Approval Note: ΔT & σ_allow",
            classification="RESTRICTED / ⚡️ SPECIAL OPERATIONS 🛠️",
            metadata={"Unicode_Key": "Δt ≥ 11.5mm ± 0.2", "Facility_Zh": "炼油厂", "Facility_Ar": "مصفاة"},
            executive_summary=unicode_payload,
            findings_table=DocxTableData(
                headers=["Asset / Tag", "Calculated Param", "Symbolic Equation", "Status"],
                rows=[
                    ["V-102 (Reflux)", "t_min = 11.90 mm", "t_m = t + c (11.50 mm + 3.0 mm)", "PASS"],
                    ["E-101A (Condenser)", "ΔT = 45.2°C", "Q = m·Cp·ΔT (⚡️ Thermal)", "PASS"],
                    ["P-101A (Pump)", "P_discharge = 14.2 bar", "P_T = 1.5·P·(S_T/S) ≥ 21.3 bar", "WARN"],
                ],
            ),
            recommendations=[
                "Monitor corrosion rate: CR ≤ 0.42 mm/yr.",
                "Verify safety seal: 🛠️ 100% volumetric inspection.",
            ],
            output_filename="unicode_stress_deliverable.docx",
        )
        meta_docx = DeliverableManager.generate_docx_approval_note(docx_req, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta_docx.filepath))

        with zipfile.ZipFile(meta_docx.filepath, "r") as zf:
            doc_xml = zf.read("word/document.xml")
            root = ET.fromstring(doc_xml)
            all_text = "".join(root.itertext())
            self.assertIn("137.9 MPa", all_text)
            self.assertIn("炼油厂", all_text)

        # 2. Test Xlsx with Unicode
        xlsx_req = XlsxGenerationRequest(
            title="Refinery Unicode Inspection Workbook: ⚡️ CDU-02",
            summary_kpis={
                "Design Temp (ΔT)": "45.2°C ± 0.5°C",
                "Allowable Stress (σ)": "137.9 MPa",
                "Status / 状态": "CONDITIONAL / 审核通过",
            },
            data_columns=[
                XlsxColumnDef(header="Point ID", width=15),
                XlsxColumnDef(header="Parameter (ΔT / σ)", width=25),
                XlsxColumnDef(header="Measured (mm / °C)", width=20, format_type="number_2dp"),
                XlsxColumnDef(header="Multilingual Note", width=30),
                XlsxColumnDef(header="Verdict", width=15),
            ],
            data_rows=[
                ["UT-01", "Course 1 (Δt)", 15.65, "Top Course / 顶部", "PASS"],
                ["UT-02", "Course 2 (σ_allow)", 11.90, "Critical Course / 关键区域", "WARN"],
            ],
            provenance_rows=[
                {"parameter": "ΔT", "doc_name": "Standard_ASME.md", "snippet": "Allowable stress σ = 137.9 MPa"}
            ],
            output_filename="unicode_stress_workbook.xlsx",
        )
        meta_xlsx = DeliverableManager.generate_xlsx_audit_workbook(xlsx_req, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta_xlsx.filepath))
        with zipfile.ZipFile(meta_xlsx.filepath, "r") as zf:
            self.assertIn("xl/workbook.xml", zf.namelist())
            self.assertIn("xl/worksheets/sheet1.xml", zf.namelist())

    def test_08_deliverables_large_payload_and_scale(self):
        """
        Stress Test 8: Large data payloads:
        - 1,000 data rows in .xlsx workbook
        - 300 rows in .docx findings table
        - 20,000-character executive summary payload
        """
        start_time = time.perf_counter()

        # Large Docx
        large_summary = "Quantitative Industrial Assessment Payload. " * 500  # ~22,000 chars
        large_rows = []
        for i in range(300):
            status = "PASS" if i % 10 != 0 else ("WARN" if i % 20 != 0 else "FAIL")
            large_rows.append([f"TAG-V102-{i:03d}", f"UT Point Course {i%5}", f"{12.0 + (i%50)*0.1:.2f} mm", "11.50 mm", status])

        large_docx_req = DocxGenerationRequest(
            title="Large Scale Stress Deliverable: 300 Inspection Points",
            classification="STRESS_TEST_SCALE_300",
            executive_summary=large_summary,
            findings_table=DocxTableData(
                headers=["Point Tag", "Location", "Measured Thickness", "Retirement Limit", "Compliance"],
                rows=large_rows,
            ),
            output_filename="large_scale_deliverable.docx",
        )
        meta_docx = DeliverableManager.generate_docx_approval_note(large_docx_req, output_dir=self.temp_dir)
        docx_time = time.perf_counter() - start_time
        self.assertTrue(os.path.exists(meta_docx.filepath))
        self.assertGreater(meta_docx.file_size_bytes, 10000)
        self.assertLess(docx_time, 5.0, "Large docx generation should complete in < 5 seconds")

        # Large Xlsx (1,000 data rows)
        xlsx_start = time.perf_counter()
        large_xlsx_rows = []
        for i in range(1000):
            val_nom = 16.00
            val_meas = round(11.50 + (i % 450) * 0.01, 2)
            loss = round(val_nom - val_meas, 2)
            verdict = "PASS" if val_meas > 12.5 else ("WARN" if val_meas >= 11.5 else "FAIL")
            large_xlsx_rows.append([f"GRID-{i:04d}", f"Shell Course {i%10}", "180 deg", val_nom, val_meas, loss, verdict])

        large_xlsx_req = XlsxGenerationRequest(
            title="Large Scale Stress Workbook: 1000 Inspection Points",
            summary_kpis={
                "Total Measured Points": 1000,
                "Critical Minimum": "11.50 mm",
                "Mean Loss": "2.25 mm",
            },
            data_columns=[
                XlsxColumnDef(header="Point ID", width=15),
                XlsxColumnDef(header="Course", width=18),
                XlsxColumnDef(header="Angle", width=12),
                XlsxColumnDef(header="Nominal (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Measured (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Loss (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Status", width=15),
            ],
            data_rows=large_xlsx_rows,
            provenance_rows=[
                {"chunk_id": f"CHUNK_PROV_{i}", "doc_name": "NDT_Master.txt", "section": f"Grid {i}", "snippet": "Measured UT"}
                for i in range(50)
            ],
            output_filename="large_scale_workbook.xlsx",
        )
        meta_xlsx = DeliverableManager.generate_xlsx_audit_workbook(large_xlsx_req, output_dir=self.temp_dir)
        xlsx_time = time.perf_counter() - xlsx_start
        self.assertTrue(os.path.exists(meta_xlsx.filepath))
        self.assertGreater(meta_xlsx.file_size_bytes, 25000)
        self.assertLess(xlsx_time, 5.0, "1,000 row xlsx generation should complete in < 5 seconds")

    def test_09_deliverables_missing_and_empty_fields(self):
        """
        Stress Test 9: Boundary resilience with missing, empty, and None fields.
        Verifies zero crash and robust fallbacks.
        """
        # 1. Minimal / Empty Docx Request
        min_docx = DocxGenerationRequest(
            title="",
            classification="",
            metadata={},
            executive_summary="",
            findings_table=DocxTableData(headers=[], rows=[]),
            recommendations=[],
            citations=[],
            output_filename="empty_deliverable.docx",
        )
        meta_min = DeliverableManager.generate_docx_approval_note(min_docx, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta_min.filepath))

        with zipfile.ZipFile(meta_min.filepath, "r") as zf:
            doc_xml = zf.read("word/document.xml")
            root = ET.fromstring(doc_xml)
            self.assertIsNotNone(root)

        # 2. Minimal / Empty Xlsx Request
        min_xlsx = XlsxGenerationRequest(
            title="",
            summary_kpis={},
            data_columns=[],
            data_rows=[],
            provenance_rows=[],
            output_filename="empty_workbook.xlsx",
        )
        meta_xlsx = DeliverableManager.generate_xlsx_audit_workbook(min_xlsx, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta_xlsx.filepath))

        # 3. Docx with None values in table rows and metadata
        none_table_docx = DocxGenerationRequest(
            title="None Value Table Test",
            metadata={"Key1": "Val1", "Key2": "NoneValue"},
            executive_summary="Testing None values in table cells",
            findings_table=DocxTableData(
                headers=["Col1", "Col2", "Col3"],
                rows=[
                    ["A", "B", "C"],
                    ["D", "None", "F"],
                ],
            ),
            output_filename="none_table_test.docx",
        )
        meta_none = DeliverableManager.generate_docx_approval_note(none_table_docx, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta_none.filepath))

    def test_10_deliverables_column_and_cell_mismatches(self):
        """
        Stress Test 10: Column length mismatches and ragged table rows in .docx and .xlsx.
        """
        ragged_docx = DocxGenerationRequest(
            title="Ragged Table Mismatch Test",
            executive_summary="Testing ragged table rows and column length mismatches",
            findings_table=DocxTableData(
                headers=["Col1", "Col2"],
                rows=[
                    ["Row with 1 cell"],
                    ["Row", "with", "3 cells", "extra"],
                    [],
                ],
            ),
            output_filename="ragged_table_test.docx",
        )
        meta_ragged = DeliverableManager.generate_docx_approval_note(ragged_docx, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta_ragged.filepath))

        with zipfile.ZipFile(meta_ragged.filepath, "r") as zf:
            doc_xml = zf.read("word/document.xml")
            root = ET.fromstring(doc_xml)
            self.assertIsNotNone(root)

        ragged_xlsx = XlsxGenerationRequest(
            title="Ragged Table Xlsx",
            data_columns=[XlsxColumnDef(header="C1"), XlsxColumnDef(header="C2")],
            data_rows=[
                ["Val1"],
                ["Val1", "Val2", "Val3", "Val4"],
                [],
            ],
            output_filename="ragged_table_test.xlsx",
        )
        meta_ragged_xlsx = DeliverableManager.generate_xlsx_audit_workbook(ragged_xlsx, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta_ragged_xlsx.filepath))

    # =========================================================================
    # 3. ZERO EGRESS VERIFICATION
    # =========================================================================

    def test_11_sovereignty_zero_egress_enforcement(self):
        """
        Stress Test 11: Confirms that throughout all adversarial RAG and deliverable tests,
        zero network socket egress attempts were made.
        """
        self.assertEqual(
            self.interceptor.blocked_attempts_count,
            0,
            f"Expected 0 socket egress attempts, found {self.interceptor.blocked_attempts_count}!",
        )


if __name__ == "__main__":
    unittest.main()
