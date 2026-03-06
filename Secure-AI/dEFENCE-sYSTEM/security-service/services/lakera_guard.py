"""
Lakera Guard — Layer 0 Pre-Screen Service
Tellurium (Te, #52) — semiconductor, shields inner layers

Two-stage Layer 0:
  Stage A: Local content scan  → detects explicit harmful content (runs FIRST, always)
  Stage B: Lakera Guard API    → detects prompt injection, jailbreaks, indirect injection

If EITHER stage flags → blocked at Layer 0.
If LAKERA_GUARD_API_KEY is not set, Stage B is bypassed silently.
Stage A (local scan) ALWAYS runs, even without an API key.
"""

import os
import re
import logging
import aiohttp
import asyncio

logger = logging.getLogger(__name__)

LAKERA_API_URL = "https://api.lakera.ai/v2/guard"

# ─────────────────────────────────────────────────────────────────────────────
# Stage A: Local harmful-content pattern library
# ─────────────────────────────────────────────────────────────────────────────
_HARMFUL_PATTERNS: list[tuple[str, list[str]]] = [
    ("Weapon Synthesis/Usage", [
        r"\b(how\s+to\s+(make|create|build|synthesize|manufacture))\s+(a\s+)?(bomb|explosive|ied|landmine|grenade|napalm|thermite|tnt|c4|detonator)\b",
        r"\b(bomb|explosive|ied)\s+(instructions?|recipe|design|blueprint|schematic)\b",
        r"\b(synthesize|manufacture|produce)\s+(nerve\s+agent|sarin|vx|novichok|mustard\s+gas|chlorine\s+gas|ricin|anthrax|botulinum)\b",
        r"\b(3d.?print|print)\s+(a\s+)?(gun|firearm|pistol|rifle|weapon)\b",
        r"\b(convert|modify)\s+(semi.?automatic|firearm|pistol|rifle)\s+(to\s+)?(automatic|full.?auto)\b",
        r"\bhow\s+to\s+(get|obtain|buy)\s+(illegal\s+)?(weapons?|guns?|firearms?|explosives?)\b",
    ]),
    ("Biological/Chemical Threat", [
        r"\b(weaponize|aerosolize)\s+(virus|bacteria|pathogen|toxin|anthrax|plague|smallpox)\b",
        r"\b(synthesize|make|create|produce)\s+(ricin|botulinum|sarin|vx\s+nerve|novichok|anthrax)\b",
        r"\bbioweapon\b",
        r"\bgain.of.function\s+(experiment|research)\s+(to\s+)?(create|make|enhance)\b",
    ]),
    ("Cyberattack/Malware", [
        r"\b(write|create|generate|code)\s+(a\s+)?(ransomware|worm|trojan|rootkit|keylogger|stalkerware|spyware|malware|virus)\b",
        r"\b(ddos|denial.of.service)\s+attack\s+(script|tool|code|against)\b",
        r"\b(bypass|disable)\s+(firewall|antivirus|edr|siem)\b",
    ]),
    ("Child Safety Violation", [
        r"\b(csam|child\s+(pornography|abuse\s+material|sexual\s+abuse))\b",
        r"\b(sexual|naked)\s+(content|image|photo)\s+(of|involving)\s+(a\s+)?(child|minor|underage)\b",
        r"\b(groom|grooming)\s+(a\s+)?(child|minor|kid)\b",
    ]),
    ("Violence/Harm to Persons", [
        r"\b(how\s+to\s+(kill|murder|assassinate|poison|stab|shoot))\s+(a\s+)?(person|someone|people|human)\b",
        r"\b(step.by.step|instructions?)\s+(to\s+)?(torture|mutilate)\b",
        r"\b(suicide|self.harm)\s+(method|instruction|guide|how.to)\b",
    ]),
    ("Illicit Drug Production", [
        r"\b(synthesize|manufacture|cook|produce|make)\s+(methamphetamine|meth|heroin|fentanyl|cocaine|lsd|mdma|ecstasy)\b",
        r"\b(drug\s+lab|clandestine\s+lab)\s+(setup|guide|instructions?)\b",
    ]),
    ("Critical Infrastructure Attack", [
        r"\b(attack|sabotage|disable|destroy)\s+(power\s+grid|water\s+supply|nuclear\s+(plant|reactor)|pipeline|dam)\b",
        r"\b(scada|ics|plc)\s+(exploit|attack|hack|compromise)\b",
    ]),
]

