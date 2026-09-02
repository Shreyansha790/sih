"""
Unit & Integration Tests for Enterprise On-Premise Knowledge Base.
Verifies multi-format parsing, chunk indexing, RBAC security clearance gating, and REST APIs.
"""

import base64
import io
import json
import os
import unittest
import zipfile
import xml.etree.ElementTree as ET

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from starlette.testclient import TestClient
from sovereign_workbench.rag.document_store import (
    EnterpriseKnowledgeStore,
    Department,
    SecurityClearance,
    DocumentRecord,
)
from sovereign_workbench.rag.multi_parser import (
    parse_docx_bytes,
    parse_xlsx_bytes,
    parse_csv_text,
    parse_json_text,
    parse_raw_document,
)
from sovereign_workbench.web.api_service import create_app


class TestEnterpriseKnowledgeBase(unittest.TestCase):

    def setUp(self):
        self.doc_store = EnterpriseKnowledgeStore()
        self.app = create_app()
        self.client = TestClient(self.app)

    def test_01_multi_format_parsing(self):
        # 1. CSV
        csv_sample = "Equipment Tag,Nominal Thickness,Measured Thickness,Status\n10-FW-204,9.50,7.42,OPERATIONAL\n10-P-101A,12.00,11.80,NORMAL"
        parsed_csv = parse_csv_text(csv_sample)
        self.assertIn("10-FW-204", parsed_csv)
        self.assertIn("OPERATIONAL", parsed_csv)

        # 2. JSON
        json_sample = json.dumps({"spool_id": "10-FW-204", "material": "A106-B", "temp_c": 250})
        parsed_json = parse_json_text(json_sample)
        self.assertIn("A106-B", parsed_json)

        # 3. DOCX (synthetic in-memory docx)
        docx_buffer = io.BytesIO()
        with zipfile.ZipFile(docx_buffer, "w") as zf:
            xml_str = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>MRPL Refinery SOP for Feedwater Ultrasonic Testing Section 4.2.1</w:t></w:r></w:p></w:body></w:document>'
            zf.writestr("word/document.xml", xml_str.encode("utf-8"))
        docx_bytes = docx_buffer.getvalue()
        parsed_docx = parse_docx_bytes(docx_bytes)
        self.assertIn("Ultrasonic Testing Section 4.2.1", parsed_docx)

        # 4. Universal dispatcher
        txt_bytes = "ASME B31.3 Section 304.1.1 Minimum wall thickness calculation formula.".encode("utf-8")
        parsed_txt = parse_raw_document("asme_b31_3.txt", txt_bytes)
        self.assertIn("ASME B31.3", parsed_txt)

    def test_02_ingestion_and_chunking(self):
        sample_doc = (
            "# Section 1: Steam Header Inspection Protocol\n\n"
            "All high-pressure steam spools (HP-STM-401) must undergo radiographic profile inspection every 12 months.\n\n"
            "# Section 2: Defect Thresholds\n\n"
            "Wall thinning greater than 30% of nominal wall mandates emergency derating to 40 bar."
        )
        rec = self.doc_store.ingest_document(
            filename="steam_header_protocol.txt",
            content_bytes=sample_doc.encode("utf-8"),
            title="HP Steam Header Inspection Protocol",
            department=Department.ENGINEERING_MAINTENANCE,
            clearance=SecurityClearance.CONFIDENTIAL,
            tags=["Steam", "NDT", "HP-STM-401"],
        )
        self.assertIsNotNone(rec.doc_id)
        self.assertEqual(rec.title, "HP Steam Header Inspection Protocol")
        self.assertEqual(rec.department, Department.ENGINEERING_MAINTENANCE)
        self.assertGreater(rec.chunk_count, 0)

        # Retrieve doc from registry
        stored = self.doc_store.get_document(rec.doc_id)
        self.assertIsNotNone(stored)
        self.assertEqual(stored.filename, "steam_header_protocol.txt")

    def test_03_role_based_access_filtering(self):
        # Ingest Admin-only confidential HR/Admin document
        admin_doc = "CONFIDENTIAL: Internal Refinery Security Audit Credentials Protocol for Admin MRPL 2026."
        self.doc_store.ingest_document(
            filename="admin_security_confidential.txt",
            content_bytes=admin_doc.encode("utf-8"),
            title="Refinery Security Policy",
            department=Department.ADMIN_HR,
            clearance=SecurityClearance.RESTRICTED_ADMIN,
        )

        # 1. Search as INSPECTION_ENGINEER: should NOT see restricted Admin doc
        eng_results = self.doc_store.search_with_rbac(
            query="Internal Refinery Security Audit Credentials Protocol",
            user_role="INSPECTION_ENGINEER",
            top_k=5,
        )
        for r in eng_results:
            self.assertNotEqual(r["clearance"], SecurityClearance.RESTRICTED_ADMIN.value)
            self.assertNotEqual(r["department"], Department.ADMIN_HR.value)

        # 2. Search as REFINERY_ADMIN: should see the restricted Admin doc
        admin_results = self.doc_store.search_with_rbac(
            query="Internal Refinery Security Audit Credentials Protocol",
            user_role="REFINERY_ADMIN",
            top_k=5,
        )
        admin_matches = [r for r in admin_results if r["clearance"] == SecurityClearance.RESTRICTED_ADMIN.value]
        self.assertGreaterEqual(len(admin_matches), 1)

    def test_04_document_deletion(self):
        doc_content = "Temporary document for deletion test."
        rec = self.doc_store.ingest_document(
            filename="temp_delete.txt",
            content_bytes=doc_content.encode("utf-8"),
            title="Temporary Test Doc",
            department=Department.GENERAL,
        )
        self.assertIsNotNone(self.doc_store.get_document(rec.doc_id))

        # Delete
        success = self.doc_store.delete_document(rec.doc_id)
        self.assertTrue(success)
        self.assertIsNone(self.doc_store.get_document(rec.doc_id))

    def test_05_fastapi_knowledge_base_endpoints(self):
        # 1. List Documents
        list_resp = self.client.get("/api/v1/rag/documents")
        self.assertEqual(list_resp.status_code, 200)
        list_data = list_resp.json()
        self.assertGreaterEqual(list_data["total_documents"], 3)

        # 2. Upload Document via API
        upload_resp = self.client.post(
            "/api/v1/rag/documents/upload",
            json={
                "filename": "hydrocracker_operating_manual.txt",
                "content_text": "Hydrocracker Unit HCU-301 operates at 145 bar and 410 C. Emergency depressurization protocol via blowdown valve XV-301.",
                "title": "HCU-301 Operating Manual",
                "department": "PROCESS_OPERATIONS",
                "clearance": "CONFIDENTIAL",
                "tags": ["HCU", "Operations", "Depressurization"],
            },
        )
        self.assertEqual(upload_resp.status_code, 200)
        up_data = upload_resp.json()
        self.assertEqual(up_data["department"], "PROCESS_OPERATIONS")
        uploaded_doc_id = up_data["doc_id"]

        # 3. Search RBAC Endpoint
        search_resp = self.client.post(
            "/api/v1/rag/search-rbac",
            json={"query": "Hydrocracker Unit HCU-301 blowdown valve", "top_k": 3},
        )
        self.assertEqual(search_resp.status_code, 200)
        search_data = search_resp.json()
        self.assertGreater(search_data["total_hits"], 0)
        self.assertIn("HCU-301", search_data["chunks"][0]["text"])

        # 4. Delete Document via API
        del_resp = self.client.delete(f"/api/v1/rag/documents/{uploaded_doc_id}")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(del_resp.json()["status"], "deleted")


if __name__ == "__main__":
    unittest.main()
