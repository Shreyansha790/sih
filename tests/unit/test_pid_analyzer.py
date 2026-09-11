"""
Unit Tests for Multimodal P&ID Vision Analyzer & Tag Cross-Referencing Engine.
Guaranteed 100% offline air-gapped execution with zero external network egress.
SIH26117 — Sovereign AI Workbench for Refinery Operations.
"""

import base64
import io
import os
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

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

    def test_raster_png_file_input_and_coordinate_scaling(self):
        """Test analyzing a real PNG raster image from disk with coordinate scaling."""
        if not HAS_PIL:
            self.skipTest("PIL not installed")

        # Create a 1600x1200 test image
        img = Image.new("RGB", (1600, 1200), color=(18, 18, 21))
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
            img.save(tmp_path, format="PNG")

        try:
            result = self.analyzer.analyze_pid(input_data=tmp_path, drawing_id="PID-RASTER-DISK-01")
            self.assertIsInstance(result, PIDAnalysisResult)
            self.assertEqual(result.image_width, 1600)
            self.assertEqual(result.image_height, 1200)
            self.assertEqual(result.execution_mode, "OFFLINE_AIR_GAPPED")
            self.assertIn('<image href="data:image/png;base64,', result.svg_overlay)
            self.assertIn('viewBox="0 0 1600 1200"', result.svg_overlay)

            # Check normalized bounding box for FV-101 (canonical unit coords: [0.47, 0.70, 0.53, 0.76])
            tags_by_name = {t.canonical_tag: t for t in result.tags}
            self.assertIn("FV-101", tags_by_name)
            fv101 = tags_by_name["FV-101"]
            self.assertAlmostEqual(fv101.bounding_box.xmin, 700.0, delta=5.0)
            self.assertAlmostEqual(fv101.bounding_box.ymin, 470.0, delta=5.0)
            self.assertAlmostEqual(fv101.bbox_unit_normalized[1], 0.70, delta=0.01)
            self.assertAlmostEqual(fv101.bbox_unit_normalized[0], 0.47, delta=0.01)

            # Check SVG overlay contains scaled rect (0.70 * 1600 = 1120.0, 0.47 * 1200 = 564.0)
            self.assertIn('x="1120.0"', result.svg_overlay)
            self.assertIn('y="564.0"', result.svg_overlay)
            self.assertIn("<title>", result.svg_overlay)
            self.assertIn("FV-101", result.svg_overlay)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    def test_raster_bytes_and_data_url_inputs(self):
        """Test analyzing raster image passed as raw bytes or data:image/png;base64 URL."""
        if not HAS_PIL:
            self.skipTest("PIL not installed")

        img = Image.new("RGB", (800, 600), color=(24, 24, 27))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw_bytes = buf.getvalue()

        # 1. Raw bytes input
        res_bytes = self.analyzer.analyze_pid(input_data=raw_bytes, drawing_id="PID-BYTES-01")
        self.assertEqual(res_bytes.image_width, 800)
        self.assertEqual(res_bytes.image_height, 600)
        self.assertGreater(len(res_bytes.tags), 0)

        # 2. data:image/png;base64 URL input
        b64_data_url = f"data:image/png;base64,{base64.b64encode(raw_bytes).decode('utf-8')}"
        res_url = self.analyzer.analyze_pid(input_data=b64_data_url, drawing_id="PID-DATAURL-01")
        self.assertEqual(res_url.image_width, 800)
        self.assertEqual(res_url.image_height, 600)
        self.assertGreater(len(res_url.tags), 0)

    def test_dual_train_pump_tag_extraction(self):
        """Test extracting compound dual-train tags like P-101A/B and individual train units."""
        sample_svg = """<svg viewBox="0 0 1000 1000">
            <text x="620" y="550">P-101A/B</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=sample_svg, drawing_id="PID-DUAL-PUMP")
        tags_by_name = {t.canonical_tag: t for t in result.tags}

        # Verify compound tag and individual train pumps are extracted
        self.assertIn("P-101A/B", tags_by_name)
        self.assertIn("P-101A", tags_by_name)
        self.assertIn("P-101B", tags_by_name)

        p_dual = tags_by_name["P-101A/B"]
        self.assertEqual(p_dual.category, "PUMP")
        self.assertEqual(p_dual.design_pressure_bar, 25.0)
        self.assertGreaterEqual(p_dual.confidence, 0.85)
        self.assertTrue(any("API 610" in note for note in p_dual.asme_compliance_notes))

    def test_edge_cases_and_error_paths(self):
        """Test graceful degradation on empty, None, corrupted base64, malformed XML, and XXE."""
        # 1. Empty string input
        res_empty = self.analyzer.analyze_pid(input_data="")
        self.assertIsInstance(res_empty, PIDAnalysisResult)
        self.assertGreater(len(res_empty.tags), 0)

        # 2. None input
        res_none = self.analyzer.analyze_pid(input_data=None)
        self.assertIsInstance(res_none, PIDAnalysisResult)
        self.assertGreater(len(res_none.tags), 0)

        # 3. Nonexistent file path
        res_nofile = self.analyzer.analyze_pid(input_data="/nonexistent/schematic_xyz.png")
        self.assertIsInstance(res_nofile, PIDAnalysisResult)
        self.assertGreater(len(res_nofile.tags), 0)

        # 4. Corrupted base64 string
        res_corrupt_b64 = self.analyzer.analyze_pid(input_data="---THIS-IS-NOT-VALID-BASE64---")
        self.assertIsInstance(res_corrupt_b64, PIDAnalysisResult)
        self.assertGreater(len(res_corrupt_b64.tags), 0)

        # 5. Malformed XML string
        res_malformed_xml = self.analyzer.analyze_pid(input_data="<svg><unclosed tag without closing")
        self.assertIsInstance(res_malformed_xml, PIDAnalysisResult)
        self.assertGreater(len(res_malformed_xml.tags), 0)

        # 6. XXE entity expansion attempt
        xxe_payload = '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg><text x="100" y="100">&xxe; PT-302</text></svg>'
        res_xxe = self.analyzer.analyze_pid(input_data=xxe_payload)
        self.assertIsInstance(res_xxe, PIDAnalysisResult)
        self.assertIn("PT-302", [t.canonical_tag for t in res_xxe.tags])

        # 7. Dict input payloads
        res_dict1 = self.analyzer.analyze_pid(input_data={"svg": "<svg><text x='100' y='100'>CV-204</text></svg>"})
        self.assertIn("CV-204", [t.canonical_tag for t in res_dict1.tags])

        res_dict2 = self.analyzer.analyze_pid(input_data={"drawing_id": "PID-DICT-02"})
        self.assertEqual(res_dict2.drawing_id, "PID-DICT-02")

    def test_custom_process_lines_and_relief_devices(self):
        """Test extracting custom piping line specs and safety relief devices from SVG."""
        custom_svg = """<svg viewBox="0 0 1000 1000">
            <text x="300" y="300">10"-STM-2001-A1A-CS-N 24.5 bar Sch 80</text>
            <text x="500" y="500">PSV-402 35.0 bar</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=custom_svg, drawing_id="PID-CUSTOM-LINES")

        # Check custom line
        self.assertTrue(any("STM-2001" in l.line_tag for l in result.lines))
        line_obj = next(l for l in result.lines if "STM-2001" in l.line_tag)
        self.assertEqual(line_obj.nominal_size_inch, 10.0)
        self.assertEqual(line_obj.pipe_schedule, "Sch 80")
        self.assertEqual(line_obj.design_pressure_bar, 24.5)

        # Check custom relief device
        self.assertTrue(any(d.tag == "PSV-402" for d in result.safety_relief_devices))
        psv_obj = next(d for d in result.safety_relief_devices if d.tag == "PSV-402")
        self.assertEqual(psv_obj.set_pressure_bar, 35.0)
        self.assertEqual(psv_obj.device_type, "Pressure Safety Relief Valve")

    def test_large_viewbox_and_coordinate_normalization(self):
        """Test analyzing 4K/high-res drawings with viewBox > 1000 and coordinates scaled to [0, 1000]."""
        large_svg = """<svg viewBox="0 0 4000 3000">
            <text x="3200" y="2400">PT-302</text>
            <text x="800" y="600">CV-204</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=large_svg, drawing_id="PID-4K-LARGE")
        self.assertEqual(result.image_width, 4000)
        self.assertEqual(result.image_height, 3000)

        tags_by_name = {t.canonical_tag: t for t in result.tags}
        self.assertIn("PT-302", tags_by_name)
        pt302 = tags_by_name["PT-302"]

        # Ensure bounding box strictly satisfies [0.0, 1000.0] schema invariants
        self.assertLessEqual(pt302.bounding_box.xmax, 1000.0)
        self.assertLessEqual(pt302.bounding_box.ymax, 1000.0)
        self.assertGreaterEqual(pt302.bounding_box.xmin, 0.0)
        self.assertGreaterEqual(pt302.bounding_box.ymin, 0.0)
        self.assertGreaterEqual(pt302.bounding_box.xmax, pt302.bounding_box.xmin)
        self.assertGreaterEqual(pt302.bounding_box.ymax, pt302.bounding_box.ymin)

        # Expected normalized x = (3200 / 4000) * 1000 = 800, y = (2400 / 3000) * 1000 = 800
        self.assertAlmostEqual(pt302.bounding_box.center_x, 800.0, delta=20.0)
        self.assertAlmostEqual(pt302.bounding_box.center_y, 800.0, delta=20.0)

        # Ensure unit normalized is strictly on [0, 1]
        for val in pt302.bbox_unit_normalized:
            self.assertGreaterEqual(val, 0.0)
            self.assertLessEqual(val, 1.0)
        self.assertAlmostEqual(pt302.bbox_unit_normalized[1], 0.80, delta=0.03)
        self.assertAlmostEqual(pt302.bbox_unit_normalized[0], 0.80, delta=0.03)

    def test_negative_and_out_of_bounds_coordinates_resilience(self):
        """Test graceful bounding box clamping on negative coordinates or extreme offsets."""
        svg_negative = """<svg viewBox="0 0 1000 1000">
            <text x="-250" y="-150">CV-204</text>
            <text x="5000" y="5000">FV-101</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_negative, drawing_id="PID-EXTREME-COORDS")
        tags_by_name = {t.canonical_tag: t for t in result.tags}

        self.assertIn("CV-204", tags_by_name)
        cv = tags_by_name["CV-204"]
        self.assertGreaterEqual(cv.bounding_box.ymin, 0.0)
        self.assertGreaterEqual(cv.bounding_box.xmin, 0.0)
        self.assertGreaterEqual(cv.bounding_box.ymax, cv.bounding_box.ymin)
        self.assertGreaterEqual(cv.bounding_box.xmax, cv.bounding_box.xmin)

        self.assertIn("FV-101", tags_by_name)
        fv = tags_by_name["FV-101"]
        self.assertLessEqual(fv.bounding_box.ymax, 1000.0)
        self.assertLessEqual(fv.bounding_box.xmax, 1000.0)

    def test_html_character_entities_in_svg_drawing(self):
        """Test that HTML entities like &deg; and &plusmn; in CAD SVGs do not crash XML parser."""
        svg_with_entities = """<svg viewBox="0 0 1000 1000">
            <text x="400" y="300">PT-302 45&deg;C &plusmn; 2%</text>
            <text x="600" y="500">FV-101 &micro;bar &times; 10</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_with_entities, drawing_id="PID-HTML-ENTITIES")
        tag_canons = [t.canonical_tag for t in result.tags]
        self.assertIn("PT-302", tag_canons)
        self.assertIn("FV-101", tag_canons)
        pt302 = next(t for t in result.tags if t.canonical_tag == "PT-302")
        # Ensure position was preserved (x ~ 400, y ~ 300) rather than fallback to 100
        self.assertAlmostEqual(pt302.bounding_box.center_x, 400.0, delta=20.0)
        self.assertAlmostEqual(pt302.bounding_box.center_y, 300.0, delta=20.0)

    def test_tspan_nested_coordinates_extraction(self):
        """Test that coordinates specified on child <tspan> nodes are extracted accurately."""
        svg_tspan = """<svg viewBox="0 0 1000 1000">
            <text>
                <tspan x="720" y="480">CV-204</tspan>
            </text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_tspan, drawing_id="PID-TSPAN-COORDS")
        cv = next(t for t in result.tags if t.canonical_tag == "CV-204")
        self.assertAlmostEqual(cv.bounding_box.center_x, 720.0, delta=20.0)
        self.assertAlmostEqual(cv.bounding_box.center_y, 480.0, delta=20.0)

    def test_multi_line_split_bubble_tag_detection(self):
        """Test recognizing ISA-5.1 tags split across multi-line bubble text (e.g. PT on top, 302 below)."""
        svg_split = """<svg viewBox="0 0 1000 1000">
            <text x="550" y="220">PT</text>
            <text x="550" y="240">302</text>
            <text x="800" y="400">TK-501</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_split, drawing_id="PID-SPLIT-BUBBLE")
        tag_canons = [t.canonical_tag for t in result.tags]
        self.assertIn("PT-302", tag_canons)
        self.assertIn("TK-501", tag_canons)
        pt = next(t for t in result.tags if t.canonical_tag == "PT-302")
        self.assertAlmostEqual(pt.bounding_box.center_x, 550.0, delta=20.0)
        self.assertGreaterEqual(pt.confidence, 0.85)

    def test_custom_uploaded_svg_interactive_overlay_injection(self):
        """Test that custom user-uploaded SVGs receive bounding-box overlay group and click bindings."""
        svg_custom = """<svg viewBox="0 0 1000 1000">
            <text x="500" y="500">FV-101</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_custom, drawing_id="PID-CUSTOM-OVERLAY")
        self.assertIn('id="pid-bounding-box-overlays"', result.svg_overlay)
        self.assertIn('selectPIDTag', result.svg_overlay)
        self.assertIn('id="tag-FV-101"', result.svg_overlay)
        self.assertIn('<title>', result.svg_overlay)

    def test_svg_rotation_transform_parsing(self):
        """Test that SVG rotate(deg, cx, cy) transforms are parsed into 2D affine matrix without crashing."""
        svg_rot = """<svg viewBox="0 0 1000 1000">
            <g transform="rotate(90 500 500)">
                <text x="500" y="400">CV-204</text>
            </g>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_rot, drawing_id="PID-ROTATION")
        cv = next(t for t in result.tags if t.canonical_tag == "CV-204")
        self.assertIsNotNone(cv.bounding_box)
        self.assertGreater(cv.bounding_box.xmax, cv.bounding_box.xmin)

    def test_metric_dn_pipe_size_conversion(self):
        """Test parsing metric DN piping sizes (DN100, DN50, DN25, DN150) converted accurately to inches."""
        svg_metric = """<svg viewBox="0 0 1000 1000">
            <text x="200" y="200">DN100-HC-1001-A1A-CS-N 24.5 bar Sch 80</text>
            <text x="400" y="400">DN50-STM-2001-A1A 18.5 bar</text>
            <text x="600" y="600">DN25-P-101 10.0 bar</text>
            <text x="800" y="800">DN150-DIST-1004 Sch 40</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_metric, drawing_id="PID-METRIC-DN")
        lines_by_tag = {l.line_tag: l for l in result.lines}

        # DN100 -> 4.0 inches
        l100 = next(l for l in result.lines if "1001" in l.line_tag)
        self.assertEqual(l100.nominal_size_inch, 4.0)
        self.assertEqual(l100.pipe_schedule, "Sch 80")
        self.assertEqual(l100.design_pressure_bar, 24.5)

        # DN50 -> 2.0 inches
        l50 = next(l for l in result.lines if "2001" in l.line_tag)
        self.assertEqual(l50.nominal_size_inch, 2.0)

        # DN25 -> 1.0 inch
        l25 = next(l for l in result.lines if "P-101" in l.line_tag)
        self.assertEqual(l25.nominal_size_inch, 1.0)

        # DN150 -> 6.0 inches
        l150 = next(l for l in result.lines if "1004" in l.line_tag)
        self.assertEqual(l150.nominal_size_inch, 6.0)

    def test_fractional_pipe_sizes_and_spec_slashes(self):
        """Test parsing small bore fractional pipe sizes (3/4\", 1 1/2\", 1/2\") and slashes in spec codes."""
        svg_frac = """<svg viewBox="0 0 1000 1000">
            <text x="200" y="200">3/4"-STM-2001-A1A/CS-N 24.5 bar Sch 80</text>
            <text x="400" y="400">1 1/2"-HC-1002-A1A/B 18.5 bar</text>
            <text x="600" y="600">1/2"-DR-1003-D1A 10.0 bar</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_frac, drawing_id="PID-FRACTIONAL")

        # 3/4" -> 0.75 inches, spec contains /CS-N
        l_34 = next(l for l in result.lines if "2001" in l.line_tag)
        self.assertEqual(l_34.nominal_size_inch, 0.75)
        self.assertIn("3/4", l_34.line_tag)
        self.assertIn("A1A/CS-N", l_34.piping_spec)

        # 1 1/2" -> 1.5 inches, spec contains /B
        l_15 = next(l for l in result.lines if "1002" in l.line_tag)
        self.assertEqual(l_15.nominal_size_inch, 1.5)
        self.assertIn("A1A/B", l_15.piping_spec)

        # 1/2" -> 0.5 inches
        l_12 = next(l for l in result.lines if "1003" in l.line_tag)
        self.assertEqual(l_12.nominal_size_inch, 0.5)

    def test_pressure_units_conversion_psig_mpa_kpa(self):
        """Test converting design and set pressures in psig, MPa, and kPa to standard bar units."""
        svg_press = """<svg viewBox="0 0 1000 1000">
            <text x="200" y="200">8"-OVHD-1002-B1A-CS-N 300 psig Sch 40</text>
            <text x="400" y="400">10"-STM-2001-A1A 2.5 MPa</text>
            <text x="600" y="600">4"-DIST-1004-A1A 2200 kPa</text>
            <text x="700" y="700">PSV-401 350 psig</text>
            <text x="800" y="800">ESD-XV-501 2.2 MPa</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_press, drawing_id="PID-PRESSURE-UNITS")

        # 300 psig = 300 * 0.0689476 = 20.68 bar
        l_psig = next(l for l in result.lines if "1002" in l.line_tag)
        self.assertAlmostEqual(l_psig.design_pressure_bar, 20.68, delta=0.5)

        # 2.5 MPa = 25.0 bar
        l_mpa = next(l for l in result.lines if "2001" in l.line_tag)
        self.assertEqual(l_mpa.design_pressure_bar, 25.0)

        # 2200 kPa = 22.0 bar
        l_kpa = next(l for l in result.lines if "1004" in l.line_tag)
        self.assertEqual(l_kpa.design_pressure_bar, 22.0)

        # PSV-401: 350 psig = 24.13 bar
        psv401 = next(d for d in result.safety_relief_devices if d.tag == "PSV-401")
        self.assertAlmostEqual(psv401.set_pressure_bar, 24.13, delta=0.5)

        # ESD-XV-501: 2.2 MPa = 22.0 bar
        esd501 = next(d for d in result.safety_relief_devices if d.tag == "ESD-XV-501")
        self.assertEqual(esd501.set_pressure_bar, 22.0)

    def test_triple_and_multi_train_equipment_tags(self):
        """Test extracting 3-train and 4-train equipment tags like P-101A/B/C and E-101A/B/C/D."""
        svg_multi = """<svg viewBox="0 0 1000 1000">
            <text x="300" y="300">P-101A/B/C</text>
            <text x="600" y="600">E-101A/B/C/D</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_multi, drawing_id="PID-MULTI-TRAIN")
        tags_by_name = {t.canonical_tag: t for t in result.tags}

        # Pumps A, B, C and compound
        self.assertIn("P-101A/B/C", tags_by_name)
        self.assertIn("P-101A", tags_by_name)
        self.assertIn("P-101B", tags_by_name)
        self.assertIn("P-101C", tags_by_name)
        self.assertEqual(tags_by_name["P-101C"].category, "PUMP")

        # Exchangers A, B, C, D and compound
        self.assertIn("E-101A/B/C/D", tags_by_name)
        self.assertIn("E-101A", tags_by_name)
        self.assertIn("E-101B", tags_by_name)
        self.assertIn("E-101C", tags_by_name)
        self.assertIn("E-101D", tags_by_name)

    def test_asme_standard_code_filtering_no_false_fired_heaters(self):
        """Test that ASME B31.3 and ANSI B16.5 text references are NOT falsely detected as B-31/B-16 fired heaters."""
        svg_notes = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">Designed per ASME B31.3 Section 304.1.1 and ANSI B16.5 Class 300</text>
            <text x="300" y="300">FV-101</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_notes, drawing_id="PID-STANDARDS-FILTER")
        detected_canons = [t.canonical_tag for t in result.tags]

        # Verify neither B-31 nor B-16 false fired heater is detected
        self.assertNotIn("B-31", detected_canons)
        self.assertNotIn("B-16", detected_canons)
        # Real equipment tag IS detected
        self.assertIn("FV-101", detected_canons)

    def test_offset_viewbox_origin_coordinate_normalization(self):
        """Test that SVGs with negative viewBox origin (e.g. viewBox=\"-500 -500 1000 1000\") normalize accurately."""
        svg_offset = """<svg viewBox="-500 -500 1000 1000">
            <text x="0" y="0">CV-204</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_offset, drawing_id="PID-OFFSET-VIEWBOX")
        cv = next(t for t in result.tags if t.canonical_tag == "CV-204")

        # (0, 0) on viewBox [-500, -500, 1000, 1000] corresponds to normalized center (500, 500)
        self.assertAlmostEqual(cv.bounding_box.center_x, 500.0, delta=20.0)
        self.assertAlmostEqual(cv.bounding_box.center_y, 500.0, delta=20.0)

    def test_high_res_4k_and_hyphenated_multi_line_bubbles(self):
        """Test multi-line split bubble pairing on 4K high-res canvas and with hyphenated prefixes (ESD-XV)."""
        # 1. 4000x3000 high-res canvas with 70px dy gap between PT and 302
        svg_4k_bubble = """<svg viewBox="0 0 4000 3000">
            <text x="2000" y="1500">PT</text>
            <text x="2000" y="1575">302</text>
        </svg>"""
        res_4k = self.analyzer.analyze_pid(input_data=svg_4k_bubble, drawing_id="PID-4K-BUBBLE")
        canons_4k = [t.canonical_tag for t in res_4k.tags]
        self.assertIn("PT-302", canons_4k)

        # 2. Hyphenated prefix bubble (ESD-XV above 204)
        svg_esd = """<svg viewBox="0 0 1000 1000">
            <text x="500" y="200">ESD-XV</text>
            <text x="500" y="230">204</text>
        </svg>"""
        res_esd = self.analyzer.analyze_pid(input_data=svg_esd, drawing_id="PID-ESD-BUBBLE")
        canons_esd = [t.canonical_tag for t in res_esd.tags]
        self.assertIn("ESD-XV-204", canons_esd)

    def test_duplicate_tag_instances_dom_unique_ids(self):
        """Test that multiple instances of the same equipment tag receive unique DOM IDs in SVG overlay."""
        svg_dup = """<svg viewBox="0 0 1000 1000">
            <text x="200" y="200">FV-101</text>
            <text x="600" y="600">FV-101</text>
        </svg>"""
        result = self.analyzer.analyze_pid(input_data=svg_dup, drawing_id="PID-DUPLICATE-INSTANCES")
        self.assertGreaterEqual(len(result.tags), 2)
        # Primary tag ID and disambiguated secondary tag ID
        self.assertIn('id="tag-FV-101"', result.svg_overlay)
        self.assertIn('id="tag-FV-101-2"', result.svg_overlay)

    def test_corrupt_non_image_bytes_graceful_fallback(self):
        """Test that arbitrary non-image binary data does not render as fake broken PNG in SVG overlay."""
        corrupt_bytes = b"CORRUPTED_BINARY_NOT_AN_IMAGE_PAYLOAD_0011223344"
        result = self.analyzer.analyze_pid(input_data=corrupt_bytes, drawing_id="PID-CORRUPT-BYTES")
        self.assertIsInstance(result, PIDAnalysisResult)
        self.assertEqual(result.execution_mode, "OFFLINE_AIR_GAPPED")
        self.assertGreater(result.total_tags_detected, 0)
        # Verify it fell back cleanly to synthetic SVG rather than rendering broken base64
        self.assertNotIn("data:image/png;base64,Q09SUlVQVEVE", result.svg_overlay)

    def test_sovereignty_socket_zero_egress_during_pid_analysis(self):
        """Test that active SovereigntySocketInterceptor confirms zero socket egress during all P&ID operations."""
        from sovereign_workbench.monitor.socket_interceptor import SovereigntySocketInterceptor

        interceptor = SovereigntySocketInterceptor(strict_enforce=True)
        interceptor.install()
        try:
            malicious_svg = """<svg viewBox="0 0 1000 1000">
                <image href="http://8.8.8.8:80/evil.png" x="0" y="0" width="100" height="100"/>
                <text x="300" y="300">PT-302</text>
            </svg>"""
            result = self.analyzer.analyze_pid(input_data=malicious_svg, drawing_id="PID-AIRGAP-TEST")
            self.assertEqual(result.execution_mode, "OFFLINE_AIR_GAPPED")
            self.assertIn("PT-302", [t.canonical_tag for t in result.tags])
            # Ensure zero blocked or allowed external network attempts occurred
            self.assertEqual(interceptor.blocked_attempts_count, 0)
        finally:
            interceptor.uninstall()


    def test_chemical_formulas_not_extracted_as_equipment(self):
        """Test that chemical and utility fluid codes (H2S, CO2, H2O, SO2, NH3) are not extracted as equipment tags."""
        svg_chem = """<svg viewBox="0 0 1000 1000">
            <text x="200" y="200">H2S Sour Gas Header Line</text>
            <text x="400" y="400">CO2 Stripper Column Overhead</text>
            <text x="600" y="600">H2O Desalter Wash Water Injection</text>
            <text x="800" y="800">4"-H2S-2001-C1A-SS-N-ET</text>
            <text x="300" y="300">CV-204</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_chem, drawing_id="PID-CHEM-TEST")
        extracted_tags = [t.canonical_tag for t in res.tags]
        self.assertNotIn("H-25", extracted_tags, "H2S must not be extracted as Fired Heater H-25")
        self.assertNotIn("H-20", extracted_tags, "H2O must not be extracted as Fired Heater H-20")
        self.assertNotIn("C-02", extracted_tags, "CO2 must not be extracted as Column C-02")
        self.assertIn("CV-204", extracted_tags)

    def test_line_specs_complex_fluid_services(self):
        """Test accurate fluid service descriptions for utility and chemical streams (CW, BFW, STM, AMINE, LPG, H2S)."""
        svg_fluids = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">10"-CW-2002-A1A-CS-N</text>
            <text x="200" y="200">3"-BFW-1004-A1A-CS-N</text>
            <text x="300" y="300">6"-LPG-1005-A1A-CS-N-IH</text>
            <text x="400" y="400">8"-AMINE-3002-B1A-CS-N-IS</text>
            <text x="500" y="500">4"-H2S-2001-C1A-SS-N-ET</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_fluids, drawing_id="PID-FLUIDS-TEST")
        lines_by_tag = {l.line_tag: l for l in res.lines}

        # Verify CW is not labeled "CW Hydrocarbon"
        cw_line = next(l for l in res.lines if "CW" in l.line_tag)
        self.assertEqual(cw_line.fluid_service, "Cooling Water")

        # Verify BFW is Boiler Feed Water
        bfw_line = next(l for l in res.lines if "BFW" in l.line_tag)
        self.assertEqual(bfw_line.fluid_service, "Boiler Feed Water")

        # Verify LPG is Liquefied Petroleum Gas
        lpg_line = next(l for l in res.lines if "LPG" in l.line_tag)
        self.assertEqual(lpg_line.fluid_service, "Liquefied Petroleum Gas (LPG)")

        # Verify AMINE is Amine Solution
        amine_line = next(l for l in res.lines if "AMINE" in l.line_tag)
        self.assertEqual(amine_line.fluid_service, "Amine Solution (Acid Gas Absorption)")

        # Verify H2S is Sour Gas
        h2s_line = next(l for l in res.lines if "H2S" in l.line_tag)
        self.assertEqual(h2s_line.fluid_service, "Sour Gas (H2S Rich)")

    def test_line_specs_dual_insulation_suffixes(self):
        """Test parsing of dual and single insulation suffixes into insulation_type."""
        svg_ins = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">6"-LPG-1005-A1A-CS-N-IH-ET</text>
            <text x="200" y="200">8"-AMINE-3002-B1A-CS-N-IS-ET</text>
            <text x="300" y="300">4"-STM-2001-A1A-CS-N-ST-IH</text>
            <text x="400" y="400">12"-HC-1001-A1A-CS-N</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_ins, drawing_id="PID-INSULATION-TEST")
        lines_by_fluid = {l.fluid_service: l for l in res.lines}

        lpg = next(l for l in res.lines if "LPG" in l.line_tag)
        self.assertIn("Electric Heat Traced with Hot Insulation", lpg.insulation_type)

        amine = next(l for l in res.lines if "AMINE" in l.line_tag)
        self.assertIn("Electric Heat Traced with Cold Insulation", amine.insulation_type)

        stm = next(l for l in res.lines if "STM" in l.line_tag)
        self.assertIn("Steam Heat Traced with Hot Insulation", stm.insulation_type)

        hc = next(l for l in res.lines if "HC" in l.line_tag)
        self.assertEqual(hc.insulation_type, "Non-Insulated")

    def test_line_specs_with_spaces_around_hyphens(self):
        """Test that line specs with spaces around hyphens do not truncate metallurgy and insulation."""
        svg_spaces = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">4" - H2S - 2001 - C1A - SS - N - ET</text>
            <text x="200" y="200">6" - LPG - 1005 - A1A - CS - N - IH</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_spaces, drawing_id="PID-SPACED-LINES")
        self.assertEqual(len(res.lines), 2)
        h2s_line = res.lines[0]
        self.assertEqual(h2s_line.piping_spec, "C1A-SS-N-ET")
        self.assertIn("Electric Heat Traced", h2s_line.insulation_type)
        self.assertEqual(h2s_line.nominal_size_inch, 4.0)

        lpg_line = res.lines[1]
        self.assertEqual(lpg_line.piping_spec, "A1A-CS-N-IH")
        self.assertIn("Hot Insulation", lpg_line.insulation_type)
        self.assertEqual(lpg_line.nominal_size_inch, 6.0)

    def test_multi_train_slash_tags_and_section_descriptors(self):
        """Test extracting slash train suffixes (P-101/A, V-102/B) and section descriptors (C-101 TOP)."""
        svg_trains = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">P-101/A</text>
            <text x="200" y="200">V-102/B</text>
            <text x="300" y="300">C-101 TOP</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_trains, drawing_id="PID-SLASH-TAGS")
        tags_by_canon = {t.canonical_tag: t for t in res.tags}

        self.assertIn("P-101A", tags_by_canon)
        self.assertIn("V-102B", tags_by_canon)
        self.assertIn("C-101", tags_by_canon)

        c101 = tags_by_canon["C-101"]
        self.assertEqual(c101.attributes.get("section"), "TOP")
        self.assertIn("TOP", c101.raw_label)

    def test_multi_train_compliance_alerts_inheritance(self):
        """Test that sub-train tags (TK-501A, V-102B) inherit domain compliance and safety alerts."""
        svg_alerts = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">TK-501A</text>
            <text x="200" y="200">V-102B</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_alerts, drawing_id="PID-ALERT-INHERITANCE")
        tags_by_canon = {t.canonical_tag: t for t in res.tags}

        tk = tags_by_canon["TK-501A"]
        self.assertTrue(tk.missing_inspection_record)
        self.assertEqual(tk.operational_risk, "HIGH")
        self.assertTrue(any("TK-501" in w for w in res.severity_warnings))

        v102 = tags_by_canon["V-102B"]
        self.assertEqual(v102.inspection_status, "CONDITIONAL")
        self.assertEqual(v102.operational_risk, "HIGH")
        self.assertTrue(any("V-102" in w for w in res.severity_warnings))

    def test_svg_overlay_xml_well_formed_with_special_characters(self):
        """Test that compliance notes with ampersands (&) and angle brackets generate strictly valid XML."""
        svg_xml = """<svg viewBox="0 0 1000 1000">
            <text x="100" y="100">PT-302</text>
            <text x="300" y="300">FV-101</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_xml, drawing_id="PID-XML-VALIDITY")
        # Parse generated svg_overlay with xml.etree.ElementTree
        root = ET.fromstring(res.svg_overlay)
        self.assertEqual(root.tag.split("}")[-1], "svg")
        # Check title element contents
        titles = [elem.text for elem in root.iter() if elem.tag.split("}")[-1] == "title"]
        self.assertTrue(any("ASME B31.3 Chapter VI & OISD-STD-118" in (t or "") for t in titles))

    def test_sovereign_store_null_data_and_criticality_robustness(self):
        """Test graceful handling of null database document data and respect for database asset criticality."""
        # P-101A is recorded with criticality CRITICAL in sovereign_store.json
        svg_store = """<svg viewBox="0 0 1000 1000">
            <text x="200" y="200">P-101A</text>
        </svg>"""
        res = self.analyzer.analyze_pid(input_data=svg_store, drawing_id="PID-STORE-CRIT")
        p101a = next(t for t in res.tags if t.canonical_tag == "P-101A")
        # SovereignStore has criticality: CRITICAL for P-101A
        self.assertEqual(p101a.operational_risk, "CRITICAL")
        self.assertIsNotNone(p101a.sovereign_store_asset)


if __name__ == "__main__":
    unittest.main()


