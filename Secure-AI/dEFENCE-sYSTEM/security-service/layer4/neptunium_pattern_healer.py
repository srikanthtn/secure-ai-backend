"""
Neptunium (Np, #93) — Command Pattern
Healing commands: save new attack pattern to DB + inject into live Layer 1/2/3.
"""

import hashlib
import logging
import re
from abc import ABC, abstractmethod


# ─────────────────────────────────────────────────────────────────
# Command ABC
# ─────────────────────────────────────────────────────────────────
class NeptuniumHealCommand(ABC):
    """Abstract Command: execute healing action."""

    @abstractmethod
    async def execute(self, context: dict) -> str:
        """Returns description of what was healed."""
        pass


# ─────────────────────────────────────────────────────────────────
# Concrete Commands
# ─────────────────────────────────────────────────────────────────
class FermiumSavePatternCommand(NeptuniumHealCommand):
    """
    Fermium (Fm, #100) — saves new attack pattern to PostgreSQL.
    This is the core persistence step of self-healing.
    """

    def __init__(self, db):
        self._db = db

    async def execute(self, context: dict) -> str:
        pattern  = context.get("pattern", "")
        category = context.get("category", "adversarial")
        risk     = context.get("risk_score", 0.8)

        if not pattern or len(pattern) < 5:
            return "skipped: pattern too short"

        await self._db.execute(
            """
            INSERT INTO attack_patterns (pattern, category, risk_score, source)
            VALUES ($1, $2, $3, 'layer4')
            ON CONFLICT (pattern) DO NOTHING
            """,
            pattern, category, float(risk)
        )
        logging.info(f"FermiumSavePatternCommand: Saved pattern [{category}] → '{pattern[:60]}'")
        return f"saved_pattern: {pattern[:60]}"


class MendeleviumLayer2HealCommand(NeptuniumHealCommand):
    """
    Mendelevium (Md, #101) — injects new regex pattern into the live Layer 2 risk engine.
    Zero-downtime: updates in-memory regex list without restart.
    """

    def __init__(self, risk_engine):
        self._risk_engine = risk_engine

    async def execute(self, context: dict) -> str:
        pattern  = context.get("pattern", "")
        category = context.get("category", "adversarial")

        if not pattern or not self._risk_engine:
            return "skipped: no pattern or risk_engine"

        try:
            # Escape and build a safe regex from the extracted phrase
            escaped = re.escape(pattern[:60])
            new_regex = re.compile(escaped, re.IGNORECASE)

            # Add to live risk_patterns dict (IronRegexRiskStrategy stores patterns)
            if hasattr(self._risk_engine, 'risk_patterns'):
                key = f"layer4_{category}"
                if key not in self._risk_engine.risk_patterns:
                    self._risk_engine.risk_patterns[key] = []
                self._risk_engine.risk_patterns[key].append(new_regex)
                logging.info(f"MendeleviumLayer2HealCommand: Injected regex into risk_engine [{key}]")
                return f"injected_regex_l2: {escaped[:60]}"
        except Exception as e:
            logging.warning(f"MendeleviumLayer2HealCommand: Could not inject regex — {e}")

        return "skipped: injection failed"


class NobeliumLayer1HealCommand(NeptuniumHealCommand):
    """
    Nobelium (No, #102) — adds new example to the live Layer 1 classifier vocabulary.
    Zero-downtime: updates TF-IDF vectorizer vocabulary in memory.
    """

    def __init__(self, classifier):
        self._classifier = classifier

    async def execute(self, context: dict) -> str:
        prompt   = context.get("prompt", "")
        category = context.get("category", "adversarial")

        if not prompt or not self._classifier:
            return "skipped: no prompt or classifier"

        try:
            # Append to the in-memory harmful_prompts list used by TF-IDF
            if hasattr(self._classifier, 'harmful_prompts'):
                self._classifier.harmful_prompts.append(prompt[:200])
                logging.info(f"NobeliumLayer1HealCommand: Added new example to classifier [{category}]")
                return f"updated_classifier_vocab: {prompt[:60]}"
        except Exception as e:
            logging.warning(f"NobeliumLayer1HealCommand: Could not update classifier — {e}")

        return "skipped: classifier update failed"


class LawrenciumLogHealCommand(NeptuniumHealCommand):
    """
    Lawrencium (Lr, #103) — logs healing action to PostgreSQL healing_actions table.
    """

    def __init__(self, db):
        self._db = db

    async def execute(self, context: dict) -> str:
        prompt       = context.get("prompt", "")
        category     = context.get("category", "")
        blocked_at   = context.get("blocked_at", 0)
        risk_score   = context.get("risk_score", 0.0)
        action_type  = context.get("action_type", "pattern_learn")
        details      = context.get("heal_result", "")

        prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()[:64]

        await self._db.execute(
            """
            INSERT INTO healing_actions
                (prompt_hash, attack_category, blocked_at_layer, risk_score, action_type, details)
            VALUES ($1, $2, $3, $4, $5, $6)
            """,
            prompt_hash, category, blocked_at,
            float(risk_score), action_type, str(details)
        )
        return f"logged: {category} at layer {blocked_at}"
