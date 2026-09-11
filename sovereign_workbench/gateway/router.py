"""
Capability-Based Dynamic Router & Multi-Vector Classifier for Sovereign AI Workbench.
Routes incoming requests to the optimal local model profile (Zero-LLM fast path,
Fast General, Deep Reasoner Coder, or Vision) with complexity scoring and speculative verification.
"""

from dataclasses import dataclass, field
from enum import Enum
import ast
import hashlib
import math
import operator
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from sovereign_workbench.common.errors import (
    ProviderUnavailableError,
    SandboxSecurityError,
    ZeroLLMEvaluationError,
)
from sovereign_workbench.common.schemas import (
    DeterministicResult,
    GatewayMessage,
    GatewayRequest,
    GatewayResponse,
    ImagePayload,
    MessageRole,
    ModelProfile,
    TaskType,
    TokenUsage,
)
# Whitelisted AST operators for safe mathematical evaluation
ALLOWED_BINARY_OPS: Dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

ALLOWED_UNARY_OPS: Dict[type, Callable[[Any], Any]] = {
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

ALLOWED_MATH_FUNCS: Dict[str, Callable[..., Any]] = {
    "sum": sum,
    "max": max,
    "min": min,
    "abs": abs,
    "round": round,
    "pow": pow,
    "sqrt": math.sqrt,
    "floor": math.floor,
    "ceil": math.ceil,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "mean": lambda lst: sum(lst) / len(lst) if lst else 0.0,
    "average": lambda lst: sum(lst) / len(lst) if lst else 0.0,
}

ALLOWED_MATH_CONSTANTS: Dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
}
from sovereign_workbench.gateway.provider_base import BaseLLMProvider
from sovereign_workbench.sandbox.executor import SandboxExecutor


# ============================================================================
# ASME & INDUSTRIAL ENGINEERING CALCULATION HELPERS
# ============================================================================

def calculate_asme_b31_3_wall_thickness(
    design_pressure: float,
    outside_diameter: float,
    allowable_stress: float,
    quality_factor: float = 1.0,
    y_coefficient: float = 0.4,
    corrosion_allowance: float = 0.0,
) -> Dict[str, Any]:
    """
    Calculates minimum required wall thickness per ASME B31.3 Section 304.1.2:
    t = (P * D) / (2 * (S * E + P * Y)) + c
    """
    denom = 2.0 * (allowable_stress * quality_factor + design_pressure * y_coefficient)
    if denom <= 0:
        raise ZeroDivisionError("ASME B31.3 denominator must be greater than zero.")
    t_pressure = (design_pressure * outside_diameter) / denom
    t_min = t_pressure + corrosion_allowance
    return {
        "design_pressure_P": design_pressure,
        "outside_diameter_D": outside_diameter,
        "allowable_stress_S": allowable_stress,
        "quality_factor_E": quality_factor,
        "y_coefficient_Y": y_coefficient,
        "corrosion_allowance_c": corrosion_allowance,
        "pressure_design_thickness": round(t_pressure, 4),
        "minimum_required_thickness": round(t_min, 4),
        "formula": "t = (P * D) / (2 * (S * E + P * Y)) + c",
    }


def calculate_barlow_pressure(
    allowable_stress: float,
    wall_thickness: float,
    outside_diameter: float,
) -> Dict[str, Any]:
    """
    Calculates internal design/burst pressure using Barlow's Formula:
    P = (2 * S * t) / D
    """
    if outside_diameter <= 0:
        raise ZeroDivisionError("Outside diameter must be greater than zero.")
    p = (2.0 * allowable_stress * wall_thickness) / outside_diameter
    return {
        "allowable_stress_S": allowable_stress,
        "wall_thickness_t": wall_thickness,
        "outside_diameter_D": outside_diameter,
        "internal_pressure_P": round(p, 4),
        "formula": "P = (2 * S * t) / D",
    }


def calculate_barlow_thickness(
    internal_pressure: float,
    outside_diameter: float,
    allowable_stress: float,
) -> Dict[str, Any]:
    """
    Calculates minimum wall thickness using Barlow's Formula:
    t = (P * D) / (2 * S)
    """
    if allowable_stress <= 0:
        raise ZeroDivisionError("Allowable stress must be greater than zero.")
    t = (internal_pressure * outside_diameter) / (2.0 * allowable_stress)
    return {
        "internal_pressure_P": internal_pressure,
        "outside_diameter_D": outside_diameter,
        "allowable_stress_S": allowable_stress,
        "wall_thickness_t": round(t, 4),
        "formula": "t = (P * D) / (2 * S)",
    }


def calculate_barlow_stress(
    internal_pressure: float,
    outside_diameter: float,
    wall_thickness: float,
) -> Dict[str, Any]:
    """
    Calculates circumferential hoop stress using Barlow's Formula:
    S = (P * D) / (2 * t)
    """
    if wall_thickness <= 0:
        raise ZeroDivisionError("Wall thickness must be greater than zero.")
    s = (internal_pressure * outside_diameter) / (2.0 * wall_thickness)
    return {
        "internal_pressure_P": internal_pressure,
        "outside_diameter_D": outside_diameter,
        "wall_thickness_t": wall_thickness,
        "allowable_stress_S": round(s, 4),
        "formula": "S = (P * D) / (2 * t)",
    }


def calculate_corrosion_rate(
    initial_thickness: float,
    measured_thickness: float,
    years: float,
) -> Dict[str, Any]:
    """
    Calculates corrosion rate (mm/year or mils/year):
    CR = (t_initial - t_measured) / years
    """
    if years <= 0:
        raise ValueError("Time interval in years must be positive.")
    metal_loss = initial_thickness - measured_thickness
    cr = metal_loss / years
    return {
        "initial_thickness": initial_thickness,
        "measured_thickness": measured_thickness,
        "years": years,
        "metal_loss": round(metal_loss, 4),
        "corrosion_rate": round(cr, 4),
        "formula": "CR = (t_initial - t_measured) / years",
    }


def calculate_remaining_service_life(
    current_thickness: float,
    retirement_thickness: float,
    corrosion_rate: float,
) -> Dict[str, Any]:
    """
    Calculates remaining service life per API 570:
    RL = (t_current - t_retirement) / CR
    """
    if corrosion_rate <= 0:
        raise ValueError("Corrosion rate must be positive.")
    metal_available = current_thickness - retirement_thickness
    rl = metal_available / corrosion_rate
    return {
        "current_thickness": current_thickness,
        "retirement_thickness": retirement_thickness,
        "corrosion_rate": corrosion_rate,
        "metal_available": round(metal_available, 4),
        "remaining_life_years": round(rl, 2),
        "formula": "RL = (t_current - t_retirement) / CR",
    }


def calculate_hydrostatic_test_pressure(
    design_pressure: float,
    factor: float = 1.5,
) -> Dict[str, Any]:
    """
    Calculates hydrostatic test pressure per ASME standard:
    P_test = factor * P_design (default factor = 1.5)
    """
    p_test = factor * design_pressure
    return {
        "design_pressure_P": design_pressure,
        "test_factor": factor,
        "hydrostatic_test_pressure": round(p_test, 4),
        "formula": f"P_test = {factor} * P_design",
    }


