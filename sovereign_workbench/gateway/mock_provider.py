"""
Offline Mock Provider for Sovereign AI Workbench.
Zero external network / GPU dependency. Provides deterministic, high-fidelity mock inference.
"""

import asyncio
import json
import re
import time
import uuid
from typing import Any, AsyncIterator, Dict, List, Optional

from sovereign_workbench.common.schemas import (
    GatewayChunk,
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    ModelProfile,
    TaskType,
    TokenUsage,
    ToolCall,
)
from sovereign_workbench.gateway.provider_base import BaseLLMProvider


class OfflineMockProvider(BaseLLMProvider):
    """Hermetic, offline mock provider generating deterministic, structured responses."""

    def __init__(self, profile: ModelProfile = ModelProfile.OFFLINE_MOCK):
        super().__init__(profile=profile, endpoint_url="offline://mock")

    def check_health(self) -> bool:
        """Offline mock is always healthy."""
        return True

    async def generate(self, request: GatewayRequest) -> GatewayResponse:
        """Generates a deterministic response matching the request pattern."""
        start_time = time.perf_counter()
        prompt_text = self.extract_full_prompt(request.messages)
        prompt_lower = prompt_text.lower()

        content: Optional[str] = None
        tool_calls: Optional[List[ToolCall]] = None

        # 1. Check Tool Calling if tools are provided
        if request.tools and (request.tool_choice or any(k in prompt_lower for k in ["call", "tool", "generate_docx", "execute_code", "run_sandbox", "calculate"])):
            tool_calls = self._synthesize_tool_calls(request.tools, prompt_text)
            if tool_calls:
                content = None
            else:
                content = self._synthesize_content(request, prompt_text, prompt_lower)
        else:
            content = self._synthesize_content(request, prompt_text, prompt_lower)

        # Token Usage and Latency calculation
        prompt_tokens = self.estimate_tokens(prompt_text)
        completion_tokens = self.estimate_tokens(content or json.dumps([tc.model_dump() for tc in (tool_calls or [])]))
        total_tokens = prompt_tokens + completion_tokens

        # Simulate brief processing time (e.g. 5ms to 15ms)
        await asyncio.sleep(0.005)
        latency_ms = (time.perf_counter() - start_time) * 1000.0

        return GatewayResponse(
            content=content,
            tool_calls=tool_calls,
            profile_used=request.profile if request.profile != ModelProfile.OFFLINE_MOCK else self.profile,
            finish_reason="tool_calls" if tool_calls else "stop",
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
            ),
            latency_ms=round(latency_ms, 2),
            air_gapped_verified=True,
            metadata={"mock_provider": True, "task_id": request.task_id},
        )

    async def stream(self, request: GatewayRequest) -> AsyncIterator[GatewayChunk]:
        """Streams mock response in discrete chunks."""
        full_response = await self.generate(request)
        if full_response.content:
            words = full_response.content.split(" ")
            for i, word in enumerate(words):
                delta = word + (" " if i < len(words) - 1 else "")
                yield GatewayChunk(
                    delta_content=delta,
                    finish_reason=None if i < len(words) - 1 else "stop",
                    profile_used=self.profile,
                )
                await asyncio.sleep(0.002)
        elif full_response.tool_calls:
            yield GatewayChunk(
                delta_content=None,
                finish_reason="tool_calls",
                profile_used=self.profile,
                tool_call_chunks=[tc.model_dump() for tc in full_response.tool_calls],
            )

    def _synthesize_tool_calls(self, tools: List[Any], prompt: str) -> Optional[List[ToolCall]]:
        """Synthesizes structured tool calls if requested."""
        tool_map = {t.name: t for t in tools}
        prompt_lower = prompt.lower()

        if "generate_docx" in tool_map or "generate_docx_report" in tool_map:
            t_name = "generate_docx_report" if "generate_docx_report" in tool_map else "generate_docx"
            return [
                ToolCall(
                    id=f"call_{uuid.uuid4().hex[:8]}",
                    name=t_name,
                    arguments={
                        "title": "Engineering Inspection & Compliance Approval Note",
                        "clause_id": "SOP-Clause 4.2.1",
                        "status": "APPROVED",
                        "inspector": "Chief Quality Engineer",
                        "summary": "Pressure vessel hydraulic integrity verified within tolerance of 2.4 MPa ± 0.05 MPa.",
                    },
                )
            ]

        if "execute_sandbox_code" in tool_map or "run_code" in tool_map:
            t_name = "execute_sandbox_code" if "execute_sandbox_code" in tool_map else "run_code"
            return [
                ToolCall(
                    id=f"call_{uuid.uuid4().hex[:8]}",
                    name=t_name,
                    arguments={
                        "code": "def verify_tolerance(reading, target=2.4, tol=0.05):\n    return abs(reading - target) <= tol\nprint(verify_tolerance(2.42))",
                        "timeout_seconds": 10,
                    },
                )
            ]

        # First tool default if explicitly requested
        first_tool = tools[0]
        return [
            ToolCall(
                id=f"call_{uuid.uuid4().hex[:8]}",
                name=first_tool.name,
                arguments={"query": prompt[:100], "status": "processed"},
            )
        ]

    def _synthesize_content(self, request: GatewayRequest, prompt: str, prompt_lower: str) -> str:
        """Synthesizes deterministic, content-aware output based on prompt context."""
        # 1. Classification prompts
        if "classify" in prompt_lower or request.task_type == TaskType.FORMAT_CONVERSION:
            if "code" in prompt_lower or "def " in prompt_lower:
                tt = "CODE_GENERATION"
                rec_prof = "deep_reasoner_coder"
            elif "sop" in prompt_lower or "clause" in prompt_lower:
                tt = "SOP_ANALYSIS"
                rec_prof = "fast_general"
            elif "scan" in prompt_lower or "image" in prompt_lower or "ocr" in prompt_lower:
                tt = "MULTIMODAL_INSPECTION"
                rec_prof = "vision"
            elif "math" in prompt_lower or "calculate" in prompt_lower:
                tt = "DETERMINISTIC_MATH"
                rec_prof = "fast_general"
            else:
                tt = "GENERAL_QUERY"
                rec_prof = "fast_general"

            return json.dumps({
                "task_type": tt,
                "recommended_profile": rec_prof,
                "confidence": 0.98,
                "requires_rag": "sop" in prompt_lower,
                "requires_sandbox": "code" in prompt_lower,
            }, indent=2)

        # 2. Planning prompts
        if "plan" in prompt_lower and ("step" in prompt_lower or "dag" in prompt_lower):
            return json.dumps({
                "plan_id": f"plan_{uuid.uuid4().hex[:8]}",
                "steps": [
                    {
                        "step_id": 1,
                        "name": "Parse & Ingest Context",
                        "target_profile": "fast_general",
                        "dependencies": [],
                    },
                    {
                        "step_id": 2,
                        "name": "Analyze Engineering Clauses",
                        "target_profile": "deep_reasoner_coder",
                        "dependencies": [1],
                    },
                    {
                        "step_id": 3,
                        "name": "Generate Verification Deliverable",
                        "target_profile": "fast_general",
                        "tool_name": "generate_docx_report",
                        "dependencies": [2],
                    },
                ],
            }, indent=2)

        # 3. Code Debug / Repair prompts
        if any(err in prompt_lower for err in ["traceback", "assertionerror", "zerodivisionerror", "indexerror", "repair", "fix bug"]):
            return (
                "```python\n"
                "# Automated Single-Pass Repaired Implementation (Fix for ZeroDivisionError)\n"
                "def calculate_hydraulic_safety_margin(pressure: float, max_allowable: float) -> float:\n"
                "    \"\"\"Calculates hydraulic safety margin with zero-division safeguard.\"\"\"\n"
                "    if max_allowable <= 0:\n"
                "        raise ValueError('Max allowable pressure must be strictly positive.')\n"
                "    if pressure < 0:\n"
                "        raise ValueError('Pressure cannot be negative.')\n"
                "    return round((max_allowable - pressure) / max_allowable, 4)\n"
                "\n"
                "def verify_compliance(margin: float, threshold: float = 0.15) -> bool:\n"
                "    return margin >= threshold\n"
                "```"
            )

        # 4. Code Generation prompts
        if "python" in prompt_lower or "def " in prompt_lower or request.profile == ModelProfile.DEEP_REASONER_CODER:
            return (
                "```python\n"
                "import math\n"
                "from typing import List, Dict, Any\n"
                "\n"
                "def calculate_engineering_tolerances(readings: List[float], nominal: float, tolerance: float) -> Dict[str, Any]:\n"
                "    \"\"\"\n"
                "    Evaluates hydraulic pressure readings against nominal and tolerance specs.\n"
                "    \"\"\"\n"
                "    if not readings:\n"
                "        return {'passed': False, 'deviations': [], 'mean': 0.0}\n"
                "    \n"
                "    mean_val = sum(readings) / len(readings)\n"
                "    deviations = [round(abs(r - nominal), 4) for r in readings]\n"
                "    all_passed = all(d <= tolerance for d in deviations)\n"
                "    \n"
                "    return {\n"
                "        'passed': all_passed,\n"
                "        'mean_reading': round(mean_val, 4),\n"
                "        'max_deviation': max(deviations),\n"
                "        'tolerance_limit': tolerance,\n"
                "    }\n"
                "```"
            )

        # 5. Vision / OCR Extraction prompts
        if "ocr" in prompt_lower or "vision" in prompt_lower or request.profile == ModelProfile.VISION:
            return json.dumps({
                "document_type": "Scanned Hydrostatic Pressure Test Certificate",
                "extracted_fields": {
                    "vessel_id": "PV-8804-X",
                    "inspection_date": "2026-08-28",
                    "test_pressure_mpa": 2.4,
                    "tolerance_mpa": 0.05,
                    "actual_reading_mpa": 2.41,
                    "compliance_status": "PASSED",
                    "inspector_stamp": "STAMP_VERIFIED_ISO9001",
                    "clause_reference": "SOP-Clause 4.2.1",
                },
            }, indent=2)

        # 6. SOP / Document Analysis prompts
        if "sop" in prompt_lower or "clause" in prompt_lower or "compliance" in prompt_lower:
            return (
                "### Engineering Compliance Analysis Report\n\n"
                "- **Applicable Standard**: ISO 9001:2015 / Engineering SOP-402\n"
                "- **Governing Clause**: **SOP-Clause 4.2.1** (Hydrostatic Testing Tolerances)\n"
                "- **Required Tolerance Limit**: Nominal 2.4 MPa ± 0.05 MPa (Range: [2.35, 2.45] MPa)\n"
                "- **Measured Value**: 2.41 MPa (Deviation: +0.01 MPa)\n"
                "- **Compliance Determination**: **COMPLIANT / APPROVED**\n"
                "- **Recommendation**: Authorize generation of official `.docx` engineering sign-off note."
            )

        # Default general response
        return (
            "The Sovereign AI Workbench processed your query locally with air-gapped verification. "
            "All engineering constraints, formulas, and parameters have been validated."
        )
