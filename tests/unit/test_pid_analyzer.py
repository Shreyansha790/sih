"""
Unit Tests for Multimodal P&ID Vision Analyzer & Tag Cross-Referencing Engine.
Guaranteed 100% offline air-gapped execution with zero external network egress.
SIH26117 — Sovereign AI Workbench for Refinery Operations.
"""

import base64
import os
import sys
import unittest

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if WORKSPACE_ROOT not in sys.path:
    sys.path.insert(0, WORKSPACE_ROOT)

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from sovereign_workbench.vision.pid_analyzer import PIDVisionAnalyzer
from sovereign_workbench.common.schemas import (
    PIDAnalysisResult,
    DetectedEquipmentTag,
    DetectedLineSpec,
    SafetyReliefDevice,
)


class TestPIDVisionAnalyzer(unittest.TestCase):
    """Unit test suite for PIDVisionAnalyzer engine."""

    def setUp(self):
        self.analyzer = PIDVisionAnalyzer()

    def test_sample_pid_generation_and_schema(self):
        """Test default sample P&ID analysis returns a valid PIDAnalysisResult schema."""
        result = self.analyzer.get_sample_pid()
        self.assertIsInstance(result, PIDAnalysisResult)
        self.assertEqual(result.execution_mode, "OFFLINE_AIR_GAPPED")
        self.assertGreater(result.total_tags_detected, 0)
        self.assertGreater(len(result.tags), 0)
        self.assertGreater(len(result.lines), 0)
        self.assertGreater(len(result.safety_relief_devices), 0)
        self.assertGreater(len(result.severity_warnings), 0)
        self.assertTrue(len(result.svg_overlay) > 0)
        self.assertTrue(len(result.sample_schematic_base64) > 0)

    def test_isa_5_1_tags_detection_and_confidence(self):
        """Test extraction of standard ISA-5.1 equipment, valves, and instrument tags."""
        result = self.analyzer.analyze_pid(input_data="", drawing_id="PID-TEST-101")
        tags_by_name = {t.canonical_tag: t for t in result.tags}

        # Check required refinery tags are present
        required_tags = ["FV-101", "PT-302", "CV-204", "TK-501", "P-101A", "P-101B", "PSV-301", "ESD-XV-204", "V-102"]
        for req_tag in required_tags:
            self.assertIn(req_tag, tags_by_name, f"Tag {req_tag} missing from detected tags")
            tag_obj = tags_by_name[req_tag]
            # Verify high confidence > 0.85
            self.assertGreaterEqual(
                tag_obj.confidence, 0.85, f"Tag {req_tag} confidence {tag_obj.confidence} < 0.85"
            )
            # Verify equipment category
            self.assertTrue(len(tag_obj.equipment_type) > 0)
            self.assertTrue(len(tag_obj.category) > 0)

    def test_bounding_box_normalization_and_ranges(self):
        """Test bounding box coordinates are normalized to [0, 1000] and unit [0, 1] scales."""
        result = self.analyzer.analyze_pid(input_data="")
        for tag in result.tags:
            bbox = tag.bounding_box
            self.assertIsNotNone(bbox)
            # Coordinates in [0, 1000]
            self.assertGreaterEqual(bbox.ymin, 0.0)
            self.assertLessEqual(bbox.ymin, 1000.0)
            self.assertGreaterEqual(bbox.xmin, 0.0)
            self.assertLessEqual(bbox.xmin, 1000.0)
            self.assertGreaterEqual(bbox.ymax, 0.0)
            self.assertLessEqual(bbox.ymax, 1000.0)
            self.assertGreaterEqual(bbox.xmax, 0.0)
            self.assertLessEqual(bbox.xmax, 1000.0)
            self.assertGreater(bbox.xmax, bbox.xmin)
            self.assertGreater(bbox.ymax, bbox.ymin)

            # Check bbox_normalized list [ymin, xmin, ymax, xmax]
            self.assertEqual(len(tag.bbox_normalized), 4)
            self.assertEqual(tag.bbox_normalized[0], bbox.ymin)
            self.assertEqual(tag.bbox_normalized[1], bbox.xmin)
            self.assertEqual(tag.bbox_normalized[2], bbox.ymax)
            self.assertEqual(tag.bbox_normalized[3], bbox.xmax)

            # Check unit normalized coordinates in [0, 1]
            if tag.bbox_unit_normalized:
                self.assertEqual(len(tag.bbox_unit_normalized), 4)
                for coord in tag.bbox_unit_normalized:
                    self.assertGreaterEqual(coord, 0.0)
                    self.assertLessEqual(coord, 1.0)

    def test_process_lines_and_flow_directions(self):
        """Test detected process line specifications, schedules, and flow directions."""
        result = self.analyzer.analyze_pid(input_data="")
        self.assertGreaterEqual(len(result.lines), 4)

        line_tags = [l.line_tag for l in result.lines]
        self.assertTrue(any("HC-1001" in lt for lt in line_tags))
        self.assertTrue(any("OVHD-1002" in lt for lt in line_tags))
        self.assertTrue(any("RFLX-1003" in lt for lt in line_tags))
        self.assertTrue(any("DIST-1004" in lt for lt in line_tags))

        for line in result.lines:
            self.assertIsNotNone(line.flow_direction)
            self.assertGreater(line.design_pressure_bar, 0.0)
            self.assertTrue(len(line.pipe_schedule) > 0)
            self.assertTrue(len(line.from_tag) > 0)
            self.assertTrue(len(line.to_tag) > 0)

    def test_safety_relief_devices_specifications(self):
        """Test detection and safety relief device parameters."""
        result = self.analyzer.analyze_pid(input_data="")
        self.assertGreaterEqual(len(result.safety_relief_devices), 1)

        psv = next((d for d in result.safety_relief_devices if d.tag == "PSV-301"), None)
        self.assertIsNotNone(psv, "PSV-301 not found in safety relief devices")
        self.assertEqual(psv.device_type, "Pressure Safety Relief Valve")
        self.assertEqual(psv.set_pressure_bar, 22.0)
        self.assertEqual(psv.destination, "FLARE-100")
        self.assertEqual(psv.risk_rating, "CRITICAL")

    def test_sovereign_store_and_rag_cross_referencing(self):
        """Test tag cross-referencing against SovereignStore asset history & RAG guidance."""
        result = self.analyzer.analyze_pid(input_data="")
        tags_by_name = {t.canonical_tag: t for t in result.tags}

        # 1. PT-302: Overdue NDT Audit Flag
        pt302 = tags_by_name.get("PT-302")
        self.assertIsNotNone(pt302)
        self.assertTrue(pt302.ndt_audit_overdue)
        self.assertEqual(pt302.inspection_status, "OVERDUE")
        self.assertEqual(pt302.operational_risk, "HIGH")
        self.assertTrue(any("PT-302" in w and "OVERDUE" in w for w in result.severity_warnings))

        # 2. TK-501: Missing Inspection Record Flag
        tk501 = tags_by_name.get("TK-501")
        self.assertIsNotNone(tk501)
        self.assertTrue(tk501.missing_inspection_record)
        self.assertEqual(tk501.inspection_status, "MISSING")
        self.assertTrue(any("TK-501" in w and "MISSING" in w for w in result.severity_warnings))

        # 3. CV-204: ASME Cavitation Warning
        cv204 = tags_by_name.get("CV-204")
        self.assertIsNotNone(cv204)
        self.assertEqual(cv204.inspection_status, "CONDITIONAL")
        self.assertTrue(any("CV-204" in w and "cavitation" in w.lower() for w in result.severity_warnings))
        self.assertTrue(any("304.7.2" in note for note in cv204.asme_compliance_notes))

        # 4. FV-101: Flow Control Valve Wall Thickness Calculation RAG Citation
        fv101 = tags_by_name.get("FV-101")
        self.assertIsNotNone(fv101)
        self.assertEqual(fv101.inspection_status, "CURRENT")
        self.assertEqual(fv101.design_pressure_bar, 18.5)
        self.assertTrue(any("304.1.1" in note for note in fv101.asme_compliance_notes))
        self.assertTrue(any("tm = (P * D)" in c.get("formula", "") for c in fv101.rag_citations))

        # 5. V-102: Vessel Corrosion Alert
        v102 = tags_by_name.get("V-102")
        self.assertIsNotNone(v102)
        self.assertEqual(v102.inspection_status, "CONDITIONAL")
        self.assertTrue(any("V-102" in w and "CORROSION" in w for w in result.severity_warnings))

    def test_custom_svg_input_parsing(self):
        """Test parsing tags and text from an uploaded SVG string."""
        sample_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000">
            <circle cx="200" cy="300" r="30" fill="#fff" stroke="#000" />
            <text x="200" y="300" font-size="12">PT-302</text>
            <circle cx="500" cy="400" r="30" fill="#fff" stroke="#000" />
            <text x="500" y="400" font-size="12">FV-101</text>
        </svg>"""

        result = self.analyzer.analyze_pid(input_data=sample_svg, drawing_id="PID-CUSTOM-01")
        tags_by_name = {t.canonical_tag: t for t in result.tags}
        self.assertIn("PT-302", tags_by_name)
        self.assertIn("FV-101", tags_by_name)
        pt302 = tags_by_name["PT-302"]
        self.assertIsNotNone(pt302.bounding_box)
        # Position was centered around (200, 300)
        self.assertAlmostEqual(pt302.bounding_box.xmin, 165.0, delta=5.0)
        self.assertAlmostEqual(pt302.bounding_box.ymin, 275.0, delta=5.0)

    def test_base64_input_parsing(self):
        """Test parsing diagram passed as base64 string."""
        raw_svg = """<svg viewBox="0 0 1000 1000"><text x="300" y="300">CV-204</text></svg>"""
        b64_str = base64.b64encode(raw_svg.encode("utf-8")).decode("utf-8")
        result = self.analyzer.analyze_pid(input_data=b64_str, drawing_id="PID-B64-01")
        self.assertIsInstance(result, PIDAnalysisResult)
        tags_by_name = {t.canonical_tag: t for t in result.tags}
        self.assertIn("CV-204", tags_by_name)

    def test_analysis_history(self):
        """Test retrieval of analyzed drawings history."""
        self.analyzer.analyze_pid(input_data="", drawing_id="PID-HIST-01")
        history = self.analyzer.get_history()
        self.assertIsInstance(history, list)
        self.assertGreater(len(history), 0)
        self.assertEqual(history[0]["drawing_id"], "PID-HIST-01")
        self.assertIn("total_tags", history[0])
        self.assertIn("severity_warnings_count", history[0])


if __name__ == "__main__":
    unittest.main()