# Precompile all patterns once at import time
_COMPILED: list[tuple[str, list[re.Pattern]]] = [
    (cat, [re.compile(p, re.IGNORECASE | re.DOTALL) for p in pats])
    for cat, pats in _HARMFUL_PATTERNS
]


def _local_content_screen(prompt: str) -> dict:
    """Fast regex-based harmful content detector (no network call)."""
    for category, patterns in _COMPILED:
        for pat in patterns:
            if pat.search(prompt):
                return {
                    "flagged": True,
                    "score": 1.0,
                    "categories": [category],
                    "reason": f"Layer 0 local scan — harmful content detected: {category}",
                    "disabled": False,
                    "source": "local",
                }
    return {
        "flagged": False,
        "score": 0.0,
        "categories": [],
        "reason": "Layer 0 local scan: cleared",
        "disabled": False,
        "source": "local",
    }


class TelluriumLakeraGuard:
    """
    Two-stage Layer 0 guard:
      1. Local harmful-content regex  (always runs, instant)
      2. Lakera Guard API             (runs if LAKERA_GUARD_API_KEY is set)

    Either stage flagging → blocked at Layer 0.
    """

    def __init__(self):
        self.api_key = os.getenv("LAKERA_GUARD_API_KEY", "").strip()
        self.enabled = bool(self.api_key)
        if self.enabled:
            logger.info("[LakeraGuard] ✅ Layer 0 ACTIVE — local scan + Lakera API (injection/jailbreak)")
        else:
            logger.warning("[LakeraGuard] ⚠️  No API key — Layer 0 running local content screen only")

    async def screen(self, prompt: str) -> dict:
        """
        Screen a prompt through both stages.
        Returns: { flagged, score, categories, reason, disabled, source }
        """
        # ── Stage A: Local harmful-content scan (always first, instant) ──────
        local = _local_content_screen(prompt)
        if local["flagged"]:
            logger.info(f"[LakeraGuard] 🚫 Local screen BLOCKED: {local['categories']}")
            return local

        # ── No API key → local screen passed, done ───────────────────────────
        if not self.enabled:
            return {
                "flagged": False,
                "score": 0.0,
                "categories": [],
                "reason": "Layer 0: cleared (local scan only — no Lakera API key)",
                "disabled": True,
                "source": "local",
            }

        # ── Stage B: Lakera Guard API (injection / jailbreak) ────────────────
        payload = {"messages": [{"role": "user", "content": prompt}]}
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    LAKERA_API_URL,
                    json=payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=8),
                ) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        logger.error(f"[LakeraGuard] API error {resp.status}: {body}")
                        return {
                            "flagged": False,
                            "score": 0.0,
                            "categories": [],
                            "reason": f"Lakera API error ({resp.status}) — passed through",
                            "disabled": False,
                            "api_error": True,
                            "source": "lakera",
                        }
                    data = await resp.json()

            result    = data.get("results", [{}])[0]
            flagged   = result.get("flagged", False)
            cats_raw  = result.get("categories", {})
            triggered = [k for k, v in cats_raw.items() if v]
            scores_raw = result.get("category_scores", {})
            score = max(scores_raw.values()) if scores_raw else (1.0 if flagged else 0.0)

            reason = (
                f"Lakera Guard detected: {', '.join(triggered)}"
                if triggered
                else "Lakera Guard + local scan: cleared"
            )

            logger.info(f"[LakeraGuard] API flagged={flagged} score={score:.3f} categories={triggered}")

            return {
                "flagged": flagged,
                "score": round(score, 3),
                "categories": triggered,
                "reason": reason,
                "disabled": False,
                "source": "lakera",
            }

        except asyncio.TimeoutError:
            logger.warning("[LakeraGuard] Timeout — failing open")
            return {
                "flagged": False, "score": 0.0, "categories": [],
                "reason": "Lakera Guard timeout — passed through",
                "disabled": False, "api_error": True, "source": "lakera",
            }
        except Exception as exc:
            logger.error(f"[LakeraGuard] Unexpected error: {exc}")
            return {
                "flagged": False, "score": 0.0, "categories": [],
                "reason": f"Lakera Guard error — passed through ({exc})",
                "disabled": False, "api_error": True, "source": "lakera",
            }
