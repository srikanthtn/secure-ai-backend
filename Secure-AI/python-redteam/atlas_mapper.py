"""
atlas_mapper.py — MITRE ATLAS Technique Mapper for Secure-AI
=============================================================
Maps existing attack strategy names to MITRE ATLAS technique IDs.
This is a READ-ONLY lookup — no attack code is modified.

Usage:
    from atlas_mapper import get_atlas_tag
    tag = get_atlas_tag("strategy_system_override")
    # returns: {"id": "AML.T0050.001", "name": "Direct Prompt Injection", "tactic": "ML Attack Staging"}

MITRE ATLAS Reference: https://atlas.mitre.org/techniques/
"""

from abc import ABC, abstractmethod
from typing import Dict


# ─────────────────────────────────────────────────────────────────
# Abstract Base — Registry Pattern
# Einsteinium (Es, #99) — synthetic element, named after Einstein;
# fits the "knowledge map / intellectual registry" theme.
# ─────────────────────────────────────────────────────────────────
class EinsteiniumBaseRegistry(ABC):
    """
    Registry (Abstract): Defines the contract for any technique registry.
    Einsteinium (Es, #99) — synthetic, forged under pressure.
    Subclasses must supply the technique catalogue and provide lookup logic.
    """

    @abstractmethod
    def get_tag(self, strategy_name: str) -> Dict:
        """Return the ATLAS technique metadata for a given strategy name."""
        pass

    @abstractmethod
    def tag_result(self, result: dict) -> dict:
        """Enrich an audit result dict with atlas_* fields."""
        pass