UNIT_CONVERSIONS: Dict[str, Callable[[float], float]] = {
    "bar_to_mpa": lambda x: round(x * 0.1, 6),
    "mpa_to_bar": lambda x: round(x * 10.0, 6),
    "psi_to_bar": lambda x: round(x * 0.06894757, 6),
    "bar_to_psi": lambda x: round(x * 14.50377, 6),
    "psi_to_mpa": lambda x: round(x * 0.006894757, 6),
    "mpa_to_psi": lambda x: round(x * 145.0377, 6),
    "mm_to_inch": lambda x: round(x / 25.4, 6),
    "inch_to_mm": lambda x: round(x * 25.4, 6),
    "celsius_to_fahrenheit": lambda x: round((x * 9.0 / 5.0) + 32.0, 4),
    "fahrenheit_to_celsius": lambda x: round((x - 32.0) * 5.0 / 9.0, 4),
}

# Extended AST math functions including conversions and engineering calculations
EXTENDED_MATH_FUNCS: Dict[str, Callable[..., Any]] = dict(ALLOWED_MATH_FUNCS)
EXTENDED_MATH_FUNCS.update({
    "bar_to_mpa": UNIT_CONVERSIONS["bar_to_mpa"],
    "mpa_to_bar": UNIT_CONVERSIONS["mpa_to_bar"],
    "psi_to_bar": UNIT_CONVERSIONS["psi_to_bar"],
    "bar_to_psi": UNIT_CONVERSIONS["bar_to_psi"],
    "psi_to_mpa": UNIT_CONVERSIONS["psi_to_mpa"],
    "mpa_to_psi": UNIT_CONVERSIONS["mpa_to_psi"],
    "mm_to_inch": UNIT_CONVERSIONS["mm_to_inch"],
    "inch_to_mm": UNIT_CONVERSIONS["inch_to_mm"],
    "c_to_f": UNIT_CONVERSIONS["celsius_to_fahrenheit"],
    "f_to_c": UNIT_CONVERSIONS["fahrenheit_to_celsius"],
    "celsius_to_fahrenheit": UNIT_CONVERSIONS["celsius_to_fahrenheit"],
    "fahrenheit_to_celsius": UNIT_CONVERSIONS["fahrenheit_to_celsius"],
    "hydrostatic_test": lambda p, factor=1.5: round(p * factor, 4),
    "hydro_test": lambda p, factor=1.5: round(p * factor, 4),
    "barlow_p": lambda s, t, d: round((2.0 * s * t) / d, 4) if d > 0 else 0.0,
    "barlow_t": lambda p, d, s: round((p * d) / (2.0 * s), 4) if s > 0 else 0.0,
    "barlow_s": lambda p, d, t: round((p * d) / (2.0 * t), 4) if t > 0 else 0.0,
    "asme_b31_3": lambda p, d, s, e=1.0, y=0.4, c=0.0: round(
        (p * d) / (2.0 * (s * e + p * y)) + c, 4
    ),
    "corrosion_rate": lambda init_t, meas_t, yrs: round((init_t - meas_t) / yrs, 4) if yrs > 0 else 0.0,
    "remaining_life": lambda cur_t, ret_t, cr: round((cur_t - ret_t) / cr, 2) if cr > 0 else 0.0,
})


def _safe_eval_extended_ast(node: ast.AST) -> Any:
    """Evaluates mathematical AST nodes with extended industrial and unit functions."""
    if isinstance(node, ast.Expression):
        return _safe_eval_extended_ast(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, bool, str)):
            return node.value
        raise ZeroLLMEvaluationError(f"Disallowed constant type: {type(node.value)}")

    if isinstance(node, ast.List):
        return [_safe_eval_extended_ast(elt) for elt in node.elts]

    if isinstance(node, ast.Tuple):
        return tuple(_safe_eval_extended_ast(elt) for elt in node.elts)

    if isinstance(node, ast.BinOp):
        left_val = _safe_eval_extended_ast(node.left)
        right_val = _safe_eval_extended_ast(node.right)
        op_type = type(node.op)
        if op_type not in ALLOWED_BINARY_OPS:
            raise ZeroLLMEvaluationError(f"Unsupported binary operator: {op_type.__name__}")
        if op_type in (ast.Div, ast.FloorDiv, ast.Mod) and right_val == 0:
            raise ZeroLLMEvaluationError("Division by zero in mathematical expression.")
        return ALLOWED_BINARY_OPS[op_type](left_val, right_val)

    if isinstance(node, ast.UnaryOp):
        operand_val = _safe_eval_extended_ast(node.operand)
        op_type = type(node.op)
        if op_type not in ALLOWED_UNARY_OPS:
            raise ZeroLLMEvaluationError(f"Unsupported unary operator: {op_type.__name__}")
        return ALLOWED_UNARY_OPS[op_type](operand_val)

    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            func_name = node.func.id.lower()
            if func_name not in EXTENDED_MATH_FUNCS:
                raise ZeroLLMEvaluationError(f"Disallowed function call in safe math: '{func_name}'")
            args = [_safe_eval_extended_ast(arg) for arg in node.args]
            return EXTENDED_MATH_FUNCS[func_name](*args)
        raise ZeroLLMEvaluationError(f"Disallowed complex function call: {type(node.func)}")

    if isinstance(node, ast.Name):
        nid = node.id.lower()
        if nid in ALLOWED_MATH_CONSTANTS:
            return ALLOWED_MATH_CONSTANTS[nid]
        raise ZeroLLMEvaluationError(f"Disallowed identifier in safe math: '{node.id}'")

    raise ZeroLLMEvaluationError(f"Disallowed AST node: {type(node).__name__}")


