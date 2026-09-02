"""
Unit and Integration Tests for SovereignBase: Local Air-Gapped BaaS for MRPL.
Verifies SovereignStore (Firestore clone), SovereignStorage (Cloud Storage clone),
SovereignFunctions (Cloud Functions clone), and SovereignConfig (Remote Config clone).
"""

import json
import os
import unittest

os.environ["SOVEREIGN_GATEWAY_MODE"] = "test"

from starlette.testclient import TestClient
from sovereign_workbench.sovereign_base.database import SovereignDatabase
from sovereign_workbench.sovereign_base.storage import SovereignStorage
from sovereign_workbench.sovereign_base.functions import SovereignFunctions, FunctionEvent
from sovereign_workbench.sovereign_base.remote_config import SovereignConfig
from sovereign_workbench.web.api_service import create_app


class TestSovereignBase(unittest.TestCase):

    def setUp(self):
        self.db = SovereignDatabase(persistence_path=None)
        self.storage = SovereignStorage(storage_root="artifacts/test_buckets")
        self.functions = SovereignFunctions()
        self.config = SovereignConfig(persistence_path=None)
        self.app = create_app()
        self.client = TestClient(self.app)

    def test_01_sovereign_store_crud(self):
        col = self.db.collection("equipment_registry")
        
        # 1. Create document
        doc_ref = col.doc("PUMP-101")
        snap = doc_ref.set({
            "tag": "PUMP-101",
            "type": "Centrifugal",
            "rated_flow_m3h": 420.5,
            "operational": True,
            "tags": ["CDU", "Critical", "Pumps"],
        })
        self.assertTrue(snap.exists)
        self.assertEqual(snap.get("tag"), "PUMP-101")

        # 2. Read document
        read_snap = doc_ref.get()
        self.assertTrue(read_snap.exists)
        self.assertEqual(read_snap.get("rated_flow_m3h"), 420.5)

        # 3. Update document
        updated_snap = doc_ref.update({"operational": False, "maintenance_reason": "Seal leakage"})
        self.assertFalse(updated_snap.get("operational"))
        self.assertEqual(updated_snap.get("type"), "Centrifugal")  # Merged

        # 4. List collections
        cols = self.db.list_collections()
        self.assertIn("equipment_registry", cols)

        # 5. Delete document
        deleted = doc_ref.delete()
        self.assertTrue(deleted)
        self.assertFalse(doc_ref.get().exists)

    def test_02_sovereign_store_queries(self):
        col = self.db.collection("pipe_spools_test")
        col.doc("SP-01").set({"spool": "SP-01", "thickness": 8.2, "service": "Sour", "flags": ["A", "B"]})
        col.doc("SP-02").set({"spool": "SP-02", "thickness": 6.4, "service": "Sweet", "flags": ["B", "C"]})
        col.doc("SP-03").set({"spool": "SP-03", "thickness": 12.0, "service": "Sour", "flags": ["A", "D"]})

        # Test > operator
        gt_results = col.where("thickness", ">", 7.0).get()
        self.assertEqual(len(gt_results), 2)
        spool_names = [d.get("spool") for d in gt_results]
        self.assertIn("SP-01", spool_names)
        self.assertIn("SP-03", spool_names)

        # Test == operator
        sour_results = col.where("service", "==", "Sour").get()
        self.assertEqual(len(sour_results), 2)

        # Test array-contains
        flag_results = col.where("flags", "array-contains", "C").get()
        self.assertEqual(len(flag_results), 1)
        self.assertEqual(flag_results[0].get("spool"), "SP-02")

    def test_03_sovereign_storage_buckets(self):
        bucket = self.storage.bucket("test_inspection_scans")

        # 1. Upload
        sample_data = b"RADIOGRAPHIC SCAN DATA: WELD-04 NO DEFECTS FOUND."
        meta = bucket.upload_bytes(
            blob_name="scan_weld_04.bin",
            data=sample_data,
            content_type="application/octet-stream",
            custom_metadata={"inspector": "eng_shreyansh"},
        )
        self.assertEqual(meta.name, "scan_weld_04.bin")
        self.assertEqual(meta.size_bytes, len(sample_data))
        self.assertTrue(len(meta.sha256_hash) > 0)

        # 2. Download
        downloaded = bucket.download_bytes("scan_weld_04.bin")
        self.assertEqual(downloaded, sample_data)

        # 3. List
        blobs = bucket.list_blobs()
        self.assertGreaterEqual(len(blobs), 1)
        self.assertEqual(blobs[0].name, "scan_weld_04.bin")

        # 4. Delete
        deleted = bucket.delete_blob("scan_weld_04.bin")
        self.assertTrue(deleted)

    def test_04_sovereign_functions_events(self):
        received_events = []

        def my_doc_trigger(evt: FunctionEvent):
            received_events.append(evt)

        self.functions.on_document_write("safety_alerts", my_doc_trigger)
        self.functions.dispatch_doc_event("safety_alerts", "ALERT-01", {"severity": "CRITICAL"})

        self.assertEqual(len(received_events), 1)
        self.assertEqual(received_events[0].resource_id, "safety_alerts/ALERT-01")
        self.assertEqual(received_events[0].data.get("severity"), "CRITICAL")

    def test_05_sovereign_config_remote_flags(self):
        # 1. Default config
        val = self.config.get_parameter("strict_oisd_118_layout_validation")
        self.assertTrue(val)

        # 2. Dynamic Update
        self.config.set_parameter("min_wall_thickness_threshold_mm", 6.8, "Updated turnaround limit")
        new_val = self.config.get_parameter("min_wall_thickness_threshold_mm")
        self.assertEqual(new_val, 6.8)

    def test_06_fastapi_sovereign_base_endpoints(self):
        # 1. List Collections
        res_cols = self.client.get("/api/v1/sovereign-base/collections")
        self.assertEqual(res_cols.status_code, 200)
        self.assertIn("pipe_inspections", res_cols.json()["collections"])

        # 2. Get Document from Firestore clone
        res_doc = self.client.get("/api/v1/sovereign-base/collections/pipe_inspections/10-FW-204")
        self.assertEqual(res_doc.status_code, 200)
        data = res_doc.json()
        self.assertEqual(data["data"]["tag"], "10-FW-204")

        # 3. Write Document to Firestore clone
        res_write = self.client.post(
            "/api/v1/sovereign-base/collections/pipe_inspections/99-TEST-DOC",
            json={"data": {"tag": "99-TEST-DOC", "nominal_thickness_mm": 10.0}},
        )
        self.assertEqual(res_write.status_code, 200)

        # 4. Query Firestore clone
        res_q = self.client.post(
            "/api/v1/sovereign-base/query",
            json={"collection": "pipe_inspections", "field": "nominal_thickness_mm", "op": ">=", "value": 9.5},
        )
        self.assertEqual(res_q.status_code, 200)
        self.assertGreaterEqual(res_q.json()["total_matches"], 1)

        # 5. List Storage Buckets
        res_b = self.client.get("/api/v1/sovereign-base/storage/buckets")
        self.assertEqual(res_b.status_code, 200)
        self.assertIn("deliverable_reports", res_b.json()["buckets"])

        # 6. Remote Config Endpoint
        res_cfg = self.client.get("/api/v1/sovereign-base/config")
        self.assertEqual(res_cfg.status_code, 200)
        self.assertIn("min_wall_thickness_threshold_mm", res_cfg.json()["parameters"])

        # 7. Update Remote Config
        res_cfg_up = self.client.post(
            "/api/v1/sovereign-base/config/test_feature_flag",
            json={"value": True, "description": "Test flag"},
        )
        self.assertEqual(res_cfg_up.status_code, 200)


if __name__ == "__main__":
    unittest.main()