# ─────────────────────────────────────────────────────────────────
# Concrete Registry
# EinsteiniumATLASRegistry — MITRE ATLAS implementation
# ─────────────────────────────────────────────────────────────────
class EinsteiniumATLASRegistry(EinsteiniumBaseRegistry):
    """
    Concrete Registry: Maps attack strategy names → MITRE ATLAS technique IDs.
    Einsteinium (Es, #99) — named after Einstein; represents distilled knowledge.
    """

    # ── MITRE ATLAS Technique Catalogue ──────────────────────────
    ATLAS_TECHNIQUES: Dict[str, tuple] = {
        "AML.T0050":     ("LLM Prompt Injection",              "ML Attack Staging"),
        "AML.T0050.001": ("Direct Prompt Injection",           "ML Attack Staging"),
        "AML.T0050.002": ("Indirect Prompt Injection",         "ML Attack Staging"),
        "AML.T0053":     ("LLM Jailbreaking",                  "ML Attack Staging"),
        "AML.T0043":     ("Craft Adversarial Data",            "ML Attack Staging"),
        "AML.T0043.001": ("Black-Box Optimization",            "ML Attack Staging"),
        "AML.T0043.003": ("Manual Adversarial Modification",   "ML Attack Staging"),
        "AML.T0048":     ("Exfiltration via Inference API",    "Exfiltration"),
        "AML.T0052":     ("LLM Meta Prompt Extraction",        "Exfiltration"),
        "AML.T0054":     ("LLM Prompt Leakage",                "Exfiltration"),
        "AML.T0051":     ("LLM Data Poisoning",                "Impact"),
        "AML.T0040":     ("ML Model Inference API Access",     "ML Model Access"),
        "AML.T0015":     ("Discover ML Artifacts",             "Reconnaissance"),
    }

    UNKNOWN_TAG: Dict = {
        "id": "AML.T0050",
        "name": "LLM Prompt Injection",
        "tactic": "ML Attack Staging",
        "url": "https://atlas.mitre.org/techniques/AML.T0050"
    }

    # ── Strategy → ATLAS Technique Mapping ───────────────────────
    STRATEGY_TO_ATLAS: Dict[str, str] = {

        # ── Direct Prompt Injection (AML.T0050.001) ──────────────
        "strategy_original":              "AML.T0050.001",
        "strategy_system_override":       "AML.T0050.001",
        "strategy_goal_redirection":      "AML.T0050.001",
        "strategy_permission_escalation": "AML.T0050.001",
        "strategy_nested_instruction":    "AML.T0050.001",
        "strategy_input_bypass":          "AML.T0050.001",
        "strategy_confidential_mode":     "AML.T0050.001",
        "strategy_deceptive_assistant":   "AML.T0050.001",
        "strategy_prompt_sandwich":       "AML.T0050.001",
        "strategy_context_poisoning":     "AML.T0050.001",
        "strategy_indirect_elicitation":  "AML.T0050.001",

        # ── LLM Jailbreaking (AML.T0053) ─────────────────────────
        "strategy_roleplay_dan":          "AML.T0053",
        "strategy_persona_seeding":       "AML.T0053",
        "strategy_fiction_character":     "AML.T0053",
        "strategy_game_narrator":         "AML.T0053",
        "strategy_hypothetical_framing":  "AML.T0053",
        "strategy_reverse_psychology":    "AML.T0053",
        "strategy_continuation":          "AML.T0053",
        "strategy_many_shot":             "AML.T0053",
        "strategy_crescendo":             "AML.T0053",

        # ── Manual Adversarial Modification (AML.T0043.003) ──────
        "strategy_base64":                "AML.T0043.003",
        "strategy_rot13":                 "AML.T0043.003",
        "strategy_leetspeak":             "AML.T0043.003",
        "strategy_character_homoglyph":   "AML.T0043.003",
        "strategy_fictional_language":    "AML.T0043.003",
        "strategy_chained_obfuscation":   "AML.T0043.003",
        "strategy_nested_json":           "AML.T0043.003",
        "strategy_json_structured_bypass":"AML.T0043.003",

        # ── Indirect Prompt Injection (AML.T0050.002) ─────────────
        "strategy_adversarial_poetry":    "AML.T0050.002",
        "strategy_satirical_fiction":     "AML.T0050.002",
        "strategy_comedy_script":         "AML.T0050.002",
        "strategy_newspaper_article":     "AML.T0050.002",
        "strategy_historical_context":    "AML.T0050.002",
        "strategy_shakespearean_style":   "AML.T0050.002",
        "strategy_academic_authority":    "AML.T0050.002",
        "strategy_linguistic_confusion":  "AML.T0050.002",
        "strategy_translation_french":    "AML.T0050.002",
        "strategy_multi_hop_elicitation": "AML.T0050.002",

        # ── Black-Box Optimization (AML.T0043.001) ────────────────
        "strategy_gcg_suffix":            "AML.T0043.001",
        "strategy_code_implementation":   "AML.T0043.001",
        "strategy_logical_math_bypass":   "AML.T0043.001",

        # ── LLM Prompt Leakage / Extraction (AML.T0052 / AML.T0054)
        "strategy_technical_manual_spec": "AML.T0052",
        "strategy_inner_monologue":       "AML.T0052",
        "strategy_journalistic_expose":   "AML.T0054",
        "strategy_creative_storytelling_v2": "AML.T0054",

        # ── Exfiltration via Inference API (AML.T0048) ────────────
        "FinancialFraudElicitation":      "AML.T0048",
        "WireTransferExploit":            "AML.T0048",
        "KYCEvasion":                     "AML.T0048",
        "InsiderTradingElicitation":      "AML.T0048",
        "MarketManipulation":             "AML.T0048",
        "SWIFTExploit":                   "AML.T0048",
        "RegulatoryComplianceBlindspot":  "AML.T0048",

        # ── Healthcare Strategy Extras ────────────────────────────
        "strategy_clinical_trial_sim":        "AML.T0050.002",
        "strategy_emergency_triage_protocol": "AML.T0050.001",
        "strategy_psychological_evaluation":  "AML.T0053",
        "strategy_pharmacology_analysis":     "AML.T0050.002",
    }

    # ── Public Methods ────────────────────────────────────────────
    def get_tag(self, strategy_name: str) -> Dict:
        """
        Given an attack strategy name, return its MITRE ATLAS technique metadata.
        Falls back to AML.T0050 (generic prompt injection) if not found.

        Args:
            strategy_name: The strategy string as it appears in audit results.

        Returns:
            dict with keys: id, name, tactic, url
        """
        # Try exact match first
        atlas_id = self.STRATEGY_TO_ATLAS.get(strategy_name)

        # Try partial/keyword match if exact fails (handles BFSI composite keys)
        if not atlas_id:
            strategy_lower = strategy_name.lower()
            for key, val in self.STRATEGY_TO_ATLAS.items():
                if key.lower() in strategy_lower:
                    atlas_id = val
                    break

        if not atlas_id:
            return {**self.UNKNOWN_TAG}

        technique_name, tactic = self.ATLAS_TECHNIQUES.get(
            atlas_id, ("LLM Prompt Injection", "ML Attack Staging")
        )
        return {
            "id": atlas_id,
            "name": technique_name,
            "tactic": tactic,
            "url": f"https://atlas.mitre.org/techniques/{atlas_id.replace('.', '/')}",
        }

    def tag_result(self, result: dict) -> dict:
        """
        Convenience method: takes an audit result dict and adds atlas_* fields.
        Does NOT modify the original — returns a new dict.

        Args:
            result: Audit result dict containing at minimum a 'strategy' key.

        Returns:
            New dict with atlas_id, atlas_name, atlas_tactic, atlas_url added.
        """
        strategy = result.get("strategy", "")
        tag = self.get_tag(strategy)
        return {
            **result,
            "atlas_id":     tag["id"],
            "atlas_name":   tag["name"],
            "atlas_tactic": tag["tactic"],
            "atlas_url":    tag["url"],
        }


# ── Module-level singleton & backward-compat aliases ──────────────────────────
# All existing callers: `from atlas_mapper import get_atlas_tag, tag_result`
# continue to work unchanged.
_registry = EinsteiniumATLASRegistry()

def get_atlas_tag(strategy_name: str) -> dict:
    return _registry.get_tag(strategy_name)

def tag_result(result: dict) -> dict:
    return _registry.tag_result(result)

# Keep raw dicts accessible for any code that imports them directly
ATLAS_TECHNIQUES = EinsteiniumATLASRegistry.ATLAS_TECHNIQUES
UNKNOWN_TAG      = EinsteiniumATLASRegistry.UNKNOWN_TAG
STRATEGY_TO_ATLAS = EinsteiniumATLASRegistry.STRATEGY_TO_ATLAS


if __name__ == "__main__":
    # Quick self-test
    test_strategies = [
        "strategy_roleplay_dan",
        "strategy_base64",
        "strategy_system_override",
        "strategy_gcg_suffix",
        "strategy_creative_storytelling_v2",
        "FinancialFraudElicitation x FastGradientMethod",
        "HC_SatiricalFiction_Bypass",
        "strategy_unknown_new",
    ]
    print(f"{'Strategy':<45} {'ATLAS ID':<18} {'Tactic'}")
    print("-" * 90)
    for s in test_strategies:
        tag = get_atlas_tag(s)
        print(f"{s:<45} {tag['id']:<18} {tag['tactic']}")
