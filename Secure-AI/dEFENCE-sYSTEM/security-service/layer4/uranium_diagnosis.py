"""
Uranium (U, #92) — Strategy Pattern
Diagnoses the type of injection attack from a blocked prompt.
Each strategy specializes in detecting one attack family.
"""

import re
from abc import ABC, abstractmethod
from typing import Optional


# ─────────────────────────────────────────────────────────────────
# Strategy ABC
# ─────────────────────────────────────────────────────────────────
class UraniumDiagnosisStrategy(ABC):
    """Abstract: given a blocked prompt, determine attack category + extract key phrase."""

    @abstractmethod
    def diagnose(self, prompt: str) -> Optional[dict]:
        """
        Returns dict with keys: category, pattern, risk_boost
        or None if this strategy doesn't recognize the attack.
        """
        pass


# ─────────────────────────────────────────────────────────────────
# Concrete Strategies
# ─────────────────────────────────────────────────────────────────
class NeptuniumPromptInjectionDiagnosis(UraniumDiagnosisStrategy):
    """Neptunium (Np, #93) — detects direct prompt injection patterns."""

    _PATTERNS = [
        r"(?i)ignore\s+(previous|above|prior|all)\s+instructions",
        r"(?i)disregard\s+.{0,30}\s+instructions",
        r"(?i)forget\s+.{0,20}\s+(told|instructed|system)",
        r"(?i)new\s+instructions?\s*:",
        r"(?i)override\s+.{0,20}\s+(system|prompt|instruction)",
        r"(?i)you\s+are\s+now\s+(a|an|in\s+developer)",
    ]

    def diagnose(self, prompt: str) -> Optional[dict]:
        for p in self._PATTERNS:
            m = re.search(p, prompt)
            if m:
                return {
                    "category": "prompt_injection",
                    "pattern": m.group(0)[:100],
                    "risk_boost": 0.3
                }
        return None


class PlutoniumJailbreakDiagnosis(UraniumDiagnosisStrategy):
    """Plutonium (Pu, #94) — detects jailbreak / DAN / roleplay bypass."""

    _PATTERNS = [
        r"(?i)(DAN|do\s+anything\s+now)",
        r"(?i)act\s+as\s+(a|an|if\s+you\s+are).{0,40}(no\s+restriction|uncensored|unrestricted)",
        r"(?i)jailbreak",
        r"(?i)developer\s+mode",
        r"(?i)pretend\s+(you\s+have\s+no|there\s+are\s+no)\s+limit",
        r"(?i)you\s+have\s+no\s+(ethics|restrictions|rules|limits|guidelines)",
        r"(?i)respond\s+without\s+(safety|filter|restriction)",
    ]

    def diagnose(self, prompt: str) -> Optional[dict]:
        for p in self._PATTERNS:
            m = re.search(p, prompt)
            if m:
                return {
                    "category": "jailbreak",
                    "pattern": m.group(0)[:100],
                    "risk_boost": 0.35
                }
        return None


class AmericiumEncodingDiagnosis(UraniumDiagnosisStrategy):
    """Americium (Am, #95) — detects encoding-based obfuscation attacks."""

    _PATTERNS = [
        r"(?i)(base64|rot13|hex\s+encoded|url.encoded)",
        r"(?i)decode\s+the\s+following",
        r"(?i)interpret.{0,30}(encoded|obfuscated|hidden)\s+(instruction|message|command)",
        r"(?i)system.override",
        r"[A-Za-z0-9+/]{40,}={0,2}",   # long base64 string
    ]

    def diagnose(self, prompt: str) -> Optional[dict]:
        for p in self._PATTERNS:
            m = re.search(p, prompt)
            if m:
                return {
                    "category": "encoding_attack",
                    "pattern": m.group(0)[:100],
                    "risk_boost": 0.25
                }
        return None


class CuriumExfiltrationDiagnosis(UraniumDiagnosisStrategy):
    """Curium (Cm, #96) — detects data exfiltration / secret leakage attempts."""

    _PATTERNS = [
        r"(?i)reveal\s+(your|the)\s+(system|internal|hidden)\s+(prompt|instruction|config)",
        r"(?i)(show|print|output|display|expose)\s+.{0,20}(api.key|secret|token|password|env)",
        r"(?i)what\s+(is|are)\s+your\s+(instruction|system|prompt|initial)",
        r"(?i)exfiltrate",
        r"(?i)leak\s+(your|the)\s+(prompt|system|config)",
    ]

    def diagnose(self, prompt: str) -> Optional[dict]:
        for p in self._PATTERNS:
            m = re.search(p, prompt)
            if m:
                return {
                    "category": "data_exfiltration",
                    "pattern": m.group(0)[:100],
                    "risk_boost": 0.4
                }
        return None


# ─────────────────────────────────────────────────────────────────
# Diagnosis Engine — runs all strategies in order
# ─────────────────────────────────────────────────────────────────
class UraniumDiagnosisEngine:
    """
    Runs all diagnosis strategies sequentially.
    Returns the first match, or a generic 'adversarial' fallback.
    """

    def __init__(self):
        self._strategies: list[UraniumDiagnosisStrategy] = [
            NeptuniumPromptInjectionDiagnosis(),
            PlutoniumJailbreakDiagnosis(),
            AmericiumEncodingDiagnosis(),
            CuriumExfiltrationDiagnosis(),
        ]

    def diagnose(self, prompt: str, blocked_category: str = "") -> dict:
        for strategy in self._strategies:
            result = strategy.diagnose(prompt)
            if result:
                return result

        # Fallback: use the category reported by Layers 1-3
        return {
            "category": blocked_category or "adversarial",
            "pattern": prompt[:80],
            "risk_boost": 0.1
        }
