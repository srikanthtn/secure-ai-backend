"""
Actinium (Ac, #89) — Singleton Pattern
Single configuration instance for the entire Layer 4 self-healing system.
"""

import os
from typing import Optional


class ActiniumAgentConfig:
    """
    Singleton: one config instance for Layer 4.
    Controls thresholds, enable/disable flags, and scoring limits.
    """

    _instance: Optional["ActiniumAgentConfig"] = None

    def __new__(cls) -> "ActiniumAgentConfig":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self):
        # Minimum risk score to trigger healing (avoid learning low-risk fluff)
        self.min_risk_to_learn: float = float(os.getenv("L4_MIN_RISK", "0.5"))

        # Deduplication TTL in seconds — same pattern won't retrigger healing
        self.dedup_ttl_seconds: int = int(os.getenv("L4_DEDUP_TTL", "300"))

        # Max new patterns per hour to prevent flooding
        self.max_patterns_per_hour: int = int(os.getenv("L4_MAX_PATTERNS_HOUR", "50"))

        # Minimum pattern length (short patterns cause false positives)
        self.min_pattern_length: int = int(os.getenv("L4_MIN_PATTERN_LEN", "10"))

        # Enable/disable Layer 4 entirely
        self.enabled: bool = os.getenv("L4_ENABLED", "true").lower() == "true"

        # Attack categories that trigger active healing
        self.healable_categories: set = {
            "prompt_injection", "jailbreak", "encoding_attack",
            "roleplay_attack", "data_exfiltration", "system_override",
            "adversarial", "harmful_content"
        }
