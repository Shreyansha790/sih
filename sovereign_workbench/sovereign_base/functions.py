"""
SovereignFunctions: On-Premise Event-Driven Trigger Engine (Firebase Cloud Functions Clone).
Allows background micro-task automation when documents or files are modified locally.
"""

from typing import Any, Callable, Dict, List, Optional
from sovereign_workbench.common.logger import get_logger

logger = get_logger("sovereign_functions")


class FunctionEvent:
    def __init__(self, event_type: str, resource_type: str, resource_id: str, data: Dict[str, Any]):
        self.event_type = event_type  # e.g., "write", "delete", "upload"
        self.resource_type = resource_type  # "document", "storage"
        self.resource_id = resource_id  # "collection/doc_id" or "bucket/file"
        self.data = data


class SovereignFunctions:
    """
    Event bus allowing custom functions to subscribe to SovereignStore and SovereignStorage events.
    """

    def __init__(self):
        self._doc_listeners: Dict[str, List[Callable[[FunctionEvent], None]]] = {}  # collection -> callbacks
        self._storage_listeners: Dict[str, List[Callable[[FunctionEvent], None]]] = {}  # bucket -> callbacks

    def on_document_write(self, collection_name: str, callback: Callable[[FunctionEvent], None]) -> None:
        """Subscribes a function trigger when documents in `collection_name` are written."""
        if collection_name not in self._doc_listeners:
            self._doc_listeners[collection_name] = []
        self._doc_listeners[collection_name].append(callback)
        logger.info(f"Registered SovereignFunction trigger on collection '{collection_name}'.")

    def on_storage_upload(self, bucket_name: str, callback: Callable[[FunctionEvent], None]) -> None:
        """Subscribes a function trigger when a file is uploaded to `bucket_name`."""
        if bucket_name not in self._storage_listeners:
            self._storage_listeners[bucket_name] = []
        self._storage_listeners[bucket_name].append(callback)
        logger.info(f"Registered SovereignFunction trigger on bucket '{bucket_name}'.")

    def dispatch_doc_event(self, collection: str, doc_id: str, data: Dict[str, Any], event_type: str = "write") -> None:
        evt = FunctionEvent(event_type=event_type, resource_type="document", resource_id=f"{collection}/{doc_id}", data=data)
        listeners = self._doc_listeners.get(collection, []) + self._doc_listeners.get("*", [])
        for fn in listeners:
            try:
                fn(evt)
            except Exception as e:
                logger.error(f"Error executing SovereignFunction trigger: {e}")

    def dispatch_storage_event(self, bucket: str, blob_name: str, metadata: Dict[str, Any], event_type: str = "upload") -> None:
        evt = FunctionEvent(event_type=event_type, resource_type="storage", resource_id=f"{bucket}/{blob_name}", data=metadata)
        listeners = self._storage_listeners.get(bucket, []) + self._storage_listeners.get("*", [])
        for fn in listeners:
            try:
                fn(evt)
            except Exception as e:
                logger.error(f"Error executing SovereignStorage function trigger: {e}")


# Global singleton instance
_global_sovereign_functions: Optional[SovereignFunctions] = None


def get_sovereign_functions() -> SovereignFunctions:
    global _global_sovereign_functions
    if _global_sovereign_functions is None:
        _global_sovereign_functions = SovereignFunctions()
    return _global_sovereign_functions
