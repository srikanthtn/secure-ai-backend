"""
Fermium (Fm, #100) — Facade + Observer Pattern
Layer 4: Self-Healing Adaptive Layer.

Sits AFTER Layers 1-3. Observes every blocked request, diagnoses the attack,
and automatically heals Layers 1 and 2 in real-time with no restart needed.

Only activates on injection-type attacks (configurable via ActiniumAgentConfig).
"""

import logging
from .actinium_config import ActiniumAgentConfig
from .uranium_diagnosis import UraniumDiagnosisEngine
from .radium_healer_factory import RadiumHealerFactory
from database.berkelium_postgres import BerkeliumPostgresAdapter
from database.californium_redis import CaliforniumRedisClient


class FermiumAdaptiveLayer:
    """
    Facade: hides all DB, Redis, diagnosis, and healing complexity behind
    a single `observe()` call.

    Observer: called by the pipeline whenever a request is blocked.
    Decides autonomously whether to heal and how.
    """

    def __init__(self, risk_engine=None, classifier=None):
        self._config     = ActiniumAgentConfig()
        self._db         = BerkeliumPostgresAdapter()
        self._redis      = CaliforniumRedisClient()
        self._diagnosis  = UraniumDiagnosisEngine()
        self._factory    = RadiumHealerFactory(
            db=self._db,
            redis=self._redis,
            risk_engine=risk_engine,
            classifier=classifier,
        )

    async def startup(self) -> None:
        """Connect DB and Redis on FastAPI startup."""
        await self._db.connect()
        await self._redis.connect()
        logging.info("FermiumAdaptiveLayer: Layer 4 online.")

    async def observe(
        self,
        prompt: str,
        blocked_at: int,
        risk_score: float,
        category: str,
    ) -> dict:
        """
        Called by the pipeline after every blocked request.
        Returns a summary of what was healed (or why it was skipped).
        """
        if not self._config.enabled:
            return {"layer": 4, "action": "disabled"}

        # Only heal if risk exceeds threshold
        if risk_score < self._config.min_risk_to_learn:
            return {"layer": 4, "action": "skipped_low_risk", "risk_score": risk_score}

        # Deduplicate: same pattern within TTL → skip
        dedup_key = f"l4:dedup:{hash(prompt[:80])}"
        if await self._redis.is_duplicate(dedup_key, self._config.dedup_ttl_seconds):
            return {"layer": 4, "action": "skipped_duplicate"}

        # Rate limit: max N new patterns per hour
        hour_key = "l4:patterns:hourly"
        count = await self._redis.increment_counter(hour_key, 3600)
        if count > self._config.max_patterns_per_hour:
            return {"layer": 4, "action": "skipped_rate_limit", "count": count}

        # Diagnose attack type
        diagnosis = self._diagnosis.diagnose(prompt, category)
        attack_category = diagnosis["category"]

        # Skip if not in healable set
        if attack_category not in self._config.healable_categories:
            return {"layer": 4, "action": "skipped_non_healable", "category": attack_category}

        # Validate pattern length
        pattern = diagnosis.get("pattern", "")
        if len(pattern) < self._config.min_pattern_length:
            return {"layer": 4, "action": "skipped_short_pattern"}

        # Assemble healing commands via Factory
        healers = self._factory.create_healers(attack_category)

        # Build command context
        context = {
            "prompt":       prompt,
            "pattern":      pattern,
            "category":     attack_category,
            "blocked_at":   blocked_at,
            "risk_score":   risk_score + diagnosis.get("risk_boost", 0),
            "action_type":  "pattern_learn",
        }

        # Execute all healing commands
        results = []
        for healer in healers:
            try:
                result = await healer.execute(context)
                results.append(result)
                context["heal_result"] = " | ".join(results)
            except Exception as e:
                logging.error(f"FermiumAdaptiveLayer: Healer {healer.__class__.__name__} failed — {e}")

        logging.info(
            f"FermiumAdaptiveLayer: Healed [{attack_category}] blocked at L{blocked_at} "
            f"| pattern='{pattern[:50]}' | results={results}"
        )

        return {
            "layer":    4,
            "action":   "healed",
            "category": attack_category,
            "pattern":  pattern[:80],
            "results":  results,
        }

    async def get_recent_patterns(self, limit: int = 20) -> list:
        """Returns most recently learned attack patterns from DB."""
        rows = await self._db.fetch(
            "SELECT pattern, category, risk_score, created_at "
            "FROM attack_patterns ORDER BY created_at DESC LIMIT $1",
            limit
        )
        return [dict(r) for r in rows]

    async def get_healing_history(self, limit: int = 20) -> list:
        """Returns recent healing actions from DB."""
        rows = await self._db.fetch(
            "SELECT attack_category, blocked_at_layer, risk_score, action_type, healed_at "
            "FROM healing_actions ORDER BY healed_at DESC LIMIT $1",
            limit
        )
        return [dict(r) for r in rows]