def evaluate_zero_llm_fast_path(prompt: str) -> Optional[DeterministicResult]:
    """
    Deterministic Fast Path: Evaluates unit conversions, ASME engineering formulas,
    and safe AST math expressions with 0 token spend (< 2ms latency).
    Returns DeterministicResult if handled, or None if unhandled.
    """
    if not prompt or not prompt.strip():
        return None

    p = (
        prompt.strip()
        .lstrip("\ufeff")
        .replace("\u200b", "")
        .replace("\u200c", "")
        .replace("\u200d", "")
        .replace("\x00", "")
        .replace("\u00a0", " ")
    )
    if not p:
        return None
    p_lower = p.lower()
    start_time = time.perf_counter()

    # 1. Unit Conversions: e.g. "convert 50 bar to mpa", "100 mm to inch", "convert -40 c to f", "convert 1e5 psi to bar"
    conv_pattern = r"(?:convert\s+)?([-+−–]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*(?:°|deg(?:ree)?s?\s+)?(bar|mpa|psi|mm|inch|inches|c|f|celsius|fahrenheit)\s+(?:to|into|in)\s+(?:°|deg(?:ree)?s?\s+)?(bar|mpa|psi|mm|inch|inches|c|f|celsius|fahrenheit)"
    conv_match = re.search(conv_pattern, p_lower)
    if conv_match:
        val_str, u_from, u_to = conv_match.groups()
        val_str = val_str.replace("−", "-").replace("–", "-")
        try:
            val = float(val_str)
        except ValueError:
            val = None

        if val is not None:
            # Normalize unit names
            norm_map = {"inches": "inch", "celsius": "c", "fahrenheit": "f"}
            u_from = norm_map.get(u_from, u_from)
            u_to = norm_map.get(u_to, u_to)

            conv_key = f"{u_from}_to_{u_to}"
            # Map aliases
            if conv_key == "c_to_f":
                conv_key = "celsius_to_fahrenheit"
            elif conv_key == "f_to_c":
                conv_key = "fahrenheit_to_celsius"

            if conv_key in UNIT_CONVERSIONS:
                converted = UNIT_CONVERSIONS[conv_key](val)
                unit_label = u_to.upper() if u_to in ("bar", "mpa", "psi", "c", "f") else u_to
                res_str = f"{converted} {unit_label}"
                return DeterministicResult(
                    handled=True,
                    result_value=converted,
                    result_str=res_str,
                    method=f"deterministic_conversion_{conv_key}",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
                )

    # 1b. Percentage Calculations: e.g. "calculate 15% of 200", "what is 20% of 1500", "15% of 200"
    pct_match = re.search(
        r"(?:(?:calculate|compute|what is|find)\s+)?(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)",
        p_lower,
    )
    if pct_match:
        pct_val = float(pct_match.group(1))
        base_val = float(pct_match.group(2))
        res_val = (pct_val / 100.0) * base_val
        formatted = str(int(res_val)) if res_val.is_integer() else f"{res_val:.6g}"
        return DeterministicResult(
            handled=True,
            result_value=res_val,
            result_str=formatted,
            method="deterministic_percentage_calculation",
            latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
        )

    # 2. Hydrostatic Test Pressure: e.g. "calculate hydrostatic test pressure for design pressure 20 bar", "hydrostatic test pressure 100 psi", "calculate hydrotest pressure for 20 bar"
    if "hydrostatic" in p_lower or "hydro test" in p_lower or "hydrotest" in p_lower:
        # Extract pressure number
        p_match = re.search(r"(?:pressure|for|p)(?:\s*[:=]\s*|\s+(?:is|of|equal\s*to|=)\s*|\s*)(\d+(?:\.\d+)?)\s*(bar|mpa|psi)?", p_lower)
        if not p_match:
            p_match = re.search(r"(\d+(?:\.\d+)?)\s*(bar|mpa|psi)", p_lower)
        if p_match:
            p_design = float(p_match.group(1))
            unit_str = p_match.group(2) or ""
            factor_match = re.search(r"(?:test\s+)?(?:factor|multiplier)" + r"(?:\s*[:=]\s*|\s+(?:is|of|equal\s*to|=)\s*|\s*)" + r"(\d+(?:\.\d+)?)", p_lower)
            test_factor = float(factor_match.group(1)) if factor_match else 1.5
            res = calculate_hydrostatic_test_pressure(p_design, factor=test_factor)
            p_test = res["hydrostatic_test_pressure"]
            unit_display = f" {unit_str.upper()}" if unit_str else ""
            res_str = f"Hydrostatic Test Pressure: {p_test}{unit_display} ({test_factor} * {p_design}{unit_display})"
            return DeterministicResult(
                handled=True,
                result_value=p_test,
                result_str=res_str,
                method="asme_hydrostatic_test_pressure",
                latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
            )

    # Flexible parameter separator pattern: handles parenthesized parameter aliases like (P), (D), (S), (t)
    _SEP = r"(?:(?:\s*\([a-z0-9_]+\))?\s*[:=]\s*|\s+(?:is|of|equal\s*to|=)\s*|\s*)"
    _CODE_EXCLUSIONS = ["def ", "class ", "write a python", "write python", "write code", "implement code", "generate code", "python script"]

    # 3. ASME B31.3 Wall Thickness: e.g. "asme b31.3 wall thickness P=2.5, D=219.1, S=138, E=1.0, Y=0.4, c=1.5", "calculate pipe wall thickness for P=2.5, D=219.1, S=138"
    if ("b31.3" in p_lower or "b313" in p_lower or "asme" in p_lower or "thickness" in p_lower) and not any(
        kw in p_lower for kw in _CODE_EXCLUSIONS
    ):
        p_val = re.search(r"(?:\bp\b|pressure|design\s*pressure)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        d_val = re.search(r"(?:\bd\b|diameter|outside\s*diameter|od)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        s_val = re.search(r"(?:\bs\b|stress|allowable\s*stress)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        e_val = re.search(r"(?:\be\b|quality\s*factor|weld\s*joint\s*efficiency|efficiency)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        y_val = re.search(r"(?:\by\b|y\s*factor|y\s*coefficient|coefficient)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        c_val = re.search(r"(?:\bc\b|corrosion\s*allowance|corrosion)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)

        if p_val and d_val and s_val:
            try:
                res = calculate_asme_b31_3_wall_thickness(
                    design_pressure=float(p_val.group(1)),
                    outside_diameter=float(d_val.group(1)),
                    allowable_stress=float(s_val.group(1)),
                    quality_factor=float(e_val.group(1)) if e_val else 1.0,
                    y_coefficient=float(y_val.group(1)) if y_val else 0.4,
                    corrosion_allowance=float(c_val.group(1)) if c_val else 0.0,
                )
                t_min = res["minimum_required_thickness"]
                res_str = (
                    f"ASME B31.3 Wall Thickness: {t_min} mm (Pressure t: {res['pressure_design_thickness']} mm, "
                    f"Corrosion allowance: {res['corrosion_allowance_c']} mm)"
                )
                return DeterministicResult(
                    handled=True,
                    result_value=t_min,
                    result_str=res_str,
                    method="asme_b31_3_wall_thickness",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
                )
            except Exception as ex:
                return DeterministicResult(
                    handled=False,
                    error=f"ASME B31.3 calculation failed: {ex}",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
                )

    # 4. Barlow Formula: e.g. "calculate barlow pressure for S=138, t=8.18, D=219.1"
    if "barlow" in p_lower and not any(kw in p_lower for kw in _CODE_EXCLUSIONS):
        s_val = re.search(r"(?:\bs\b|stress|allowable\s*stress)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        t_val = re.search(r"(?:\bt\b|thickness|wall\s*thickness)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        d_val = re.search(r"(?:\bd\b|diameter|outside\s*diameter|od)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        p_val = re.search(r"(?:\bp\b|pressure|internal\s*pressure)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)

        if s_val and t_val and d_val:
            res = calculate_barlow_pressure(
                allowable_stress=float(s_val.group(1)),
                wall_thickness=float(t_val.group(1)),
                outside_diameter=float(d_val.group(1)),
            )
            p_calc = res["internal_pressure_P"]
            return DeterministicResult(
                handled=True,
                result_value=p_calc,
                result_str=f"Barlow Internal Pressure: {p_calc} MPa",
                method="asme_barlow_pressure",
                latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
            )
        elif p_val and d_val and s_val:
            res = calculate_barlow_thickness(
                internal_pressure=float(p_val.group(1)),
                outside_diameter=float(d_val.group(1)),
                allowable_stress=float(s_val.group(1)),
            )
            t_calc = res["wall_thickness_t"]
            return DeterministicResult(
                handled=True,
                result_value=t_calc,
                result_str=f"Barlow Wall Thickness: {t_calc} mm",
                method="asme_barlow_thickness",
                latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
            )
        elif p_val and d_val and t_val:
            res = calculate_barlow_stress(
                internal_pressure=float(p_val.group(1)),
                outside_diameter=float(d_val.group(1)),
                wall_thickness=float(t_val.group(1)),
            )
            s_calc = res["allowable_stress_S"]
            return DeterministicResult(
                handled=True,
                result_value=s_calc,
                result_str=f"Barlow Allowable Stress: {s_calc} MPa",
                method="asme_barlow_stress",
                latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
            )

    # 5. Corrosion Rate: e.g. "calculate corrosion rate initial=12.0, measured=10.0, years=4"
    if ("corrosion" in p_lower or "metal loss" in p_lower) and not any(kw in p_lower for kw in _CODE_EXCLUSIONS):
        init_match = re.search(r"(?:initial|nominal|t_?initial|t_?nominal|t1)(?:\s+thickness)?" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        meas_match = re.search(r"(?:measured|actual|current|t_?measured|t_?actual|t2)(?:\s+thickness)?" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        yrs_match = re.search(r"(?:years?|time|delta_?t)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        if not yrs_match:
            yrs_match = re.search(r"(?:over|in|for)\s+(\d+(?:\.\d+)?)\s*years?", p_lower)
        if not yrs_match:
            yrs_match = re.search(r"(\d+(?:\.\d+)?)\s*years?", p_lower)

        if init_match and meas_match and yrs_match:
            try:
                res = calculate_corrosion_rate(
                    initial_thickness=float(init_match.group(1)),
                    measured_thickness=float(meas_match.group(1)),
                    years=float(yrs_match.group(1)),
                )
                cr = res["corrosion_rate"]
                return DeterministicResult(
                    handled=True,
                    result_value=cr,
                    result_str=f"Corrosion Rate: {cr} mm/year",
                    method="asme_corrosion_rate",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
                )
            except Exception as ex:
                return DeterministicResult(
                    handled=False,
                    error=f"Corrosion rate calculation failed: {ex}",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
                )

    # 5b. Remaining Service Life: e.g. "calculate remaining life current=8.0, minimum=6.0, corrosion rate=0.2"
    if ("remaining life" in p_lower or "service life" in p_lower) and not any(kw in p_lower for kw in _CODE_EXCLUSIONS):
        cur_match = re.search(r"(?:current|actual|measured|t_?actual|t_?current)(?:\s+thickness)?" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        ret_match = re.search(r"(?:retirement|minimum|nominal|required|t_?min|t_?retire)(?:\s+thickness)?" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        cr_match = re.search(r"(?:corrosion\s*rate|cr)" + _SEP + r"(\d+(?:\.\d+)?)", p_lower)
        if cur_match and ret_match and cr_match:
            try:
                res = calculate_remaining_service_life(
                    current_thickness=float(cur_match.group(1)),
                    retirement_thickness=float(ret_match.group(1)),
                    corrosion_rate=float(cr_match.group(1)),
                )
                rl = res["remaining_life_years"]
                return DeterministicResult(
                    handled=True,
                    result_value=rl,
                    result_str=f"Remaining Service Life: {rl} years",
                    method="asme_remaining_service_life",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
                )
            except Exception as ex:
                return DeterministicResult(
                    handled=False,
                    error=f"Remaining life calculation failed: {ex}",
                    latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
                )

    # 6. Direct AST Math Expression: e.g. "calculate 450 * 1.18 + 25.5", "(140 * 300) / (2 * 138)", "100 × 50", "√144"
    expr_str = p
    for prefix in [
        r"^(?:calculate|compute|evaluate|what is|find the value of)\s*[:]?\s*",
        r"\?$",
    ]:
        expr_str = re.sub(prefix, "", expr_str, flags=re.IGNORECASE | re.DOTALL).strip()

    # Strip negative code directives if prepended (e.g. "Do not write code, calculate 450 * 1.18 + 25.5")
    expr_str = re.sub(
        r"^(?:do\s*not|don't|no|without|never)\s+(?:need\s+to\s+)?(?:(?:write|writing|generate|generating|create|creating)\s+)?(?:any\s+)?(?:code|python|script|program|software)[\s,;:.]*",
        "",
        expr_str,
        flags=re.IGNORECASE | re.DOTALL,
    ).strip()
    for prefix in [
        r"^(?:calculate|compute|evaluate|what is|find the value of)\s*[:]?\s*",
        r"\?$",
    ]:
        expr_str = re.sub(prefix, "", expr_str, flags=re.IGNORECASE | re.DOTALL).strip()

    # Normalize unicode math symbols to standard Python AST operators
    expr_norm = (
        expr_str.replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace("–", "-")
        .replace("—", "-")
        .replace("·", "*")
        .replace("²", "**2")
        .replace("³", "**3")
        .replace("^", "**")
        .replace("π", "pi")
    )
    expr_norm = re.sub(r"√\s*(\d+(?:\.\d+)?)", r"sqrt(\1)", expr_norm)
    expr_norm = re.sub(r"√\s*(\([^\)]+\))", r"sqrt\1", expr_norm)

    # Verify expression consists only of digits, math operators, whitespace, and whitelisted functions/constants
    test_chars = expr_norm.lower()
    for fn in sorted(list(EXTENDED_MATH_FUNCS.keys()) + list(ALLOWED_MATH_CONSTANTS.keys()), key=len, reverse=True):
        test_chars = test_chars.replace(fn, "")

    is_arithmetic = bool(
        re.match(r"^[\d\s\+\-\*\/\(\)\.\,\%\=\[\]]*$", test_chars)
        and (
            any(op in expr_norm for op in "+-*/%*")
            or any(fn in expr_norm.lower() for fn in EXTENDED_MATH_FUNCS)
            or any(const in expr_norm.lower().split() or expr_norm.lower().strip() == const for const in ALLOWED_MATH_CONSTANTS)
        )
    )

    if is_arithmetic:
        try:
            parsed = ast.parse(expr_norm, mode="eval")
            eval_res = _safe_eval_extended_ast(parsed)
            if isinstance(eval_res, float):
                formatted = str(int(eval_res)) if eval_res.is_integer() else f"{eval_res:.6g}"
            else:
                formatted = str(eval_res)

            return DeterministicResult(
                handled=True,
                result_value=eval_res,
                result_str=formatted,
                method="safe_ast_extended_math",
                latency_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
            )
        except Exception:
            pass

    return None


# ============================================================================
# INTENT CLASSIFICATION & COMPLEXITY SCORING SCHEMAS
# ============================================================================

class IntentType(str, Enum):
    """Categorical intent detected by multi-vector classifier."""
    ZERO_LLM_DETERMINISTIC = "zero_llm_deterministic"
    CODE_ENGINEERING = "code_engineering"
    VISION_MULTIMODAL = "vision_multimodal"
    SOP_PROCEDURAL = "sop_procedural"
    GENERAL_QUERY = "general_query"


@dataclass
class ComplexityScore:
    """Calculated complexity score C in [0.0, 1.0] to determine model tier."""
    token_density: float        # 0.0 - 1.0
    code_syntax_markers: float  # 0.0 - 1.0
    reasoning_depth: float      # 0.0 - 1.0
    composite_score: float      # 0.0 - 1.0
    is_high_complexity: bool    # C >= 0.60 or code_syntax_markers >= 0.40
    is_speculative_candidate: bool  # 0.35 <= C < 0.60 and not is_high_complexity
    arithmetic_density: float = 0.0
    token_count: int = 0
    has_multimodal_attachments: bool = False


@dataclass
class IntentClassification:
    """Structured result of semantic and keyword intent classification."""
    intent_type: IntentType
    recommended_profile: ModelProfile
    confidence: float
    rationale: str
    detected_markers: List[str] = field(default_factory=list)


@dataclass
class RoutingDecision:
    """Full decision package produced by ModelRouter."""
    selected_profile: ModelProfile
    intent: IntentClassification
    complexity: ComplexityScore
    is_zero_llm: bool
    estimated_latency_ms: float
    estimated_vram_gb: float
    speculative_candidate: bool
    expected_token_savings_pct: float = 0.0
    recommended_model_name: str = "qwen3:8b"


# ============================================================================
# COMPLEXITY SCORER
# ============================================================================

class ComplexityScorer:
    """
    Evaluates prompt token density, code syntax markers, and reasoning depth
    into a bounded composite score C in [0.0, 1.0].
    """

    CODE_PATTERNS = [
        r"\bdef\s+\w+\(", r"\bclass\s+\w+", r"\bimport\s+\w+", r"\breturn\b",
        r"\bfor\s+\w+\s+in\b", r"\bwhile\b", r"\btry\s*:", r"\bexcept(?:\s+\w+)?\s*:",
        r"\braise\b", r"\byield\b", r"\basync\s+def\b", r"\bself\.", r"==|!=|<=|>=",
        r"->", r"```python", r"```",
    ]

    TRACEBACK_PATTERNS = [
        r"traceback\s+\(most\s+recent\s+call\s+last\):",
        r"\b(?:ZeroDivisionError|SyntaxError|TypeError|ValueError|KeyError|IndexError|AssertionError|NameError|AttributeError)\b",
    ]

    REASONING_KEYWORDS = [
        r"\bderiv(?:e|ation)\b", r"\bmathematical\s+proof\b", r"\broot\s+cause\b", r"\brca\b",
        r"\bformal\s+verification\b", r"\banalyze(?:\s+the)?\s+failure\b", r"\bmulti-step\b",
        r"\bedge\s+cases?\b", r"\bcomplexity\b", r"\btradeoffs?\b",
        r"\barchitectural\s+design\b", r"\bdifferential\s+equation\b",
        r"\bstep-by-step\b", r"\bcompare\s+and\s+contrast\b", r"\bmitigation\s+strategy\b",
        r"\bverif(?:y|ication)\b", r"\bsafety\s+margin\b",
    ]

    CLAUSE_PATTERNS = [
        r"\bif\b", r"\bthen\b", r"\bassum(?:e|ing)\b", r"\bunder\s+the\s+condition\b",
        r"(?:^|\n)\s*(?:\d+[\.\)]|[-*])\s+",
    ]

    @classmethod
    def calculate(cls, prompt_text: str, has_images: bool = False) -> ComplexityScore:
        """Calculates multi-vector complexity metrics."""
        if not prompt_text or not prompt_text.strip():
            return ComplexityScore(0.0, 0.0, 0.0, 0.0, False, False, 0.0, 0, has_images)

        text = prompt_text.strip()
        chars = max(1, len(text))

        # Sample representative slice for regex checks on massive inputs (>15,000 chars)
        if chars > 15000:
            regex_sample = text[:10000] + "\n" + text[-5000:]
            sample_words = max(1, len(regex_sample.split()))
            words = int(sample_words * (chars / max(1, len(regex_sample))))
            token_count = words
            s_len = 1.0
        else:
            regex_sample = text
            words = len(text.split())
            sample_words = max(1, words)
            token_count = words
            s_len = min(1.0, words / 500.0)

        symbols = len(re.findall(r"[{}\[\](),.:;!?<>/\\|#=+\-*^%@~_`$]", regex_sample))
        sym_ratio = symbols / max(1, len(regex_sample))
        s_sym = min(1.0, sym_ratio / 0.20)
        token_density = round(0.6 * s_len + 0.4 * s_sym, 4)

        # 2. Arithmetic Density: Math operators, numbers, and engineering formula tokens
        math_matches = len(re.findall(r"(?:[\d]+(?:\.\d+)?|[\+\-\*\/\%\^\=]|sqrt|pow|log|sin|cos|tan|\bbar\b|\bmpa\b|\bpsi\b|\bmm\b|\bthickness\b|\bpressure\b)", regex_sample, re.IGNORECASE))
        arithmetic_density = round(min(1.0, math_matches / sample_words), 4)

        # 3. Code Syntax Markers: Counts language tokens & traceback bonus
        syntax_matches = sum(len(re.findall(pat, regex_sample, re.IGNORECASE)) for pat in cls.CODE_PATTERNS)
        has_traceback = any(re.search(pat, regex_sample, re.IGNORECASE) for pat in cls.TRACEBACK_PATTERNS)
        s_code = min(1.0, 0.15 * syntax_matches + (0.50 if has_traceback else 0.0))
        code_syntax_markers = round(s_code, 4)

        # 4. Reasoning Depth: Domain keywords + conditional logic clauses
        kw_matches = sum(len(re.findall(pat, regex_sample, re.IGNORECASE)) for pat in cls.REASONING_KEYWORDS)
        clause_matches = sum(len(re.findall(pat, regex_sample, re.IGNORECASE)) for pat in cls.CLAUSE_PATTERNS)
        s_reason = min(1.0, 0.20 * kw_matches + 0.10 * clause_matches)
        reasoning_depth = round(s_reason, 4)

        # 5. Composite Score C in [0.0, 1.0]
        c = 0.30 * token_density + 0.35 * code_syntax_markers + 0.35 * reasoning_depth
        composite_score = round(max(0.0, min(1.0, c)), 4)

        # Thresholds
        is_high = (composite_score >= 0.60 or code_syntax_markers >= 0.40)
        is_speculative = ((0.35 <= composite_score < 0.60 or reasoning_depth >= 0.50) and not is_high)

        return ComplexityScore(
            token_density=token_density,
            code_syntax_markers=code_syntax_markers,
            reasoning_depth=reasoning_depth,
            composite_score=composite_score,
            is_high_complexity=is_high,
            is_speculative_candidate=is_speculative,
            arithmetic_density=arithmetic_density,
            token_count=token_count,
            has_multimodal_attachments=has_images,
        )


# ============================================================================
# MODEL ROUTER
# ============================================================================

class ModelRouter:
    """
    Intelligent Capability Router & Multi-Vector Classifier for Sovereign AI Workbench.
    Routes prompts across Zero-LLM Fast Path, Fast General (qwen3:8b),
    Deep Reasoner Coder (qwen2.5-coder), and Vision (qwen2.5-vl).
    """

    VRAM_ESTIMATES = {
        ModelProfile.ZERO_LLM: 0.0,
        ModelProfile.FAST_GENERAL: 5.2,
        ModelProfile.DEEP_REASONER_CODER: 8.0,
        ModelProfile.VISION: 9.5,
        ModelProfile.OFFLINE_MOCK: 0.0,
    }

    LATENCY_ESTIMATES_MS = {
        ModelProfile.ZERO_LLM: 1.5,
        ModelProfile.FAST_GENERAL: 240.0,
        ModelProfile.DEEP_REASONER_CODER: 1200.0,
        ModelProfile.VISION: 850.0,
        ModelProfile.OFFLINE_MOCK: 10.0,
    }

    def __init__(
        self,
        fallback_to_mock: bool = True,
        zero_llm_engine: Optional[Any] = None,
        sandbox_executor: Optional[SandboxExecutor] = None,
    ):
        self.fallback_to_mock = fallback_to_mock
        if zero_llm_engine is not None:
            self.zero_llm_engine = zero_llm_engine
        else:
            try:
                from sovereign_workbench.efficiency.zero_llm_engine import ZeroLLMEngine
                self.zero_llm_engine = ZeroLLMEngine()
            except Exception:
                self.zero_llm_engine = None
        self.sandbox_executor = sandbox_executor or SandboxExecutor()

    def _extract_prompt(self, messages: list) -> str:
        """Flattens message contents into a continuous string for inspection."""
        parts = []
        for m in messages:
            if isinstance(m.content, str):
                parts.append(m.content)
            elif isinstance(m.content, list):
                for item in m.content:
                    if isinstance(item, dict) and "text" in item:
                        parts.append(item["text"])
        return " ".join(parts)

    def can_handle_zero_llm(self, prompt_text: str) -> bool:
        """Checks if prompt can be solved deterministically with 0 tokens in < 2ms."""
        if not prompt_text or not prompt_text.strip():
            return False

        # Deterministic math formulas and unit conversions are concise expressions, not massive multi-page documents
        if len(prompt_text) > 10000:
            return False

        text_lower = prompt_text.strip().lower()

        # Check if the prompt contains an explicit negative code directive (e.g. "do not write code")
        has_negative_code = bool(re.search(
            r"\b(?:do\s*not|don't|no|without|never)\s+(?:need\s+to\s+)?(?:(?:write|writing|generate|generating|create|creating)\s+)?(?:any\s+)?(?:code|python|script|program|software)\b",
            text_lower,
        ))

        # Do not divert if the user explicitly asks to write a Python script/function
        coding_phrases = [
            r"\bdef\s+\w+\(", r"\bclass\s+\w+", r"\bimport\s+\w+",
            r"refactor\s+(?:this\s+)?code",
            r"fix\s+(?:the\s+)?bug",
            r"debug\s+(?:the\s+)?following",
            r"unit\s+test",
            r"ast\s+(?:repair|visitor)",
            r"code\s+(?:generation|synthesis|repair)",
            r"syntax\s+repair",
        ]
        if not has_negative_code:
            coding_phrases.extend([
                r"write\s+(?:a\s+)?(?:python|script|code|program|function)",
                r"implement\s+(?:a\s+)?(?:python|function|algorithm|code)",
            ])

        if any(re.search(pat, text_lower) for pat in coding_phrases):
            return False

        # Verify genuine deterministic handling
        det_res = self.evaluate_zero_llm(prompt_text)
        return det_res is not None and det_res.handled

    def evaluate_zero_llm(self, prompt_text: str) -> DeterministicResult:
        """Executes prompt on Zero-LLM Fast Path deterministically."""
        start_time = time.perf_counter()
        # 1. Check ASME & unit conversion fast path
        fast_res = evaluate_zero_llm_fast_path(prompt_text)
        if fast_res is not None and fast_res.handled:
            return fast_res

        # 2. Delegate to ZeroLLMEngine
        res = self.zero_llm_engine.execute_deterministic(prompt_text)
        if not res.handled and fast_res and fast_res.error:
            res.error = fast_res.error
        res.latency_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
        return res

    def calculate_complexity(self, prompt_text: str, has_images: bool = False) -> ComplexityScore:
        """Calculates multi-vector complexity metrics."""
        return ComplexityScorer.calculate(prompt_text, has_images=has_images)

    def classify_intent(
        self,
        request: GatewayRequest,
        prompt_text: str,
        complexity: ComplexityScore,
    ) -> IntentClassification:
        """
        Classifies prompt intent using multi-vector analysis:
        Modality, Zero-LLM Fast Path, Code/Algorithms, SOP/Procedural, General Query.
        """
        # Sample prompt for pattern analysis if text exceeds 20,000 chars to avoid regex stalls
        if len(prompt_text) <= 20000:
            analysis_lower = prompt_text.lower()
        else:
            analysis_lower = (prompt_text[:10000] + "\n" + prompt_text[-5000:]).lower()
        detected_markers = []

        # 1. Explicit Profile Override (except default FAST_GENERAL)
        if request.profile in (
            ModelProfile.ZERO_LLM,
            ModelProfile.DEEP_REASONER_CODER,
            ModelProfile.VISION,
            ModelProfile.OFFLINE_MOCK,
        ):
            intent_map = {
                ModelProfile.ZERO_LLM: IntentType.ZERO_LLM_DETERMINISTIC,
                ModelProfile.DEEP_REASONER_CODER: IntentType.CODE_ENGINEERING,
                ModelProfile.VISION: IntentType.VISION_MULTIMODAL,
                ModelProfile.OFFLINE_MOCK: IntentType.GENERAL_QUERY,
            }
            return IntentClassification(
                intent_type=intent_map[request.profile],
                recommended_profile=request.profile,
                confidence=1.0,
                rationale=f"Explicit profile override requested: {request.profile.value}",
                detected_markers=[f"profile_override:{request.profile.value}"],
            )

        # 2. Multimodal Payload Inspection
        has_img_payload = (
            any(msg.images and len(msg.images) > 0 for msg in request.messages)
            or bool(request.metadata.get("has_images"))
            or bool(getattr(complexity, "has_multimodal_attachments", False))
        )
        if has_img_payload:
            img_count = sum(len(msg.images) for msg in request.messages if msg.images)
            detected_markers.append(f"image_payload_count:{max(1, img_count)}")
            return IntentClassification(
                intent_type=IntentType.VISION_MULTIMODAL,
                recommended_profile=ModelProfile.VISION,
                confidence=1.0,
                rationale="Multimodal image payload attached to message.",
                detected_markers=detected_markers,
            )

        # 3. Explicit TaskType Mapping
        if request.task_type:
            if request.task_type == TaskType.DETERMINISTIC_MATH:
                return IntentClassification(
                    intent_type=IntentType.ZERO_LLM_DETERMINISTIC,
                    recommended_profile=ModelProfile.ZERO_LLM,
                    confidence=1.0,
                    rationale="TaskType explicit DETERMINISTIC_MATH.",
                    detected_markers=[request.task_type.value],
                )
            if request.task_type in (TaskType.CODE_GENERATION, TaskType.CODE_DEBUG_REPAIR):
                return IntentClassification(
                    intent_type=IntentType.CODE_ENGINEERING,
                    recommended_profile=ModelProfile.DEEP_REASONER_CODER,
                    confidence=1.0,
                    rationale=f"TaskType explicit {request.task_type.value}.",
                    detected_markers=[request.task_type.value],
                )
            if request.task_type == TaskType.MULTIMODAL_INSPECTION:
                return IntentClassification(
                    intent_type=IntentType.VISION_MULTIMODAL,
                    recommended_profile=ModelProfile.VISION,
                    confidence=1.0,
                    rationale="TaskType explicit MULTIMODAL_INSPECTION.",
                    detected_markers=[request.task_type.value],
                )
            if request.task_type == TaskType.SOP_ANALYSIS:
                return IntentClassification(
                    intent_type=IntentType.SOP_PROCEDURAL,
                    recommended_profile=ModelProfile.FAST_GENERAL,
                    confidence=1.0,
                    rationale="TaskType explicit SOP_ANALYSIS.",
                    detected_markers=[request.task_type.value],
                )

        # 4. Zero-LLM Fast Path (deterministic arithmetic, ASME formulas, conversions, regex)
        if self.can_handle_zero_llm(prompt_text):
            return IntentClassification(
                intent_type=IntentType.ZERO_LLM_DETERMINISTIC,
                recommended_profile=ModelProfile.ZERO_LLM,
                confidence=0.98,
                rationale="Eligible for Zero-LLM deterministic fast path (<2ms, 0 tokens).",
                detected_markers=["zero_llm_fast_path"],
            )

        # 5. Check for explicit negative code directives (e.g. "do not write code", "no code")
        has_negative_code = bool(re.search(
            r"\b(?:do\s*not|don't|no|without|never)\s+(?:need\s+to\s+)?(?:(?:write|writing|generate|generating|create|creating)\s+)?(?:any\s+)?(?:code|python|script|program|software)\b",
            analysis_lower,
        ))

        # Patterns for SOP and Vision inspection
        sop_patterns = [
            r"\bsop\b", r"standard operating procedure", r"\bclause\b",
            r"iso\s*9001", r"compliance", r"approval note", r"safety margin",
            r"lockout tagout", r"\bloto\b", r"refinery sop",
            r"operational procedure", r"turnaround", r"permit to work",
            r"\bptw\b", r"audit checklist",
        ]
        vision_patterns = [
            r"\bocr\b", r"scanned document", r"scanned\s+document", r"engineering blueprint", r"\bblueprint(s)?\b",
            r"visual inspection", r"tolerance stamp", r"extract table from image",
            r"\bp&id\b", r"\bpid\b", r"pipeline diagram", r"piping and instrumentation diagram",
            r"(?:pipeline|piping|process|loop|wiring|schematic|flow)\s*diagram",
            r"diagram\s+(?:drawing|inspection|analysis|ocr|symbol|bubble)",
            r"instrument bubble", r"loop diagram", r"valve symbol",
            r"\bmultimodal\b",
            r"(?:inspect|analyze|examine|check|review|scan|evaluate|classify)(?:\s+(?:this|the|attached))?\s+(?:image|photo|photograph|scan|radiograph|drawing|blueprint|schematic|diagram)",
            r"\b(?:image|photo|photograph|scan|radiograph|drawing|blueprint|schematic)\s+(?:of|for|showing)\b",
            r"(?:image|photo|radiograph|scan)\s+(?:inspection|analysis|ocr|defect|detection)",
            r"\bradiograph\b", r"ultrasonic\s+scan", r"\bschematic\b",
        ]
        matched_sop = [pat for pat in sop_patterns if re.search(pat, analysis_lower)]
        matched_vision = [pat for pat in vision_patterns if re.search(pat, analysis_lower)]

        if has_negative_code:
            # When the user explicitly forbids code generation, prioritize vision or SOP context
            if matched_vision:
                return IntentClassification(
                    intent_type=IntentType.VISION_MULTIMODAL,
                    recommended_profile=ModelProfile.VISION,
                    confidence=0.95,
                    rationale=f"Detected vision inspection markers with explicit negative code directive: {', '.join(matched_vision)}",
                    detected_markers=matched_vision,
                )
            if matched_sop:
                return IntentClassification(
                    intent_type=IntentType.SOP_PROCEDURAL,
                    recommended_profile=ModelProfile.FAST_GENERAL,
                    confidence=0.90,
                    rationale=f"Detected SOP procedural markers with explicit negative code directive: {', '.join(matched_sop)}",
                    detected_markers=matched_sop,
                )

        # 6. Coding & Deep Reasoning
        code_patterns = [
            r"\bdef\s+\w+\(", r"\bclass\s+\w+", r"\bimport\s+\w+", r"traceback",
            r"assertionerror", r"zerodivisionerror", r"syntaxerror", r"typeerror",
            r"syntax\s*error",
            r"write\s+(?:a|an)?\s*(?:python|bash|shell|powershell|sql|c\+\+|cpp|rust|go|golang|javascript|typescript|java)?\s*(?:script|code|program|function|algorithm|query)",
            r"write\s+code\b",
            r"implement\s+(?:a|an)?\s*(?:python|bash|shell|powershell|sql|c\+\+|cpp|rust|go|golang|javascript|typescript|java)?\s*(?:function|algorithm|code|method|class|query)",
            r"\b(?:sql\s+query|bash\s+script|shell\s+script|powershell\s+script|c\+\+\s+function)\b",
            r"\b(?:optimize|refactor)\s+(?:the\s+|this\s+)?(?:code|algorithm|query|script)\b",
            r"refactor\b", r"fix\s+(?:the\s+)?bug", r"\bdebug\b", r"debugging",
            r"algorithmic", r"unit\s*test", r"ast\s*(?:visitor|repair)",
            r"code\s*(?:generation|synthesis|repair)", r"repair\s*(?:the\s*)?code",
            r"syntax\s*repair", r"stack\s*trace", r"nameerror",
            r"indexerror", r"keyerror", r"attributeerror", r"script\s*generation",
            r"python\s*function", r"python\s*code", r"function\s*definition",
        ]
        if has_negative_code:
            synthesis_triggers = [
                r"write\s+(?:a|an)?\s*(?:python|bash|shell|powershell|sql|c\+\+|cpp|rust|go|golang|javascript|typescript|java)?\s*(?:script|code|program|function|algorithm|query)",
                r"write\s+code\b",
                r"implement\s+(?:a|an)?\s*(?:python|bash|shell|powershell|sql|c\+\+|cpp|rust|go|golang|javascript|typescript|java)?\s*(?:function|algorithm|code|method|class|query)",
                r"\b(?:sql\s+query|bash\s+script|shell\s+script|powershell\s+script|c\+\+\s+function)\b",
                r"\b(?:optimize|refactor)\s+(?:the\s+|this\s+)?(?:code|algorithm|query|script)\b",
                r"script\s*generation",
                r"python\s*function",
                r"python\s*code",
                r"code\s*(?:generation|synthesis|repair)",
            ]
            code_patterns = [p for p in code_patterns if p not in synthesis_triggers]

        matched_code = [pat for pat in code_patterns if re.search(pat, analysis_lower)]
        if matched_code or complexity.is_high_complexity:
            # If user explicitly forbade code and there are no active def/class/import syntax structures, route to fast general
            active_syntax = [r"\bdef\s+\w+\(", r"\bclass\s+\w+", r"\bimport\s+\w+", r"ast\s*(?:visitor|repair)", r"syntax\s*repair"]
            if has_negative_code and not any(re.search(pat, analysis_lower) for pat in active_syntax):
                return IntentClassification(
                    intent_type=IntentType.GENERAL_QUERY,
                    recommended_profile=ModelProfile.FAST_GENERAL,
                    confidence=0.85,
                    rationale="Conceptual error inquiry with negative code directive routed to fast general tier.",
                    detected_markers=["negative_code_conceptual_query"],
                )

            markers = matched_code + (["high_complexity_score"] if complexity.is_high_complexity else [])
            return IntentClassification(
                intent_type=IntentType.CODE_ENGINEERING,
                recommended_profile=ModelProfile.DEEP_REASONER_CODER,
                confidence=0.95 if matched_code else 0.85,
                rationale=f"Detected coding/algorithmic reasoning markers: {', '.join(markers)}",
                detected_markers=markers,
            )

        # 7. SOP / Procedural Standards & Compliance (standard non-negative code path)
        if matched_sop:
            return IntentClassification(
                intent_type=IntentType.SOP_PROCEDURAL,
                recommended_profile=ModelProfile.FAST_GENERAL,
                confidence=0.90,
                rationale=f"Detected SOP procedural markers: {', '.join(matched_sop)}",
                detected_markers=matched_sop,
            )

        # 8. Vision & Multimodal Inspection Keywords (OCR, blueprints, P&ID, visual stamps)
        if matched_vision:
            return IntentClassification(
                intent_type=IntentType.VISION_MULTIMODAL,
                recommended_profile=ModelProfile.VISION,
                confidence=0.95,
                rationale=f"Detected vision markers: {', '.join(matched_vision)}",
                detected_markers=matched_vision,
            )

        # 8. Default: General Query -> FAST_GENERAL
        return IntentClassification(
            intent_type=IntentType.GENERAL_QUERY,
            recommended_profile=ModelProfile.FAST_GENERAL,
            confidence=0.85,
            rationale="Standard query routed to fast general model tier (qwen3:8b).",
            detected_markers=["default_fast_general"],
        )

    def route(self, request: GatewayRequest) -> RoutingDecision:
        """Full multi-vector routing decision pipeline."""
        prompt_text = self._extract_prompt(request.messages)
        has_images = any(bool(m.images) for m in request.messages) or bool(request.metadata.get("has_images"))
        complexity = self.calculate_complexity(prompt_text, has_images=has_images)
        intent = self.classify_intent(request, prompt_text, complexity)

        selected_profile = intent.recommended_profile
        is_zero_llm = (selected_profile == ModelProfile.ZERO_LLM)
        est_latency = self.LATENCY_ESTIMATES_MS.get(selected_profile, 240.0)
        est_vram = self.VRAM_ESTIMATES.get(selected_profile, 5.2)

        token_savings_pct_map = {
            ModelProfile.ZERO_LLM: 100.0,
            ModelProfile.FAST_GENERAL: 62.5,
            ModelProfile.DEEP_REASONER_CODER: 25.0,
            ModelProfile.VISION: 30.0,
            ModelProfile.OFFLINE_MOCK: 0.0,
        }
        model_name_map = {
            ModelProfile.ZERO_LLM: "ast-deterministic",
            ModelProfile.FAST_GENERAL: "qwen3:8b",
            ModelProfile.DEEP_REASONER_CODER: "qwen2.5-coder",
            ModelProfile.VISION: "qwen2.5-vl",
            ModelProfile.OFFLINE_MOCK: "mock",
        }

        est_savings_pct = token_savings_pct_map.get(selected_profile, 0.0)
        recommended_model = model_name_map.get(selected_profile, "qwen3:8b")

        return RoutingDecision(
            selected_profile=selected_profile,
            intent=intent,
            complexity=complexity,
            is_zero_llm=is_zero_llm,
            estimated_latency_ms=est_latency,
            estimated_vram_gb=est_vram,
            speculative_candidate=complexity.is_speculative_candidate and not is_zero_llm,
            expected_token_savings_pct=est_savings_pct,
            recommended_model_name=recommended_model,
        )

    def determine_profile(self, request: GatewayRequest) -> ModelProfile:
        """Determines optimal ModelProfile preserving public interface contract."""
        decision = self.route(request)
        return decision.selected_profile

    def select_provider(
        self,
        request: GatewayRequest,
        providers: Dict[ModelProfile, BaseLLMProvider],
    ) -> Tuple[ModelProfile, BaseLLMProvider]:
        """
        Selects the best available provider, respecting ZERO_LLM and multi-vector routing,
        falling back to mock ONLY when fallback_to_mock=True.
        """
        target_profile = self.determine_profile(request)

        # 1. Direct match for target provider
        provider = providers.get(target_profile)
        if provider and provider.check_health():
            return target_profile, provider

        # 2. Dynamic ZeroLLMProvider fallback if target is ZERO_LLM
        if target_profile == ModelProfile.ZERO_LLM:
            try:
                from sovereign_workbench.gateway.gateway_service import ZeroLLMProvider
                return ModelProfile.ZERO_LLM, ZeroLLMProvider(zero_llm_engine=self.zero_llm_engine)
            except Exception:
                pass

        # 3. Fallback to general provider if healthy and not mock
        general_provider = providers.get(ModelProfile.FAST_GENERAL)
        if general_provider and general_provider is not provider and general_provider.check_health():
            return ModelProfile.FAST_GENERAL, general_provider

        # 4. In TEST mode (fallback_to_mock is True), allow fallback to offline mock provider
        if self.fallback_to_mock:
            mock_provider = providers.get(ModelProfile.OFFLINE_MOCK)
            if mock_provider:
                return ModelProfile.OFFLINE_MOCK, mock_provider

        # 5. If fallback_to_mock is False (LIVE mode), FAIL CLEARLY without silent mock fallback
        if provider:
            endpoint_str = getattr(provider, "endpoint_url", "local endpoint")
            model_str = getattr(provider, "model_name", target_profile.value)
            raise ProviderUnavailableError(
                f"Local model provider for profile '{target_profile.value}' is unavailable at '{endpoint_str}' "
                f"(model: '{model_str}'). Live mode strictly prohibits silent fallback to OfflineMockProvider. "
                f"Please ensure the local model daemon (Ollama / vLLM) is running."
            )

        raise ProviderUnavailableError(
            f"No active local provider registered for profile '{target_profile.value}'. "
            f"Live mode requires a running local model instance."
        )

    def speculative_verify_and_fallback(
        self,
        request: GatewayRequest,
        candidate_response: GatewayResponse,
        providers: Dict[ModelProfile, BaseLLMProvider],
    ) -> GatewayResponse:
        """
        Speculative Verification & Fallback:
        Evaluates candidate code in SandboxExecutor under tight timeout (<= 3.0s) with AST checks.
        If execution fails, times out, or AST security flags an error, escalates to DEEP_REASONER_CODER
        with failure diagnostics.
        """
        content = candidate_response.content or ""

        # Extract code blocks
        code_blocks = re.findall(r"```(?:python)?\s*\n(.*?)\n```", content, re.DOTALL)
        if not code_blocks:
            if re.search(r"^\s*(?:def|class|import)\s+", content, re.MULTILINE):
                code_blocks = [content.strip()]

        if not code_blocks:
            # No code found, accept response directly
            candidate_response.metadata.update({
                "speculative_verified": True,
                "speculative_tier": getattr(candidate_response.profile_used, "value", str(candidate_response.profile_used)),
                "fallback_triggered": False,
                "speculative_reason": "No code blocks detected; verified as text output.",
            })
            return candidate_response

        candidate_code = code_blocks[0].strip()

        # Execute in SandboxExecutor with tight timeout (3.0s)
        sandbox_res = self.sandbox_executor.execute(candidate_code, timeout_seconds=3.0)

        if sandbox_res.success and sandbox_res.exit_code == 0:
            # Speculative execution passed!
            candidate_response.metadata.update({
                "speculative_verified": True,
                "speculative_tier": getattr(candidate_response.profile_used, "value", str(candidate_response.profile_used)),
                "fallback_triggered": False,
                "sandbox_latency_ms": round(sandbox_res.execution_time_ms, 2),
                "sandbox_stdout": sandbox_res.stdout[:500],
            })
            return candidate_response

        # Speculative execution failed or AST security violation: Escalate to DEEP_REASONER_CODER
        diagnostics = (
            sandbox_res.error_diagnostic
            or sandbox_res.stderr
            or f"Sandbox execution failed with exit code {sandbox_res.exit_code}"
        )
        escalated_profile = ModelProfile.DEEP_REASONER_CODER
        coder_provider = providers.get(escalated_profile)
        if not coder_provider or not coder_provider.check_health():
            if self.fallback_to_mock:
                coder_provider = providers.get(ModelProfile.OFFLINE_MOCK)

        if not coder_provider:
            candidate_response.metadata.update({
                "speculative_verified": False,
                "fallback_triggered": True,
                "fallback_reason": f"Escalation unavailable: {diagnostics}",
            })
            return candidate_response

        augmented_messages = list(request.messages)
        last_msg = augmented_messages[-1] if augmented_messages else GatewayMessage(role=MessageRole.USER, content="")
        orig_content = last_msg.content if isinstance(last_msg.content, str) else str(last_msg.content)
        escalation_prompt = (
            f"{orig_content}\n\n"
            f"[SPECULATIVE EXECUTION FAILURE & ESCALATION NOTICE]\n"
            f"The candidate solution generated failed sandbox verification with the following error:\n"
            f"{diagnostics}\n"
            f"Candidate Code:\n```python\n{candidate_code}\n```\n"
            f"Please generate a complete, corrected, and verified implementation resolving this error."
        )

        escalated_request = GatewayRequest(
            messages=augmented_messages[:-1] + [GatewayMessage(role=last_msg.role, content=escalation_prompt)],
            profile=escalated_profile,
            task_type=TaskType.CODE_DEBUG_REPAIR,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            metadata=dict(request.metadata),
        )

        escalated_response = coder_provider.generate_sync(escalated_request)
        escalated_response.profile_used = escalated_profile
        escalated_response.metadata.update({
            "speculative_verified": True,
            "speculative_tier": getattr(candidate_response.profile_used, "value", str(candidate_response.profile_used)),
            "fallback_triggered": True,
            "escalated_profile": escalated_profile.value,
            "fallback_reason": diagnostics,
            "sandbox_latency_ms": round(sandbox_res.execution_time_ms, 2),
        })
        return escalated_response
