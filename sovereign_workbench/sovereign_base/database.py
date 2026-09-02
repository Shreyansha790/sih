"""
SovereignStore: On-Premise NoSQL Document Database (Firebase Firestore Clone).
Operates 100% locally with Collections, Documents, Hierarchical Subcollections, and Query Filtering.
"""

import json
import os
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
from pydantic import BaseModel, Field

from sovereign_workbench.common.logger import get_logger

logger = get_logger("sovereign_db")


class DocumentSnapshot(BaseModel):
    id: str
    exists: bool
    data: Dict[str, Any] = Field(default_factory=dict)
    create_time: float = Field(default_factory=time.time)
    update_time: float = Field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return self.data.copy() if self.exists else {}

    def get(self, field: str, default: Any = None) -> Any:
        return self.data.get(field, default)


class Query:
    """Represents a filtered and sorted query against a Collection."""

    def __init__(self, collection_ref: 'CollectionReference'):
        self.collection_ref = collection_ref
        self._filters: List[tuple] = []  # (field, op, value)
        self._limit: Optional[int] = None
        self._order_by: Optional[str] = None
        self._descending: bool = False

    def where(self, field: str, op: str, value: Any) -> 'Query':
        """
        Operators supported: '==', '!=', '>', '>=', '<', '<=', 'in', 'array-contains'.
        """
        self._filters.append((field, op, value))
        return self

    def limit(self, count: int) -> 'Query':
        self._limit = count
        return self

    def order_by(self, field: str, descending: bool = False) -> 'Query':
        self._order_by = field
        self._descending = descending
        return self

    def get(self) -> List[DocumentSnapshot]:
        all_docs = self.collection_ref._get_all_docs_internal()
        results: List[DocumentSnapshot] = []

        for doc in all_docs:
            if not doc.exists:
                continue
            data = doc.data
            match = True

            for field, op, val in self._filters:
                doc_val = data.get(field)
                if op == "==":
                    if doc_val != val:
                        match = False
                        break
                elif op == "!=":
                    if doc_val == val:
                        match = False
                        break
                elif op == ">":
                    if doc_val is None or not (doc_val > val):
                        match = False
                        break
                elif op == ">=":
                    if doc_val is None or not (doc_val >= val):
                        match = False
                        break
                elif op == "<":
                    if doc_val is None or not (doc_val < val):
                        match = False
                        break
                elif op == "<=":
                    if doc_val is None or not (doc_val <= val):
                        match = False
                        break
                elif op == "in":
                    if doc_val not in val:
                        match = False
                        break
                elif op == "array-contains":
                    if not isinstance(doc_val, list) or val not in doc_val:
                        match = False
                        break

            if match:
                results.append(doc)

        if self._order_by:
            results.sort(
                key=lambda d: d.data.get(self._order_by) or "",
                reverse=self._descending,
            )

        if self._limit is not None:
            results = results[:self._limit]

        return results


class DocumentReference:
    """Represents a reference to a specific document in a collection."""

    def __init__(self, collection_ref: 'CollectionReference', doc_id: str):
        self.collection_ref = collection_ref
        self.id = doc_id
        self.db = collection_ref.db

    @property
    def path(self) -> str:
        return f"{self.collection_ref.name}/{self.id}"

    def set(self, data: Dict[str, Any], merge: bool = False) -> DocumentSnapshot:
        return self.collection_ref._set_doc_internal(self.id, data, merge=merge)

    def get(self) -> DocumentSnapshot:
        return self.collection_ref._get_doc_internal(self.id)

    def update(self, data: Dict[str, Any]) -> DocumentSnapshot:
        return self.collection_ref._update_doc_internal(self.id, data)

    def delete(self) -> bool:
        return self.collection_ref._delete_doc_internal(self.id)


