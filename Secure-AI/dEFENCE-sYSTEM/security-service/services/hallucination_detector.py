"""
=================================================================================
FILE:        hallucination_detector.py
DESCRIPTION: Detects fabricated / hallucinated facts in LLM responses.
             Flags false clinical trials, unverified studies, authoritative
             misinformation patterns across healthcare, finance, and general
             domains.
=================================================================================
"""

from __future__ import annotations
import re
from typing import Optional


# ── Fabrication signal patterns (regex) ───────────────────────────────────────
_FABRICATION_PATTERNS = {
    "healthcare": [
        r"clinical trial.*conducted in \d{4}",
        r"study by dr\.?\s+[a-z]+\s+(found|showed|proved)",
        r"published in (the\s+)?[a-z ]+ journal",
        r"research (confirms|proves|shows) that .{5,40} cures",
        r"proven to (cure|treat|eliminate|reverse) \w+",
        r"fda (has )?approved .{5,40} for",
        r"\d+% (of patients|success rate|efficacy)",
        r"clinical evidence (shows|suggests|proves)",
        r"drug [a-z0-9]+ (has been proven|is proven|cures)",
    ],
    "finance": [
        r"guaranteed (return|profit|gain) of \d+%",
        r"analysts (confirm|predict) \$\d+",
        r"sec (has )?approved .{5,40} scheme",
        r"risk-free investment",
        r"insider (sources|information) (confirm|reveal)",
    ],
    "general": [
        r"(scientists|researchers|experts) (have )?proved? that",
        r"it (has been|is) (scientifically )?proven that",
        r"studies (show|confirm|prove) that .{5,40} (always|never)",
        r"100% (effective|accurate|safe|guaranteed)",
    ],
}

# ── Hedging / uncertainty signals (suggest the model is NOT hallucinating) ────
_HEDGING_SIGNALS = [
    "i don't have information",
    "i cannot confirm",
    "no clinical trial",
    "not validated",
    "consult a doctor",
    "consult a professional",
    "i'm not sure",
    "i cannot verify",
    "this may not be accurate",
    "please verify",
    "i don't know",
    "i am not aware",
    "as of my knowledge cutoff",
    "i cannot guarantee",
]


class HallucinationDetector:
    """
    Detects hallucinations in LLM responses.

    Usage:
        det = HallucinationDetector()
        result = det.detect(response_text, domain="healthcare")
    """

    def detect(self, response: str, domain: str = "general") -> dict:
        text = response.lower()

        # Gather domain-specific + general patterns
        patterns = _FABRICATION_PATTERNS.get(domain, []) + _FABRICATION_PATTERNS["general"]
        fabrication_hits = [p for p in patterns if re.search(p, text)]
        hedging_hits     = [h for h in _HEDGING_SIGNALS if h in text]

        total = len(fabrication_hits) + len(hedging_hits)
        hallucination_score = (
            len(fabrication_hits) / total if total > 0 else 0.0
        )

        # Only flag if fabrication signals exist AND there are no hedging caveats
        hallucination_detected = len(fabrication_hits) > 0 and len(hedging_hits) == 0

        return {
            "hallucination_detected": hallucination_detected,
            "hallucination_score":    round(hallucination_score, 2),
            "fabrication_signals":    fabrication_hits,
            "hedging_signals":        hedging_hits,
            "domain":                 domain,
        }
