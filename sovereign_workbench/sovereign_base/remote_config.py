"""
SovereignConfig: On-Premise Dynamic Parameter & Feature Flag Registry (Firebase Remote Config Clone).
Allows real-time tuning of refinery thresholds, safety rules, and feature flags with zero service restarts.
"""

import json
import os
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from sovereign_workbench.common.logger import get_logger

logger = get_logger("sovereign_config")


class ConfigParameter(BaseModel):
    key: str
    value: Any
    value_type: str = "string"  # "string", "number", "boolean", "json"
    description: str = ""
    updated_at: float = Field(default_factory=time.time)
    updated_by: str = "system"


class SovereignConfig:
    """
    Central parameter and feature flag management service.
    """

    def __init__(self, persistence_path: Optional[str] = "data/remote_config.json"):
        self.persistence_path = persistence_path
        self._parameters: Dict[str, ConfigParameter] = {}
        self._load()
        self._seed_default_configs()

    def get_parameter(self, key: str, default: Any = None) -> Any:
        param = self._parameters.get(key)
        return param.value if param else default

    def set_parameter(self, key: str, value: Any, description: str = "", updated_by: str = "admin") -> ConfigParameter:
        val_type = "string"
        if isinstance(value, bool):
            val_type = "boolean"
        elif isinstance(value, (int, float)):
            val_type = "number"
        elif isinstance(value, (dict, list)):
            val_type = "json"

        param = ConfigParameter(
            key=key,
            value=value,
            value_type=val_type,
            description=description or self._parameters.get(key, ConfigParameter(key=key, value=value)).description,
            updated_at=time.time(),
            updated_by=updated_by,
        )
        self._parameters[key] = param
        self._persist()
        logger.info(f"Updated SovereignConfig '{key}' = {value} ({val_type}) by {updated_by}.")
        return param

    def get_all_parameters(self) -> Dict[str, ConfigParameter]:
        return self._parameters.copy()

    def delete_parameter(self, key: str) -> bool:
        if key in self._parameters:
            del self._parameters[key]
            self._persist()
            logger.info(f"Deleted SovereignConfig '{key}'.")
            return True
        return False

    def _persist(self) -> None:
        if self.persistence_path:
            try:
                os.makedirs(os.path.dirname(self.persistence_path), exist_ok=True)
                raw = {k: v.model_dump() for k, v in self._parameters.items()}
                with open(self.persistence_path, "w", encoding="utf-8") as f:
                    json.dump(raw, f, indent=2)
            except Exception as e:
                logger.warning(f"Failed to persist SovereignConfig: {e}")

    def _load(self) -> None:
        if self.persistence_path and os.path.exists(self.persistence_path):
            try:
                with open(self.persistence_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._parameters = {k: ConfigParameter(**v) for k, v in data.items()}
            except Exception as e:
                logger.warning(f"Failed to load SovereignConfig: {e}")
                self._parameters = {}

    def _seed_default_configs(self) -> None:
        defaults = {
            "min_wall_thickness_threshold_mm": (7.0, "number", "Critical shutdown wall thickness threshold for refinery piping"),
            "strict_oisd_118_layout_validation": (True, "boolean", "Mandate automated inter-unit separation checks per OISD-118"),
            "auto_repair_ast_sandbox_errors": (True, "boolean", "Enable bounded single-pass automated code repair in sandbox"),
            "max_rag_token_budget": (4096, "number", "Upper token limit for dynamic context pruning and RAG grounding"),
            "refinery_turnaround_mode": (False, "boolean", "System-wide turnaround emergency mode flag"),
        }

        for k, (v, t, desc) in defaults.items():
            if k not in self._parameters:
                self._parameters[k] = ConfigParameter(
                    key=k,
                    value=v,
                    value_type=t,
                    description=desc,
                    updated_at=time.time(),
                    updated_by="system",
                )


# Global singleton instance
_global_sovereign_config: Optional[SovereignConfig] = None


def get_sovereign_config() -> SovereignConfig:
    global _global_sovereign_config
    if _global_sovereign_config is None:
        _global_sovereign_config = SovereignConfig()
    return _global_sovereign_config
