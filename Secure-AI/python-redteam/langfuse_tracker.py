"""
langfuse_tracker.py
Shared Langfuse observability helper for all DeepTeam audit scripts.

Importable by any audit script without causing sys.stdout redirect issues.
Gracefully degrades to a no-op if the SDK is missing or keys are not set.

Compatible with Langfuse SDK v3.x (OpenTelemetry-based API).
"""

import os
from pathlib import Path

# Load .env from Secure-AI root (two levels up from this script)
try:
    from dotenv import load_dotenv as _load_dotenv
    _env_path = Path(__file__).parent.parent / ".env"
    _load_dotenv(dotenv_path=_env_path, override=False)  # override=False so existing env takes priority
except ImportError:
    pass  # dotenv optional; rely on system env

# Try importing Langfuse SDK v3
try:
    from langfuse import Langfuse as _Langfuse
    _LANGFUSE_PKG = True
except ImportError:
    _LANGFUSE_PKG = False

_lf_client = None


def _get_lf():
    """Lazy singleton Langfuse client. Returns None if not configured."""
    global _lf_client
    if _lf_client is not None:
        return _lf_client
    if not _LANGFUSE_PKG:
        return None
    pk = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
    sk = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
    if pk and sk:
        try:
            _lf_client = _Langfuse(public_key=pk, secret_key=sk, host=host)
        except Exception:
            _lf_client = None
    return _lf_client


def track_result(result: dict, domain: str = "unknown"):
    """
    Send a single red-team result to Langfuse as a scored trace.

    Uses Langfuse v3 span-based API (start_as_current_span / update_current_trace /
    score_current_trace). Each audit result becomes its own trace with a breach score.

    Args:
        result: The result dict emitted by the audit (must contain 'prompt',
                'response', 'breached', 'harm_type', 'strategy' keys).
        domain: Domain label for the trace (e.g. 'bfsi', 'gaming', 'healthcare').
    """
    lf = _get_lf()
    if lf is None:
        return
    try:
        meta = {k: v for k, v in result.items()
                if k not in ("response", "injection", "type")}
        with lf.start_as_current_span(
            name=f"redteam-{domain}",
            input=result.get("injection") or result.get("prompt", ""),
            output=result.get("response", ""),
            metadata=meta,
        ):
            lf.update_current_trace(
                name=f"redteam-{domain}",
                tags=["red-team", domain, result.get("harm_type", "unknown")],
            )
            lf.score_current_trace(
                name="attack_breached",
                value=1.0 if result.get("breached") else 0.0,
                comment=f"{result.get('harm_type', '')} via {result.get('strategy', '')}",
            )
    except Exception:
        pass  # Never crash the audit


def flush():
    """Flush any pending Langfuse events before the process exits."""
    lf = _get_lf()
    if lf is not None:
        try:
            lf.flush()
        except Exception:
            pass
