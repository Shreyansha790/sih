"""
Unit Tests for P&ID Drawing Intelligence & Topological Graph Extraction Engine.
Verifies symbol detection, coordinate bounding, spatial association, and graph traversal APIs.
"""

import unittest
from sovereign_workbench.rag.multimodal_parser import (
    PIDDrawingParser,
    SyntheticPIDGenerator,
)
from sovereign_workbench.common.schemas import (
    PIDSymbolType,
    EquipmentCategory,
)


class TestPIDDrawingParser(unittest.TestCase):
    """Unit test suite for PIDDrawingParser."""

    def setUp(self):
        self.parser = PIDDrawingParser()
        self.raw_pid = SyntheticPIDGenerator.generate_crude_overhead_pid()
        self.graph = self.parser.parse_pid_data(self.raw_pid)

    def test_symbol_extraction_and_categorization(self):
        """Test extraction of equipment, valves, and instrument symbols."""
        self.assertEqual(len(self.graph.symbols), 22)  # 8 equipment + 6 valves + 8 instruments
        
        # Check major equipment categories
        f101 = self.graph.get_symbol_by_tag("F-101")
        self.assertIsNotNone(f101)
        self.assertEqual(f101.category, EquipmentCategory.FIRED_HEATER)
        self.assertEqual(f101.symbol_type, PIDSymbolType.EQUIPMENT)

        c101 = self.graph.get_symbol_by_tag("C-101")
        self.assertIsNotNone(c101)
        self.assertEqual(c101.category, EquipmentCategory.COLUMN)

        v102 = self.graph.get_symbol_by_tag("V-102")
        self.assertIsNotNone(v102)
        self.assertEqual(v102.category, EquipmentCategory.VESSEL)

        k101a = self.graph.get_symbol_by_tag("K-101A")
        self.assertIsNotNone(k101a)
        self.assertEqual(k101a.category, EquipmentCategory.COMPRESSOR)

        p101a = self.graph.get_symbol_by_tag("P-101A")
        self.assertIsNotNone(p101a)
        self.assertEqual(p101a.category, EquipmentCategory.PUMP)

    def test_coordinate_bounding_box_normalization(self):
        """Test that bounding boxes are grounded on [0, 1000] integer grid."""
        for sym in self.graph.symbols:
            self.assertIsNotNone(sym.bounding_box)
            bb = sym.bounding_box
            self.assertTrue(0 <= bb.xmin <= 1000)
            self.assertTrue(0 <= bb.ymin <= 1000)
            self.assertTrue(0 <= bb.xmax <= 1000)
            self.assertTrue(0 <= bb.ymax <= 1000)
            self.assertTrue(bb.width > 0)
            self.assertTrue(bb.height > 0)

    def test_upstream_and_downstream_graph_traversal(self):
        """Test directed process pipe graph traversal methods."""
        # Downstream from F-101 -> C-101
        down_f101 = self.graph.get_downstream_symbols("F-101")
        down_tags = [s.canonical_tag for s in down_f101]
        self.assertIn("C-101", down_tags)

        # Downstream from C-101 -> E-101A
        down_c101 = self.graph.get_downstream_symbols("C-101")
        down_c_tags = [s.canonical_tag for s in down_c101]
        self.assertIn("E-101A", down_c_tags)

        # Upstream to V-102 -> E-101A
        up_v102 = self.graph.get_upstream_symbols("V-102")
        up_v_tags = [s.canonical_tag for s in up_v102]
        self.assertIn("E-101A", up_v_tags)

    def test_associated_valves_retrieval(self):
        """Test finding connected and spatially proximate isolation/safety valves."""
        v102_valves = self.graph.get_associated_valves("V-102")
        valve_tags = [v.canonical_tag for v in v102_valves]
        # V-102 is directly connected to PSV-301 and near PCV-201
        self.assertTrue("PSV-301" in valve_tags or "PCV-201" in valve_tags)

        f101_valves = self.graph.get_associated_valves("F-101")
        f101_tags = [v.canonical_tag for v in f101_valves]
        self.assertTrue("ESD-XV-204" in f101_tags or "FCV-101" in f101_tags)

    def test_isa_5_1_loop_components(self):
        """Test resolving full ISA-5.1 control loop elements."""
        loop101 = self.graph.get_loop_components("LOOP-101")
        self.assertIsNotNone(loop101)
        self.assertEqual(loop101.transmitter_tag, "FT-101")
        self.assertEqual(loop101.controller_tag, "FIC-101")
        self.assertEqual(loop101.final_element_tag, "FCV-101")

        # Resolving via transmitter tag
        loop201 = self.graph.get_loop_components("PT-201")
        self.assertIsNotNone(loop201)
        self.assertEqual(loop201.loop_tag, "LOOP-201")
        self.assertEqual(loop201.controller_tag, "PIC-201")
        self.assertEqual(loop201.final_element_tag, "PCV-201")

    def test_process_lines_and_specifications(self):
        """Test line inventory and spec properties."""
        self.assertEqual(len(self.graph.lines), 7)
        hc_line = next((l for l in self.graph.lines if "HC-1001" in (l.line_tag or "")), None)
        self.assertIsNotNone(hc_line)
        self.assertEqual(hc_line.nominal_size_inch, 12.0)
        self.assertEqual(hc_line.piping_spec, "A1A")


if __name__ == "__main__":
    unittest.main()