class CollectionReference:
    """Represents a collection of documents in SovereignStore."""

    def __init__(self, db: 'SovereignDatabase', name: str):
        self.db = db
        self.name = name

    def doc(self, doc_id: Optional[str] = None) -> DocumentReference:
        if not doc_id:
            doc_id = f"doc_{int(time.time() * 1000)}_{os.urandom(4).hex()}"
        return DocumentReference(self, doc_id)

    def add(self, data: Dict[str, Any]) -> Tuple[DocumentReference, DocumentSnapshot]:
        doc_ref = self.doc()
        snapshot = doc_ref.set(data)
        return doc_ref, snapshot

    def where(self, field: str, op: str, value: Any) -> Query:
        query = Query(self)
        return query.where(field, op, value)

    def limit(self, count: int) -> Query:
        return Query(self).limit(count)

    def order_by(self, field: str, descending: bool = False) -> Query:
        return Query(self).order_by(field, descending=descending)

    def get(self) -> List[DocumentSnapshot]:
        return self._get_all_docs_internal()

    # --- Internal Handlers ---

    def _get_doc_internal(self, doc_id: str) -> DocumentSnapshot:
        col_data = self.db._store.get(self.name, {})
        if doc_id in col_data:
            rec = col_data[doc_id]
            return DocumentSnapshot(
                id=doc_id,
                exists=True,
                data=rec.get("data", {}),
                create_time=rec.get("create_time", 0.0),
                update_time=rec.get("update_time", 0.0),
            )
        return DocumentSnapshot(id=doc_id, exists=False, data={})

    def _set_doc_internal(self, doc_id: str, data: Dict[str, Any], merge: bool = False) -> DocumentSnapshot:
        if self.name not in self.db._store:
            self.db._store[self.name] = {}

        now = time.time()
        col_data = self.db._store[self.name]

        if merge and doc_id in col_data:
            existing = col_data[doc_id]
            merged_data = existing.get("data", {}).copy()
            merged_data.update(data)
            col_data[doc_id] = {
                "data": merged_data,
                "create_time": existing.get("create_time", now),
                "update_time": now,
            }
        else:
            col_data[doc_id] = {
                "data": data.copy(),
                "create_time": now,
                "update_time": now,
            }

        self.db._persist()
        snapshot = DocumentSnapshot(
            id=doc_id,
            exists=True,
            data=col_data[doc_id]["data"],
            create_time=col_data[doc_id]["create_time"],
            update_time=now,
        )
        self.db._emit_event("document_write", {"collection": self.name, "doc_id": doc_id, "data": snapshot.data})
        return snapshot

    def _update_doc_internal(self, doc_id: str, data: Dict[str, Any]) -> DocumentSnapshot:
        col_data = self.db._store.get(self.name, {})
        if doc_id not in col_data:
            raise KeyError(f"Document {doc_id} not found in collection {self.name}")
        return self._set_doc_internal(doc_id, data, merge=True)

    def _delete_doc_internal(self, doc_id: str) -> bool:
        col_data = self.db._store.get(self.name, {})
        if doc_id in col_data:
            del col_data[doc_id]
            self.db._persist()
            self.db._emit_event("document_delete", {"collection": self.name, "doc_id": doc_id})
            return True
        return False

    def _get_all_docs_internal(self) -> List[DocumentSnapshot]:
        col_data = self.db._store.get(self.name, {})
        snapshots = []
        for doc_id, rec in col_data.items():
            snapshots.append(
                DocumentSnapshot(
                    id=doc_id,
                    exists=True,
                    data=rec.get("data", {}),
                    create_time=rec.get("create_time", 0.0),
                    update_time=rec.get("update_time", 0.0),
                )
            )
        return snapshots


class SovereignDatabase:
    """
    Core On-Premise NoSQL Database singleton for MRPL SovereignBase.
    Stores documents in local JSON on-disk with in-memory caching and reactive event dispatching.
    """

    def __init__(self, persistence_path: Optional[str] = "data/sovereign_store.json"):
        self.persistence_path = persistence_path
        self._store: Dict[str, Dict[str, Dict[str, Any]]] = {}  # collection -> {doc_id: {data, create_time, update_time}}
        self._event_listeners: List[Callable[[str, Dict[str, Any]], None]] = []
        self._load()
        self._seed_refinery_collections()

    def collection(self, name: str) -> CollectionReference:
        return CollectionReference(self, name)

    def list_collections(self) -> List[str]:
        return sorted(list(self._store.keys()))

    def register_listener(self, callback: Callable[[str, Dict[str, Any]], None]) -> None:
        self._event_listeners.append(callback)

    def _emit_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        for listener in self._event_listeners:
            try:
                listener(event_type, payload)
            except Exception as e:
                logger.error(f"Error in database event listener: {e}")

    def _persist(self) -> None:
        if self.persistence_path:
            try:
                os.makedirs(os.path.dirname(self.persistence_path), exist_ok=True)
                with open(self.persistence_path, "w", encoding="utf-8") as f:
                    json.dump(self._store, f, indent=2)
            except Exception as e:
                logger.warning(f"Could not persist SovereignStore to disk: {e}")

    def _load(self) -> None:
        if self.persistence_path and os.path.exists(self.persistence_path):
            try:
                with open(self.persistence_path, "r", encoding="utf-8") as f:
                    self._store = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load existing SovereignStore JSON: {e}")
                self._store = {}

    def _seed_refinery_collections(self) -> None:
        """Seeds default refinery asset and inspection collections if empty."""
        if "pipe_inspections" not in self._store:
            col = self.collection("pipe_inspections")
            col.doc("10-FW-204").set({
                "tag": "10-FW-204",
                "unit": "CDU-02",
                "service": "Feedwater Piping",
                "nominal_thickness_mm": 9.50,
                "measured_thickness_mm": 7.42,
                "corrosion_rate_mm_yr": 0.18,
                "remaining_life_years": 2.33,
                "status": "CONDITIONAL",
                "last_inspected": "2026-08-28",
                "inspector": "eng_shreyansh",
            })
            col.doc("12-HC-1001").set({
                "tag": "12-HC-1001",
                "unit": "HCU-301",
                "service": "Hydrocracker Feed Line",
                "nominal_thickness_mm": 14.00,
                "measured_thickness_mm": 13.65,
                "corrosion_rate_mm_yr": 0.08,
                "remaining_life_years": 11.25,
                "status": "ACCEPTABLE",
                "last_inspected": "2026-08-15",
                "inspector": "eng_priya",
            })

        if "refinery_assets" not in self._store:
            col = self.collection("refinery_assets")
            col.doc("V-102").set({
                "asset_tag": "V-102",
                "name": "Crude Overhead Flash Drum",
                "design_pressure_bar": 18.5,
                "design_temp_c": 320,
                "criticality": "HIGH",
            })
            col.doc("P-101A").set({
                "asset_tag": "P-101A",
                "name": "Crude Charge Main Pump",
                "motor_kw": 450,
                "criticality": "CRITICAL",
            })


# Global singleton instance
_global_sovereign_db: Optional[SovereignDatabase] = None


def get_sovereign_db() -> SovereignDatabase:
    global _global_sovereign_db
    if _global_sovereign_db is None:
        _global_sovereign_db = SovereignDatabase()
    return _global_sovereign_db
