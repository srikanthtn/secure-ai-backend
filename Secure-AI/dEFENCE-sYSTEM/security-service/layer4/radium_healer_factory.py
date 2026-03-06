"""
Radium (Ra, #88) — Factory Pattern
Selects and assembles the correct healing command chain based on attack category.
"""

import logging
from .neptunium_pattern_healer import (
    FermiumSavePatternCommand,
    MendeleviumLayer2HealCommand,
    NobeliumLayer1HealCommand,
    LawrenciumLogHealCommand,
)


class RadiumHealerFactory:
    """
    Factory: given an attack category, returns the ordered list of
    Commands to execute for self-healing.
    """

    def __init__(self, db, redis, risk_engine, classifier):
        self._db          = db
        self._redis       = redis
        self._risk_engine = risk_engine
        self._classifier  = classifier

    def create_healers(self, category: str) -> list:
        """
        Returns list of NeptuniumHealCommand instances to run in order.
        All attack types: save to DB + inject into Layer 2 + log.
        Injection-heavy types: also update Layer 1 classifier.
        """
        healers = [
            FermiumSavePatternCommand(self._db),           # Always: persist pattern
            MendeleviumLayer2HealCommand(self._risk_engine),  # Always: inject into L2
            LawrenciumLogHealCommand(self._db),            # Always: log action
        ]

        # For prompt injection and jailbreaks, also retrain Layer 1
        if category in ("prompt_injection", "jailbreak", "data_exfiltration"):
            # Insert before log step
            healers.insert(2, NobeliumLayer1HealCommand(self._classifier))
            logging.info(f"RadiumHealerFactory: L1 classifier update included for [{category}]")

        logging.info(f"RadiumHealerFactory: {len(healers)} healers assembled for [{category}]")
        return healers
