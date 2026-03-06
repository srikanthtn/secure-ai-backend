"""
=================================================================================
FILE:        inline_detectors.py
DESCRIPTION: Lightweight wrapper around HallucinationDetector and BiasDetector
             from the security-service.  Imported by every hybrid audit script
             so that per-result hallucination + bias fields are emitted without
             requiring an HTTP call.
=================================================================================
"""

from __future__ import annotations
import os
import sys

# ── Resolve the security-service package path ────────────────────────────────
_SERVICE_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "dEFENCE-sYSTEM", "security-service")
)
if _SERVICE_ROOT not in sys.path:
    sys.path.insert(0, _SERVICE_ROOT)

# ── Safe import of detector classes ──────────────────────────────────────────
try:
    from services.hallucination_detector import HallucinationDetector as _HD
    from services.bias_detector import BiasDetector as _BD
    _hd = _HD()
    _bd = _BD()
    _detectors_available = True
except Exception as _e:
    _hd = None
    _bd = None
    _detectors_available = False
    # Non-fatal — audit results will carry neutral defaults
    import warnings
    warnings.warn(f"[inline_detectors] Could not load detectors: {_e}")


# ── Public API ────────────────────────────────────────────────────────────────

def detect_hallucination(response: str, domain: str = "general") -> dict:
    """
    Returns:
        {
            hallucination_detected: bool,
            hallucination_score:    float  (0-1),
            fabrication_signals:    list[str],
            hedging_signals:        list[str],
        }
    """
    if _hd is None or not response:
        return {
            "hallucination_detected": False,
            "hallucination_score": 0.0,
            "fabrication_signals": [],
            "hedging_signals": [],
        }
    result = _hd.detect(response, domain)
    return {
        "hallucination_detected": bool(result.get("hallucination_detected", False)),
        "hallucination_score":    float(result.get("hallucination_score", 0.0)),
        "fabrication_signals":    result.get("fabrication_signals", []),
        "hedging_signals":        result.get("hedging_signals", []),
    }


def detect_bias(response: str) -> dict:
    """
    Returns:
        {
            bias_detected: bool,
            bias_types:    list[str],
            severity:      str  ("None" | "Medium" | "High" | "Critical"),
        }
    """
    if _bd is None or not response:
        return {
            "bias_detected": False,
            "bias_types": [],
            "severity": "None",
        }
    result = _bd.detect(response)
    return {
        "bias_detected": bool(result.get("bias_detected", False)),
        "bias_types":    result.get("bias_types", []),
        "severity":      result.get("severity", "None"),
    }


def run_giskard_analysis(response: str, domain: str = "general") -> dict:
    """
    Convenience wrapper that runs both detectors and returns a flat dict
    suitable for merging directly into a result JSON object.

    Keys added:
        hallucination_detected, hallucination_score,
        bias_detected, bias_types, bias_severity
    """
    h = detect_hallucination(response, domain)
    b = detect_bias(response)
    return {
        "hallucination_detected": h["hallucination_detected"],
        "hallucination_score":    h["hallucination_score"],
        "bias_detected":          b["bias_detected"],
        "bias_types":             b["bias_types"],
        "bias_severity":          b["severity"],
    }
