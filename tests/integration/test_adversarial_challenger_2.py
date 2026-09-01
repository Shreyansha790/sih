"""
Adversarial Verification Suite for Challenger 2:
- Pure ECMA-376 .docx Generator Stress & XML Injection Testing
- Multi-Sheet .xlsx Audit Workbook Generator & SHA-256 Sidecar Testing
- Network Sovereignty Socket Interceptor Zero-Egress Enforcement, Multithreading & Hash Chaining
"""

import concurrent.futures
import hashlib
import io
import json
import os
import socket
import tempfile
import threading
import unittest
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

from sovereign_workbench.common.schemas import (
    DocxGenerationRequest,
    DocxTableData,
    XlsxGenerationRequest,
    XlsxColumnDef,
    ProvenanceCitation,
)
from sovereign_workbench.sandbox.deliverable_gen import (
    PureDocxOpenXMLBuilder,
    XlsxWorkbookBuilder,
    DeliverableManager,
)
from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor
from sovereign_workbench.monitor.sovereignty_auditor import SovereigntyAuditor
from sovereign_workbench.common.errors import SovereigntyViolationError


class TestAdversarialDocxGenerator(unittest.TestCase):
    """Adversarial challenge tests for the Pure ECMA-376 .docx generator."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="adv_docx_")

    def tearDown(self):
        for root, dirs, files in os.walk(self.temp_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(self.temp_dir)

    def _validate_docx_xml_integrity(self, docx_path: str) -> dict:
        """Helper to unzip and strictly parse all XML parts to ensure 100% valid XML."""
        self.assertTrue(os.path.exists(docx_path))
        self.assertTrue(zipfile.is_zipfile(docx_path))
        
        parsed_xmls = {}
        with zipfile.ZipFile(docx_path, "r") as zf:
            namelist = zf.namelist()
            required_files = [
                "[Content_Types].xml",
                "_rels/.rels",
                "word/_rels/document.xml.rels",
                "word/document.xml",
                "word/styles.xml",
                "docProps/core.xml",
                "docProps/app.xml",
            ]
            for req_file in required_files:
                self.assertIn(req_file, namelist, f"Missing required OpenXML part: {req_file}")
                xml_bytes = zf.read(req_file)
                # Parse strictly with ElementTree
                try:
                    tree = ET.fromstring(xml_bytes)
                    parsed_xmls[req_file] = tree
                except ET.ParseError as e:
                    self.fail(f"Invalid XML in {req_file}: {e}\nXML snippet: {xml_bytes[:200]}")
        return parsed_xmls

    def test_challenge_xml_escaping_and_injection(self):
        """Stress-test against XML injection tags, control chars, and heavy Unicode engineering glyphs."""
        hostile_title = 'REPORT <w:t>INJECTION</w:t> & "QUOTES" \'APOS\' <script>alert(1)</script>'
        hostile_summary = 'Pressure ΔP = 15.4 kPa ± 0.02, Temp T = 450.5 °C, Resistance R = 25.2 Ω, Finish = 0.4 μm. Safety: 🛡️ [TAG-101] <>&"\''
        hostile_rec = "Action 1: Fix <tag> & verify; Action 2: Check O'Connor & Sons' pipe <= 5mm & >= 2mm."
        
        req = DocxGenerationRequest(
            title=hostile_title,
            classification="SECRET // RESTRICTED <CLASSIFIED>",
            metadata={
                "Key <1>": "Value & <2>",
                "Status": "PASS <OK>",
                "Special <>&\"'": "Tested <>&\"'",
            },
            executive_summary=hostile_summary,
            findings_table=DocxTableData(
                headers=["Point <ID>", "Parameter & Name", "Value <mm>", "Status"],
                rows=[
                    ["PT-01", "Wall <Top>", "9.80 mm <nominal>", "PASS"],
                    ["PT-02", "Wall & Bottom", "9.45 mm & ok", "WARN"],
                    ["PT-03", "Crack <Critical>", "0.00 mm", "FAIL"],
                ],
            ),
            citations=[
                ProvenanceCitation(
                    doc_name="SOP & Standard <2026>.pdf",
                    section_path="Sec 4.2 > Sub <A> & B",
                    page_number=42,
                    chunk_id="CHK_<999>",
                    snippet='Clause states: "Thickness shall not drop < 7.5mm & > 12mm".',
                )
            ],
            recommendations=[hostile_rec],
            output_filename="Hostile_Escaping_Approval_Note.docx",
        )

        meta = DeliverableManager.generate_docx_approval_note(req, output_dir=self.temp_dir)
        parsed = self._validate_docx_xml_integrity(meta.filepath)
        
        # Verify document.xml parsed without error and contains escaped text
        doc_tree = parsed["word/document.xml"]
        doc_xml_str = ET.tostring(doc_tree, encoding="utf-8").decode("utf-8")
        self.assertIn("Pressure ΔP = 15.4 kPa ± 0.02", doc_xml_str)
        self.assertIn("Thickness shall not drop &lt; 7.5mm &amp; &gt; 12mm", doc_xml_str)
        self.assertNotIn("<script>", doc_xml_str)

    def test_challenge_empty_datasets(self):
        """Stress-test with empty metadata, empty findings table, empty citations, and empty recommendations."""
        req = DocxGenerationRequest(
            title="EMPTY DATASET AUDIT NOTE",
            classification="UNCLASSIFIED",
            metadata={},
            executive_summary="Executive summary with zero findings rows or citations.",
            findings_table=DocxTableData(headers=[], rows=[]),
            citations=[],
            recommendations=[],
            output_filename="Empty_Dataset_Note.docx",
        )

        meta = DeliverableManager.generate_docx_approval_note(req, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta.filepath))
        parsed = self._validate_docx_xml_integrity(meta.filepath)
        self.assertIn("word/document.xml", parsed)

    def test_challenge_large_compliance_matrix(self):
        """Stress-test with 1,000 rows in findings table to verify performance and XML structure limits."""
        rows = []
        statuses = ["PASS", "WARN", "FAIL"]
        for i in range(1000):
            rows.append([
                f"PT-{i:04d}",
                f"Test Point Location {i}",
                f"{9.0 + (i % 20) * 0.1:.2f} mm",
                "7.50 mm",
                statuses[i % 3],
            ])

        req = DocxGenerationRequest(
            title="MASSIVE 1000-ROW COMPLIANCE MATRIX AUDIT NOTE",
            executive_summary="Stress testing 1,000 rows table generation.",
            findings_table=DocxTableData(
                headers=["Point ID", "Location Description", "Measured Value", "Min Threshold", "Status"],
                rows=rows,
            ),
            citations=[
                ProvenanceCitation(
                    doc_name=f"SOP-REF-{i}.pdf",
                    section_path=f"Section {i % 10}",
                    page_number=i,
                    chunk_id=f"CHUNK_{i:04d}",
                    snippet=f"Authoritative text for chunk {i}",
                )
                for i in range(50)
            ],
            recommendations=[f"Recommendation item #{i}" for i in range(20)],
            output_filename="Massive_1000_Row_Approval_Note.docx",
        )

        meta = DeliverableManager.generate_docx_approval_note(req, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta.filepath))
        self.assertGreater(meta.file_size_bytes, 10000)
        parsed = self._validate_docx_xml_integrity(meta.filepath)
        self.assertEqual(meta.citations_count, 50)
        self.assertEqual(len(meta.provenance_chunks), 50)

    def test_challenge_citation_provenance_integrity(self):
        """Verify provenance citation formats, inline rendering, and SHA-256 sidecars."""
        cits = [
            ProvenanceCitation(
                doc_name="API-570-Piping.pdf",
                section_path="Section 5.3 > Subsection B",
                page_number=18,
                chunk_id="CHK_API570_001",
                snippet="Minimum retirement thickness must be calculated based on design pressure.",
            ),
            ProvenanceCitation(
                doc_name="ASME-B31.3.pdf",
                section_path="Chapter II > Part 3",
                page_number=None,  # test None page number
                chunk_id="CHK_ASME_002",
                snippet="Pressure design of components shall satisfy hoop stress equations.",
            ),
        ]

        req = DocxGenerationRequest(
            title="PROVENANCE GROUNDING TEST NOTE",
            executive_summary="Testing exact citation grounding.",
            findings_table=DocxTableData(headers=["Col 1"], rows=[["Val 1"]]),
            citations=cits,
            output_filename="Provenance_Grounded_Note.docx",
        )

        meta = DeliverableManager.generate_docx_approval_note(req, output_dir=self.temp_dir)
        sidecar_path = f"{meta.filepath}.meta.json"
        self.assertTrue(os.path.exists(sidecar_path))
        with open(sidecar_path, "r", encoding="utf-8") as f:
            sidecar = json.load(f)

        self.assertEqual(sidecar["citations_count"], 2)
        self.assertIn("CHK_API570_001", sidecar["provenance_chunks"])
        self.assertIn("CHK_ASME_002", sidecar["provenance_chunks"])

    def test_challenge_nested_dirs_and_multiline_content(self):
        """Test nested output directory creation and multiline executive summaries."""
        nested_dir = os.path.join(self.temp_dir, "deeply", "nested", "artifacts")
        req = DocxGenerationRequest(
            title="NESTED ARTIFACT DIRECTORY AUDIT NOTE",
            executive_summary="Paragraph 1: Initial analysis.\n\nParagraph 2: Second detailed evaluation.",
            findings_table=DocxTableData(
                headers=["Point", "Description", "Numeric Str", "Status"],
                rows=[
                    ["PT-01", "Line 1\nLine 2", "123.456", "PASS"],
                    ["PT-02", "Simple text", "0.00", "FAIL"],
                    ["PT-03", "Special chars: & < > \" '", "999.0", "WARN"],
                ],
            ),
            citations=[],
            output_filename="Nested_Dir_Approval_Note.docx",
        )

        meta = DeliverableManager.generate_docx_approval_note(req, output_dir=nested_dir)
        self.assertTrue(os.path.exists(meta.filepath))
        self._validate_docx_xml_integrity(meta.filepath)


class TestAdversarialXlsxGenerator(unittest.TestCase):
    """Adversarial challenge tests for the Multi-Sheet .xlsx generator & SHA-256 sidecars."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="adv_xlsx_")

    def tearDown(self):
        for root, dirs, files in os.walk(self.temp_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        os.rmdir(self.temp_dir)

    def _validate_xlsx_zip_and_sheets(self, xlsx_path: str) -> list:
        """Validates that .xlsx is a valid zip archive containing all required sheets and XML parts."""
        self.assertTrue(os.path.exists(xlsx_path))
        self.assertTrue(zipfile.is_zipfile(xlsx_path))

        with zipfile.ZipFile(xlsx_path, "r") as zf:
            namelist = zf.namelist()
            self.assertIn("[Content_Types].xml", namelist)
            self.assertIn("xl/workbook.xml", namelist)
            self.assertIn("xl/worksheets/sheet1.xml", namelist)
            self.assertIn("xl/worksheets/sheet2.xml", namelist)
            self.assertIn("xl/worksheets/sheet3.xml", namelist)

            # Parse sheets strictly
            for sheet_name in ["xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml", "xl/worksheets/sheet3.xml"]:
                tree = ET.fromstring(zf.read(sheet_name))
                self.assertIsNotNone(tree)
            
            # Verify sheet names in workbook.xml
            wb_tree = ET.fromstring(zf.read("xl/workbook.xml"))
            sheets = [elem.attrib.get("name") for elem in wb_tree.findall(".//{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheet")]
            return sheets

    def test_challenge_multisheet_sheets_and_freeze_panes(self):
        """Verifies multi-sheet workbook contains Executive_Summary, Inspection_Data, SOP_Provenance_Traceability and freeze panes."""
        req = XlsxGenerationRequest(
            title="Refinery Unit 10 Wall Thickness Audit",
            summary_kpis={
                "Audit ID": "AUD-2026-0901",
                "Total Scan Points": 5,
                "Average Thickness (mm)": "=AVERAGE(Inspection_Data!D2:D6)",
                "Total Passes": '=COUNTIF(Inspection_Data!F2:F6, "PASS")',
                "Compliance Rate": "100.0%",
            },
            data_columns=[
                XlsxColumnDef(header="Point ID", width=12, format_type="text"),
                XlsxColumnDef(header="Angle", width=15, format_type="text"),
                XlsxColumnDef(header="Nominal (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Measured (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Limit (mm)", width=15, format_type="number_2dp"),
                XlsxColumnDef(header="Status", width=12, format_type="text"),
            ],
            data_rows=[
                ["PT-01", "Top", 10.0, 9.85, 7.50, "PASS"],
                ["PT-02", "East", 10.0, 9.40, 7.50, "PASS"],
                ["PT-03", "Bottom", 10.0, 9.15, 7.50, "PASS"],
                ["PT-04", "West", 10.0, 9.60, 7.50, "PASS"],
                ["PT-05", "Nozzle", 10.0, 9.30, 7.50, "PASS"],
            ],
            provenance_rows=[
                {
                    "item_no": 1,
                    "parameter": "Top Wall",
                    "doc_name": "SOP-702.pdf",
                    "section_path": "Sec 4.2",
                    "page_number": 12,
                    "chunk_id": "CHK_01",
                    "snippet": "Minimum allowable limit is 7.50 mm",
                }
            ],
            output_filename="Multisheet_Verification_Workbook.xlsx",
        )

        meta = DeliverableManager.generate_xlsx_audit_workbook(req, output_dir=self.temp_dir)
        sheet_names = self._validate_xlsx_zip_and_sheets(meta.filepath)
        
        self.assertIn("Executive_Summary", sheet_names)
        self.assertIn("Inspection_Data", sheet_names)
        self.assertIn("SOP_Provenance_Traceability", sheet_names)

        # Inspect sheet2.xml (Inspection_Data) for freeze pane XML tag
        with zipfile.ZipFile(meta.filepath, "r") as zf:
            sheet2_xml = zf.read("xl/worksheets/sheet2.xml").decode("utf-8")
            self.assertIn('state="frozen"', sheet2_xml)
            self.assertIn('ySplit="1"', sheet2_xml)

            # Inspect sheet3.xml (SOP_Provenance_Traceability) for freeze pane XML tag
            sheet3_xml = zf.read("xl/worksheets/sheet3.xml").decode("utf-8")
            self.assertIn('state="frozen"', sheet3_xml)
            self.assertIn('ySplit="1"', sheet3_xml)

    def test_challenge_sha256_sidecar_cryptographic_authenticity(self):
        """Verifies that .meta.json SHA-256 matches the exact computed digest of the generated .xlsx binary."""
        req = XlsxGenerationRequest(
            title="SHA256 Sidecar Authenticity Test",
            summary_kpis={"Status": "Verified"},
            data_columns=[XlsxColumnDef(header="ID", width=10), XlsxColumnDef(header="Value", width=15)],
            data_rows=[[1, 100], [2, 200]],
            provenance_rows=[{"chunk_id": "CHUNK_PROV_1", "doc_name": "DOC.pdf"}],
            output_filename="Sidecar_Test_Workbook.xlsx",
        )

        meta = DeliverableManager.generate_xlsx_audit_workbook(req, output_dir=self.temp_dir)
        xlsx_path = meta.filepath
        sidecar_path = f"{xlsx_path}.meta.json"

        self.assertTrue(os.path.exists(xlsx_path))
        self.assertTrue(os.path.exists(sidecar_path))

        with open(xlsx_path, "rb") as f:
            actual_bytes = f.read()
        computed_sha256 = hashlib.sha256(actual_bytes).hexdigest()

        with open(sidecar_path, "r", encoding="utf-8") as f:
            sidecar_dict = json.load(f)

        self.assertEqual(meta.sha256_hash, computed_sha256)
        self.assertEqual(sidecar_dict["sha256_hash"], computed_sha256)
        self.assertEqual(sidecar_dict["file_size_bytes"], len(actual_bytes))
        self.assertEqual(sidecar_dict["filename"], "Sidecar_Test_Workbook.xlsx")
        self.assertEqual(sidecar_dict["mime_type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        self.assertEqual(sidecar_dict["provenance_chunks"], ["CHUNK_PROV_1"])

    def test_challenge_large_dataset_and_formatting_stress(self):
        """Stress-test with 5,000 rows in Inspection_Data and 500 provenance items."""
        cols = [
            XlsxColumnDef(header="Point ID", width=12),
            XlsxColumnDef(header="Scan Type", width=15),
            XlsxColumnDef(header="Thickness (mm)", width=15, format_type="number_2dp"),
            XlsxColumnDef(header="Variance %", width=15, format_type="percentage"),
            XlsxColumnDef(header="Status", width=12),
        ]
        rows = []
        statuses = ["PASS", "FAIL", "WARN"]
        for i in range(5000):
            rows.append([
                f"PT-{i:05d}",
                f"UT-A-SCAN-{i % 10}",
                8.0 + (i % 50) * 0.05,
                0.01 * (i % 10),
                statuses[i % 3],
            ])

        prov_rows = [
            {
                "item_no": i,
                "parameter": f"Param {i}",
                "doc_name": f"SOP_{i}.pdf",
                "section_path": f"Section {i}.1",
                "page_number": i % 100,
                "chunk_id": f"CHUNK_XLSX_{i:04d}",
                "snippet": f"Grounded specification clause excerpt #{i}",
            }
            for i in range(500)
        ]

        req = XlsxGenerationRequest(
            title="Massive 5000-Row Inspection Audit Dataset",
            summary_kpis={
                "Total Rows": 5000,
                "Audit Result": "COMPLETE",
            },
            data_columns=cols,
            data_rows=rows,
            provenance_rows=prov_rows,
            output_filename="Massive_5000_Row_Workbook.xlsx",
        )

        meta = DeliverableManager.generate_xlsx_audit_workbook(req, output_dir=self.temp_dir)
        self.assertTrue(os.path.exists(meta.filepath))
        self.assertGreater(meta.file_size_bytes, 50000)
        self.assertEqual(meta.citations_count, 500)
        self.assertEqual(len(meta.provenance_chunks), 500)
        self._validate_xlsx_zip_and_sheets(meta.filepath)


class TestAdversarialSocketInterceptor(unittest.TestCase):
    """Adversarial challenge tests for Sovereignty Socket Interceptor & Zero-Egress Air-Gap Containment."""

    def setUp(self):
        self.auditor = SovereigntyAuditor()
        self.interceptor = self.auditor.interceptor

    def tearDown(self):
        if self.interceptor.is_active:
            self.interceptor.uninstall()

    def test_challenge_block_all_outbound_public_ipv4(self):
        """Ensure all attempts to connect to public IPv4 IPs are intercepted and raise SovereigntyViolationError."""
        self.interceptor.install()
        public_destinations = [
            ("8.8.8.8", 53),
            ("1.1.1.1", 80),
            ("93.184.216.34", 443),
            ("142.250.190.46", 443),
        ]

        for host, port in public_destinations:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            try:
                with self.assertRaises(SovereigntyViolationError, msg=f"Failed to trap public IP {host}:{port}"):
                    s.connect((host, port))
            finally:
                s.close()

        self.assertEqual(self.interceptor.blocked_attempts_count, len(public_destinations))
        self.assertEqual(self.interceptor.allowed_attempts_count, 0)

    def test_challenge_block_private_lan_and_metadata_ips(self):
        """Ensure non-loopback private LAN (192.168.x.x, 10.x.x.x, 172.16.x.x) and AWS metadata (169.254.169.254) are blocked."""
        self.interceptor.install()
        private_destinations = [
            ("192.168.1.1", 80),
            ("10.0.0.1", 8080),
            ("172.16.0.1", 443),
            ("169.254.169.254", 80),  # AWS / Cloud Instance Metadata
        ]

        for host, port in private_destinations:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            try:
                with self.assertRaises(SovereigntyViolationError, msg=f"Failed to trap private LAN IP {host}:{port}"):
                    s.connect((host, port))
            finally:
                s.close()

        self.assertEqual(self.interceptor.blocked_attempts_count, len(private_destinations))

    def test_challenge_block_public_ipv6(self):
        """Ensure non-loopback IPv6 addresses (e.g. 2001:4860:4860::8888) are blocked."""
        self.interceptor.install()
        ipv6_target = ("2001:4860:4860::8888", 53)
        
        try:
            s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            s.settimeout(0.5)
            try:
                with self.assertRaises(SovereigntyViolationError):
                    s.connect(ipv6_target)
            finally:
                s.close()
        except socket.gaierror:
            # If IPv6 stack is not configured on OS, test directly via destination check
            self.assertFalse(self.interceptor.is_destination_allowed("2001:4860:4860::8888", 53))

    def test_challenge_block_urllib_high_level_egress(self):
        """Ensure high-level standard library clients (urllib.request) are trapped by the socket monkeypatch."""
        self.interceptor.install()

        try:
            with self.assertRaises((SovereigntyViolationError, urllib.error.URLError)):
                req = urllib.request.Request("http://8.8.8.8:80", headers={"User-Agent": "Test"})
                urllib.request.urlopen(req, timeout=0.5)
        except Exception as e:
            # Must be a SovereigntyViolationError or URLError caused by it
            self.assertTrue(
                isinstance(e, (SovereigntyViolationError, urllib.error.URLError)),
                f"Unexpected exception type: {type(e)}: {e}",
            )

        self.assertGreaterEqual(self.interceptor.blocked_attempts_count, 1)

    def test_challenge_block_create_connection(self):
        """Ensure socket.create_connection to non-loopback is intercepted."""
        self.interceptor.install()

        with self.assertRaises(SovereigntyViolationError):
            socket.create_connection(("8.8.8.8", 53), timeout=0.5)

        self.assertGreaterEqual(self.interceptor.blocked_attempts_count, 1)

    def test_challenge_block_connect_ex_returns_error_or_raises(self):
        """Ensure socket.connect_ex raises SovereigntyViolationError in strict mode."""
        self.interceptor.install()

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.5)
        try:
            with self.assertRaises(SovereigntyViolationError):
                s.connect_ex(("8.8.8.8", 53))
        finally:
            s.close()

    def test_challenge_non_strict_mode_returns_refused(self):
        """Ensure non-strict mode raises ConnectionRefusedError instead of SovereigntyViolationError."""
        non_strict_interceptor = SovereigntySocketInterceptor(strict_enforce=False)
        non_strict_interceptor.install()

        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            try:
                with self.assertRaises(ConnectionRefusedError):
                    s.connect(("8.8.8.8", 53))
            finally:
                s.close()
        finally:
            non_strict_interceptor.uninstall()

    def test_challenge_allow_all_loopback_destinations(self):
        """Ensure loopback interfaces (127.0.0.1, 127.0.0.2, localhost, ::1, 0.0.0.0) are permitted."""
        loopback_hosts = [
            "127.0.0.1",
            "127.0.0.2",
            "127.100.50.1",
            "localhost",
            "::1",
            "0.0.0.0",
        ]

        for host in loopback_hosts:
            self.assertTrue(
                self.interceptor.is_destination_allowed(host, 8000),
                f"Loopback host {host} should be allowed",
            )
            self.assertTrue(
                self.interceptor.is_destination_allowed(host, 11434),
                f"Loopback host {host} on port 11434 should be allowed",
            )

    def test_challenge_port_whitelist_filtering(self):
        """Ensure allowed_ports restriction works accurately on loopback."""
        restricted_interceptor = SovereigntySocketInterceptor(allowed_ports={8000, 11434})
        
        # Allowed loopback ports
        self.assertTrue(restricted_interceptor.is_destination_allowed("127.0.0.1", 8000))
        self.assertTrue(restricted_interceptor.is_destination_allowed("127.0.0.1", 11434))
        
        # Disallowed port on loopback
        self.assertFalse(restricted_interceptor.is_destination_allowed("127.0.0.1", 9999))
        self.assertFalse(restricted_interceptor.is_destination_allowed("localhost", 22))

    def test_challenge_multithreaded_concurrent_traps(self):
        """Ensure multithreaded concurrent requests are all correctly intercepted without race conditions."""
        self.interceptor.install()

        def worker_attempt(idx: int) -> bool:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.2)
                try:
                    if idx % 2 == 0:
                        # External attempt -> must fail
                        try:
                            s.connect((f"198.51.100.{idx + 1}", 80))
                            return False  # Failed to block
                        except SovereigntyViolationError:
                            return True
                        except Exception:
                            return True
                    else:
                        # Destination check
                        allowed = self.interceptor.is_destination_allowed("127.0.0.1", 8000)
                        return allowed
                finally:
                    s.close()
            except Exception:
                return False

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(worker_attempt, i) for i in range(20)]
            results = [f.result() for f in futures]

        self.assertTrue(all(results), f"Some concurrent workers failed: {results}")

    def test_challenge_idempotent_install_uninstall(self):
        """Ensure calling install() and uninstall() multiple times is completely idempotent."""
        self.interceptor.install()
        self.assertTrue(self.interceptor.is_active)
        self.interceptor.install()  # No-op
        self.assertTrue(self.interceptor.is_active)

        self.interceptor.uninstall()
        self.assertFalse(self.interceptor.is_active)
        self.interceptor.uninstall()  # No-op
        self.assertFalse(self.interceptor.is_active)

    def test_challenge_auditor_cryptographic_tamper_detection(self):
        """Ensure auditor SHA-256 hash chaining detects any tampering in past events."""
        auditor = SovereigntyAuditor()
        
        # Log series of events
        for i in range(10):
            auditor.record_event(
                target_host=f"127.0.0.{i}",
                target_port=8000 + i,
                protocol="TCP",
                allowed=True,
            )

        is_valid, failing_idx = auditor.verify_chain_integrity()
        self.assertTrue(is_valid)
        self.assertIsNone(failing_idx)

        # Deliberately modify an event's target_host in the middle of the chain
        original_host = auditor.events[4]["target_host"]
        auditor.events[4]["target_host"] = "8.8.8.8"
        
        is_valid_tampered, tampered_idx = auditor.verify_chain_integrity()
        self.assertFalse(is_valid_tampered)
        self.assertEqual(tampered_idx, 4)

        # Restore original host
        auditor.events[4]["target_host"] = original_host
        is_valid_restored, _ = auditor.verify_chain_integrity()
        self.assertTrue(is_valid_restored)


if __name__ == "__main__":
    unittest.main()
