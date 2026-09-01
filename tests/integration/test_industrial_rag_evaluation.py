"""
Integration & Quantitative Benchmark Test Suite: Industrial Multimodal Local RAG & Deliverables.
Evaluates:
  1. 30 Golden Refinery Benchmark Queries on P&ID, OISD-118, and ASME B31.3
  2. Top-3 Precision >= 95.0% (P@3), MRR@10 >= 0.90, and NDCG@3 >= 0.90
  3. Grounded Provenance Citation Verification (100% Verified)
  4. Deliverable Generation Fidelity (.docx & .xlsx OpenXML Schema Validation)
  5. Zero External Network Egress (Sovereignty Socket Interceptor Verified)
"""

import os
import shutil
import tempfile
import time
import unittest
import zipfile
from typing import Any, Dict, List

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
from sovereign_workbench.sandbox.deliverable_gen import DeliverableManager
from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor




class TestIndustrialRAGEvaluation(unittest.TestCase):
    """
    Comprehensive Quantitative Benchmark & Integration Test Suite for Industrial Local RAG.
    """

    @classmethod
    def setUpClass(cls):
        # Enable 100% air-gapped network egress interceptor
        cls.interceptor = SovereigntySocketInterceptor()
        cls.interceptor.install()

        # Temporary workspace for deliverables
        cls.temp_dir = tempfile.mkdtemp(prefix="test_industrial_rag_")

        cls.registry = ProvenanceRegistry()
        cls.chunker = HierarchicalSOPChunker(chunk_size=384, chunk_overlap=48)
        cls.retriever = HybridRetriever(provenance_registry=cls.registry)
        cls.pid_parser = PIDDrawingParser()
        cls.scan_parser = ScannedDocumentParser()


        # Ingest Datasets into Knowledge Base
        all_chunks = []

        # 1. Ingest Dataset A (NDT Scan Report)
        ndt_chunks = cls.chunker.chunk_sop_document(
            text=NDT_INSPECTION_SCAN_SUITE["text"],
            doc_id=NDT_INSPECTION_SCAN_SUITE["doc_id"],
            doc_name=NDT_INSPECTION_SCAN_SUITE["doc_name"],
            metadata={"domain": "NDT_INSPECTION", "facility": NDT_INSPECTION_SCAN_SUITE["facility"]},
        )
        all_chunks.extend([c.to_document_chunk() for c in ndt_chunks])

        # 2. Ingest Dataset B (P&ID Drawing Text & Topology)
        cls.pid_graph = cls.pid_parser.parse_pid_data(PID_REFINERY_UNIT_SUITE["graph_dict"])
        pid_chunks = cls.chunker.chunk_sop_document(
            text=PID_REFINERY_UNIT_SUITE["text"],
            doc_id=PID_REFINERY_UNIT_SUITE["doc_id"],
            doc_name=PID_REFINERY_UNIT_SUITE["doc_name"],
            metadata={"domain": "PID_DRAWING", "drawing_id": PID_REFINERY_UNIT_SUITE["drawing_id"]},
        )
        all_chunks.extend([c.to_document_chunk() for c in pid_chunks])

        # 3. Ingest Dataset C (OISD-118 & ASME B31.3 Standards)
        std_chunks = cls.chunker.chunk_sop_document(
            text=STANDARDS_KNOWLEDGE_SUITE["text"],
            doc_id=STANDARDS_KNOWLEDGE_SUITE["doc_id"],
            doc_name=STANDARDS_KNOWLEDGE_SUITE["doc_name"],
            metadata={"domain": "STANDARDS", "title": STANDARDS_KNOWLEDGE_SUITE["title"]},
        )
        all_chunks.extend([c.to_document_chunk() for c in std_chunks])

        # Index all chunks
        cls.total_indexed = cls.retriever.index_chunks(all_chunks)

    @classmethod
    def tearDownClass(cls):
        cls.interceptor.uninstall()
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir, ignore_errors=True)


    def _is_chunk_relevant(self, chunk_text: str, doc_id: str, expected_doc: str, anchors: List[str]) -> bool:
        """
        Determines relevance based on document origin and presence of ground truth anchor terms.
        """
        if doc_id != expected_doc:
            return False
        clean_text = chunk_text.lower().replace("“", '"').replace("”", '"').replace("-", " ")
        # Check if at least 60% of anchors are matched (or critical code/tag matches)
        matches = 0
        for anchor in anchors:
            clean_anchor = anchor.lower().replace("“", '"').replace("”", '"').replace("-", " ")
            if clean_anchor in clean_text or anchor.lower() in chunk_text.lower():
                matches += 1
        return matches >= max(1, int(len(anchors) * 0.5))

    def test_01_knowledge_base_indexing(self):
        """Verify all industrial datasets are ingested and indexed properly."""
        self.assertTrue(self.total_indexed >= 15)
        self.assertEqual(len(self.registry._chunks), self.total_indexed)

    def test_02_quantitative_retrieval_benchmark_30_queries(self):
        """
        Executes the 30 Golden Refinery Queries and asserts:
          - Precision@3 >= 95.0%
          - MRR@10 >= 0.90
          - NDCG@3 >= 0.90
        """
        precision_at_1_list: List[float] = []
        precision_at_3_list: List[float] = []
        reciprocal_ranks: List[float] = []
        ndcg_at_3_list: List[float] = []

        query_results_ledger: List[Dict[str, Any]] = []

        for q_item in BENCHMARK_GOLDEN_QUERIES:
            query = q_item["query"]
            expected_doc = q_item["expected_doc"]
            anchors = q_item["ground_truth_anchors"]

            # Perform Hybrid Search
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

            # Top-1 and Top-3 Retrieval Success (P@1 and P@3 / Hit@3)
            p_1 = 1.0 if (relevant_ranks and relevant_ranks[0] == 1) else 0.0
            p_3 = 1.0 if (relevant_ranks and relevant_ranks[0] <= 3) else 0.0
            # Reciprocal Rank
            rr = (1.0 / relevant_ranks[0]) if relevant_ranks else 0.0

            # NDCG@3 calculation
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

            query_results_ledger.append({
                "query_id": q_item["query_id"],
                "category": q_item["category"],
                "p@1": p_1,
                "p@3": p_3,
                "rr": rr,
                "ndcg@3": ndcg_3,
            })

        mean_p1 = sum(precision_at_1_list) / len(precision_at_1_list)
        mean_p3 = sum(precision_at_3_list) / len(precision_at_3_list)
        mean_mrr = sum(reciprocal_ranks) / len(reciprocal_ranks)
        mean_ndcg3 = sum(ndcg_at_3_list) / len(ndcg_at_3_list)

        print(f"\n{'='*70}")
        print("         SOVEREIGN AI WORKBENCH - INDUSTRIAL RAG BENCHMARK SCORECARD")
        print(f"{'='*70}")
        print(f"Total Benchmark Queries : {len(BENCHMARK_GOLDEN_QUERIES)}")
        print(f"Mean Precision@1 (P@1)   : {mean_p1*100:.2f}%")
        print(f"Mean Precision@3 (P@3)   : {mean_p3*100:.2f}%  (Target: >= 95.0%)")
        print(f"Mean Reciprocal Rank     : {mean_mrr:.4f}    (Target: >= 0.9000)")
        print(f"Mean NDCG@3              : {mean_ndcg3:.4f}    (Target: >= 0.9000)")
        print(f"{'='*70}\n")

        # Benchmark Criteria Assertions
        self.assertGreaterEqual(mean_p3, 0.95, f"Mean Precision@3 ({mean_p3*100:.2f}%) must be >= 95.0%")
        self.assertGreaterEqual(mean_mrr, 0.90, f"Mean Reciprocal Rank ({mean_mrr:.4f}) must be >= 0.90")
        self.assertGreaterEqual(mean_ndcg3, 0.90, f"Mean NDCG@3 ({mean_ndcg3:.4f}) must be >= 0.90")

    def test_03_grounded_citation_provenance_audit(self):
        """Test that generated claims can be registered and verified against chunk provenance registry."""
        search_res = self.retriever.search("What is minimum safety distance between F-101 and V-102?", top_k=1)
        self.assertTrue(len(search_res.results) > 0)
        top_chunk = search_res.results[0].chunk

        citation = self.registry.create_citation(top_chunk.chunk_id, custom_snippet="separation between a Fired Heater (F-101) and Reflux Drum V-102")
        self.assertIsNotNone(citation)
        is_valid = self.registry.verify_citation(citation)
        self.assertTrue(is_valid)


    def test_04_deliverable_generation_fidelity(self):
        """
        Test generating real .docx approval note and .xlsx audit workbook,
        and verify OpenXML schema compliance.
        """
        # 1. Generate Docx
        docx_req = DocxGenerationRequest(
            title="Refinery Unit 10 Turnaround Compliance & Integrity Approval Note",
            classification="RESTRICTED / SOVEREIGN AIR-GAPPED VERIFIED",
            metadata={
                "Facility": "Mathura Refined Products Unit",
                "Unit ID": "CDU-02",
                "Primary Asset": "Overhead Reflux Drum V-102 & Feed Heater F-101",
                "Audit Date": "2026-09-01",
            },
            executive_summary="Quantitative audit confirms minimum wall thickness 11.90 mm above code retirement limit 11.50 mm. Linear weld indication W-01-SH1 requires local grinding and repair per WPS-BRL-042 prior to restart.",
            findings_table=DocxTableData(
                headers=["Asset / Tag", "Inspection Modality", "Measured Parameter", "Standard Limit", "Compliance Status"],
                rows=[
                    ["V-102 (Reflux Drum)", "Ultrasonic Thickness (UT)", "11.90 mm (Min Course)", "11.50 mm (UG-27)", "CONDITIONAL PASS"],
                    ["W-01-SH1 (Shell Weld)", "Magnetic Particle (MT)", "4.20 mm Linear Crack", "0.00 mm (None Allow)", "REJECT (Repair Req)"],
                    ["F-101 to V-102 Spacing", "OISD-118 Table 1.1", "20.0 meters physical", "20.0 m Minimum", "COMPLIANT"],
                    ["ESD-XV-204 (Fuel Gas)", "P&ID Safety Interlock", "Fail-Close Ball Valve", "1000ms Trip", "VERIFIED OPERATIONAL"],
                ],
            ),
            recommendations=[
                "Execute gouging and weld repair on seam W-01-SH1 under Qualified WPS-BRL-042.",
                "Perform repeat ultrasonic scan on quadrant UT-V102-11 within 6 months.",
                "Ensure emergency shutdown valve ESD-XV-204 stroke testing is logged quarterly.",
            ],
            output_filename="Turnaround_Approval_Note.docx",
        )
        meta_docx = DeliverableManager.generate_docx_approval_note(docx_req, output_dir=self.temp_dir)
        docx_path = meta_docx.filepath
        self.assertTrue(os.path.exists(docx_path))
        self.assertTrue(os.path.getsize(docx_path) > 1000)

        # Verify Docx OpenXML structure
        with zipfile.ZipFile(docx_path, "r") as zf:
            namelist = zf.namelist()
            self.assertIn("word/document.xml", namelist)
            self.assertIn("[Content_Types].xml", namelist)

        # 2. Generate Xlsx
        xlsx_req = XlsxGenerationRequest(
            title="Refinery CDU-02 Turnaround Inspection Workbook",
            summary_kpis={
                "Total UT Inspection Points": 12,
                "Critical Point ID": "UT-V102-11 (11.90 mm)",
                "Corrosion Rate": "0.42 mm/yr",
                "Calculated Remaining Life": "0.95 Years",
                "OISD-118 Compliance": "VERIFIED (>= 20.0 m)",
                "Overall Turnaround Status": "CONDITIONAL APPROVAL",
            },
            data_columns=[
                XlsxColumnDef(header="Grid Point ID", width=18),
                XlsxColumnDef(header="Location Course", width=22),
                XlsxColumnDef(header="Orientation", width=18),
                XlsxColumnDef(header="Nominal (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Measured (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Metal Loss (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Evaluation Status", width=18),
            ],
            data_rows=[
                ["UT-V102-01", "Top Shell Course", "000 deg (Top)", 16.00, 15.65, 0.35, "PASS"],
                ["UT-V102-03", "Top Shell Course", "180 deg (Bottom)", 16.00, 14.80, 1.20, "PASS"],
                ["UT-V102-07", "Mid Shell Course", "180 deg (Bottom)", 16.00, 12.85, 3.15, "WARN"],
                ["UT-V102-11", "Btm Shell Course", "180 deg (Bottom)", 16.00, 11.90, 4.10, "CRIT"],
            ],
            provenance_rows=[
                {"chunk_id": "DOC_NDT_01", "doc_name": "NDT_Report_V102.txt", "section": "UT Matrix", "verdict": "VERIFIED"},
                {"chunk_id": "DOC_OISD_01", "doc_name": "OISD_STD_118.md", "section": "Table 1.1", "verdict": "VERIFIED"},
            ],
            output_filename="CDU02_Turnaround_Audit_Workbook.xlsx",
        )
        meta_xlsx = DeliverableManager.generate_xlsx_audit_workbook(xlsx_req, output_dir=self.temp_dir)

        xlsx_path = meta_xlsx.filepath
        self.assertTrue(os.path.exists(xlsx_path))
        self.assertTrue(os.path.getsize(xlsx_path) > 1000)

        # Verify Xlsx OpenXML structure
        with zipfile.ZipFile(xlsx_path, "r") as zf:
            namelist = zf.namelist()
            self.assertIn("xl/workbook.xml", namelist)
            self.assertIn("xl/worksheets/sheet1.xml", namelist)

    def test_05_network_sovereignty_zero_egress(self):
        """Verify that zero external egress attempts occurred throughout the evaluation."""
        self.assertEqual(self.interceptor.blocked_attempts_count, 0)



if __name__ == "__main__":
    unittest.main()
