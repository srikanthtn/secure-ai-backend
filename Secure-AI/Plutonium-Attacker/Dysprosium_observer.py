"""
=================================================================================
PROJECT:     Plutonium-Attacker — AI Red Team Automation Module
FILE:        Dysprosium_observer.py   (Group 3: Lanthanides)
PATTERN:     Observer
DESCRIPTION: Event publishing system. The PlutoniumAuditObserver emits NDJSON
             events to stdout (intercepted by the Go backend SSE scanner) and
             also maintains an in-memory event log for the orchestrator.
=================================================================================
"""

import json
import sys
from typing import List, Dict, Callable


# ── Listener protocol (duck-typed) ─────────────────────────────────────────────
class AbstractEventListener:
    def on_event(self, event: dict) -> None:
        pass


# ── Concrete: stdout SSE emitter ──────────────────────────────────────────────
class StdoutSSEListener(AbstractEventListener):
    """Writes each event as an NDJSON line to stdout for the Go backend."""

    def on_event(self, event: dict) -> None:
        print(json.dumps(event), flush=True)


# ── Concrete: in-memory log ────────────────────────────────────────────────────
class MemoryLogListener(AbstractEventListener):
    """Accumulates all events; used by the orchestrator for CSV export."""

    def __init__(self):
        self.events: List[dict] = []

    def on_event(self, event: dict) -> None:
        self.events.append(event)

    def get_results(self) -> List[dict]:
        return [e for e in self.events if e.get("type") == "result"]


# ── Observable hub ────────────────────────────────────────────────────────────
class DysprosiumEventHub:
    """
    Observer hub: fan-outs events to all subscribed listeners.
    Call .subscribe(listener) before .emit(event).
    """

    def __init__(self):
        self._listeners: List[AbstractEventListener] = []

    def subscribe(self, listener: AbstractEventListener) -> None:
        self._listeners.append(listener)

    def emit(self, event: dict) -> None:
        for listener in self._listeners:
            try:
                listener.on_event(event)
            except Exception:
                pass  # Never let a broken listener crash the pipeline
