"""
SovereignBase: On-Premise Air-Gapped Backend-as-a-Service (BaaS) for MRPL Refinery.
Provides Firebase-equivalent capabilities with 100% local data sovereignty:
  - SovereignStore: NoSQL Document Database (Cloud Firestore clone)
  - SovereignStorage: Object Storage Buckets (Cloud Storage clone)
  - SovereignFunctions: Event-driven Triggers (Cloud Functions clone)
  - SovereignConfig: Dynamic Parameters & Feature Flags (Remote Config clone)
  - SovereignAuth: PBKDF2 Identity & Role Claims (Firebase Auth clone)
"""

from sovereign_workbench.sovereign_base.database import (
    SovereignDatabase,
    CollectionReference,
    DocumentReference,
    DocumentSnapshot,
    Query,
    get_sovereign_db,
)
from sovereign_workbench.sovereign_base.storage import (
    SovereignStorage,
    Bucket,
    BlobMetadata,
    get_sovereign_storage,
)
from sovereign_workbench.sovereign_base.functions import (
    SovereignFunctions,
    FunctionEvent,
    get_sovereign_functions,
)
from sovereign_workbench.sovereign_base.remote_config import (
    SovereignConfig,
    ConfigParameter,
    get_sovereign_config,
)

__all__ = [
    "SovereignDatabase",
    "CollectionReference",
    "DocumentReference",
    "DocumentSnapshot",
    "Query",
    "get_sovereign_db",
    "SovereignStorage",
    "Bucket",
    "BlobMetadata",
    "get_sovereign_storage",
    "SovereignFunctions",
    "FunctionEvent",
    "get_sovereign_functions",
    "SovereignConfig",
    "ConfigParameter",
    "get_sovereign_config",
]
