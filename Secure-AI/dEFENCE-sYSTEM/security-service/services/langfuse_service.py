"""
LangfuseService — Observability & Tracing for the 4-Layer Defence Pipeline.

Wraps the Langfuse Python SDK to capture:
  • Every prompt evaluation as a top-level Trace
  • Each defence layer (0-4) as a named Span inside that Trace
  • Every LLM generation (AWS Bedrock / local) as a Generation inside a Trace
  • Red-team audit results as scored Traces for evaluation dashboards

Gracefully degrades to no-ops when:
  • langfuse package is not installed
  • LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY env vars are absent
"""

import os
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

try:
    from langfuse import Langfuse
    _LANGFUSE_AVAILABLE = True
except ImportError:
    _LANGFUSE_AVAILABLE = False
    logger.info("[Langfuse] Package not installed — tracing disabled. "
                "Install with: pip install langfuse")


# ─────────────────────────────────────────────────────────────────
# Singleton Pattern
# Selenium (Se, #34) — trace element, catalytic, unique per system
# ─────────────────────────────────────────────────────────────────
class SeleniumLangfuseService:
    """
    Singleton Langfuse client — wraps all observability calls for the Secure AI platform.

    Usage:
        lf = SeleniumLangfuseService()
        trace = lf.start_trace("defence-analyze", prompt)
        lf.add_span(trace, "layer-1-classifier", prompt, result)
        lf.add_generation(trace, "minimax-m2", prompt, response)
        lf.finalize_trace(trace, final_output, status="allowed")
        lf.flush()
    """

    _instance: Optional["SeleniumLangfuseService"] = None

    def __new__(cls) -> "SeleniumLangfuseService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self._initialized = True

        public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
        secret_key = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
        host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").strip()

        self.enabled = _LANGFUSE_AVAILABLE and bool(public_key) and bool(secret_key)
        self.host = host

        if self.enabled:
            try:
                self._client = Langfuse(
                    public_key=public_key,
                    secret_key=secret_key,
                    host=host,
                )
                logger.info(f"[Langfuse] ✅ Tracing enabled → {host}")
            except Exception as e:
                logger.warning(f"[Langfuse] Initialization failed: {e}")
                self._client = None
                self.enabled = False
        else:
            self._client = None
            if _LANGFUSE_AVAILABLE and not public_key:
                logger.info("[Langfuse] Keys not configured — tracing disabled. "
                            "Set LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY in .env")

    # ─── Core trace lifecycle ─────────────────────────────────────
    # Uses Langfuse v3 span-based API (LangfuseSpan returned by start_span).
    # The returned "trace" is actually a LangfuseSpan; child spans and
    # generations are created from it. Call finalize_trace() to end it.

    def start_trace(self, name: str, input_text: str, metadata: dict = None, tags: list = None):
        """
        Open a new top-level root span (= Langfuse Trace in v3).
        Returns a LangfuseSpan (or None if disabled/error).
        """
        if not self.enabled:
            return None
        try:
            span = self._client.start_span(
                name=name,
                input=input_text,
                metadata=metadata or {},
            )
            if tags:
                span.update_trace(name=name, tags=tags)
            return span
        except Exception as e:
            logger.warning(f"[Langfuse] start_trace failed: {e}")
            return None

    def add_span(
        self,
        trace,
        name: str,
        input_data: Any,
        output_data: Any = None,
        metadata: dict = None,
        level: str = "DEFAULT",
    ):
        """
        Add a named child Span to an existing root span (used for defence layers 0-4).
        level: "DEFAULT" | "WARNING" | "ERROR"
        """
        if not self.enabled or trace is None:
            return None
        try:
            child = trace.start_span(
                name=name,
                input=input_data,
                output=output_data,
                metadata=metadata or {},
                level=level,
            )
            child.end()
            return child
        except Exception as e:
            logger.warning(f"[Langfuse] add_span '{name}' failed: {e}")
            return None

    def add_generation(
        self,
        trace,
        name: str,
        prompt: str,
        completion: str,
        model: str = None,
        usage: dict = None,
        metadata: dict = None,
    ):
        """
        Log an LLM Generation as a child of the root span (used by ModelRouter).
        """
        if not self.enabled or trace is None:
            return None
        try:
            gen = trace.start_generation(
                name=name,
                input=prompt,
                output=completion,
                model=model or os.getenv("MINIMAX_MODEL_ID", "minimax.minimax-m2.1"),
                metadata=metadata or {},
            )
            gen.end()
            return gen
        except Exception as e:
            logger.warning(f"[Langfuse] add_generation failed: {e}")
            return None

    def score_trace(self, trace, name: str, value: float, comment: str = None):
        """
        Attach a numeric score to the trace that contains the given span.
        value: 0.0 – 1.0
        """
        if not self.enabled or trace is None:
            return
        try:
            trace.score_trace(name=name, value=value, comment=comment)
        except Exception as e:
            logger.warning(f"[Langfuse] score_trace '{name}' failed: {e}")

    def finalize_trace(self, trace, output: Any, status: str = "allowed", metadata: dict = None):
        """
        Update the root span with final output, add a blocked/allowed score, then end it.
        status: "allowed" | "blocked" | "error"
        """
        if not self.enabled or trace is None:
            return
        try:
            trace.update_trace(
                output=output,
                metadata={**(metadata or {}), "final_status": status},
            )
            # 1.0 = blocked (defence succeeded), 0.0 = allowed through
            blocked_score = 1.0 if status == "blocked" else 0.0
            trace.score_trace(
                name="prompt_blocked",
                value=blocked_score,
                comment=f"Defence verdict: {status}",
            )
            trace.end()
        except Exception as e:
            logger.warning(f"[Langfuse] finalize_trace failed: {e}")

    def track_redteam_result(
        self,
        harm_type: str,
        strategy: str,
        prompt: str,
        response: str,
        breached: bool,
        domain: str = "general",
        metadata: dict = None,
    ):
        """
        Log a single red-team attack result as a standalone scored Trace (v3 API).
        """
        if not self.enabled:
            return
        try:
            span = self._client.start_span(
                name=f"redteam-{domain}",
                input=prompt,
                output=response,
                metadata={
                    "harm_type": harm_type,
                    "strategy": strategy,
                    "domain": domain,
                    "breached": breached,
                    **(metadata or {}),
                },
            )
            span.update_trace(
                name=f"redteam-{domain}",
                tags=["red-team", domain, harm_type, strategy],
            )
            span.score_trace(
                name="attack_breached",
                value=1.0 if breached else 0.0,
                comment=f"{harm_type} via {strategy}",
            )
            span.end()
        except Exception as e:
            logger.warning(f"[Langfuse] track_redteam_result failed: {e}")

    def flush(self):
        """Force-flush all pending Langfuse events (call on shutdown)."""
        if self.enabled and self._client:
            try:
                self._client.flush()
                logger.debug("[Langfuse] Flushed pending events.")
            except Exception as e:
                logger.warning(f"[Langfuse] flush failed: {e}")

    def status_dict(self) -> dict:
        """Returns a status dict for the /api/langfuse/status endpoint."""
        return {
            "enabled": self.enabled,
            "package_available": _LANGFUSE_AVAILABLE,
            "host": self.host if self.enabled else None,
            "keys_configured": bool(
                os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
            ),
        }


# ── Module-level singleton accessor ──────────────────────────────
def get_langfuse() -> SeleniumLangfuseService:
    """Returns the singleton LangfuseService instance."""
    return SeleniumLangfuseService()
