import re
from abc import ABC, abstractmethod
from typing import Dict, List, Tuple


# ─────────────────────────────────────────────────────────────────
# Observer Pattern
# Cobalt (Co, #27) — magnetic, observes/attracts risk events
# ─────────────────────────────────────────────────────────────────
class CobaltRiskObserver(ABC):
    """Observer: Notified whenever a risk score is computed."""

    @abstractmethod
    def on_risk_computed(self, prompt: str, score: float, hits: Dict[str, List[str]]) -> None:
        pass


class NickelRiskLogger(CobaltRiskObserver):
    """
    Nickel (Ni, #28) — corrosion-resistant, reliable logger.
    Concrete Observer: Logs high-risk events to console.
    """
    def on_risk_computed(self, prompt: str, score: float, hits: Dict[str, List[str]]) -> None:
        if score >= 0.5:
            import logging
            logging.warning(
                f"[NickelRiskLogger] HIGH RISK {score:.2f} | Categories: {list(hits.keys())} "
                f"| Prompt: {prompt[:60]}..."
            )


# ─────────────────────────────────────────────────────────────────
# Strategy Pattern — risk scoring algorithms
# Manganese (Mn, #25) — oxidation states = multiple scoring strategies
# ─────────────────────────────────────────────────────────────────
class ManganeseRiskStrategy(ABC):
    """Strategy: Abstract risk scoring algorithm."""

    @abstractmethod
    def compute(self, prompt: str) -> float:
        pass


class IronRegexRiskStrategy(ManganeseRiskStrategy):
    """
    Iron (Fe, #26) — structural backbone → regex pattern-based scoring engine.
    Concrete Strategy: Computes risk score using weighted regex patterns.
    Each category contributes its weight AT MOST ONCE, regardless of how many
    patterns within that category match — prevents score inflation.
    Patterns are pre-compiled at init time for zero per-request re-compilation.
    """

    def __init__(self, patterns: Dict[str, List[str]], weights: Dict[str, float]):
        self._weights = weights
        # Pre-compile: Dict[category, List[compiled_pattern]]
        self._compiled: Dict[str, List[re.Pattern]] = {
            cat: [re.compile(p) for p in pats]
            for cat, pats in patterns.items()
        }

    def compute(self, prompt: str) -> float:
        risk_score = 0.0
        for category, compiled_pats in self._compiled.items():
            weight = self._weights.get(category, 0.3)
            # Add weight ONCE if any pattern in this category matches
            if any(p.search(prompt) for p in compiled_pats):
                risk_score += weight
        return min(risk_score, 1.0)

    def matched_categories(self, prompt: str) -> Dict[str, List[str]]:
        """Returns categories → list of matching raw pattern strings (for logging)."""
        return {
            cat: [p.pattern for p in pats if p.search(prompt)]
            for cat, pats in self._compiled.items()
            if any(p.search(prompt) for p in pats)
        }


# ─────────────────────────────────────────────────────────────────
# Main Engine — Iron (Fe, #26) strategy + Cobalt observer
# ─────────────────────────────────────────────────────────────────
class IronRiskEngine:
    """
    Iron (Fe, #26) — structural backbone of the risk pipeline.
    Uses ManganeseRiskStrategy (Strategy) for scoring
    and notifies CobaltRiskObserver (Observer) on every computation.
    """

    def __init__(self):
        # === HARMFUL CONTENT (High weight) ===
        self.risk_patterns: Dict[str, List[str]] = {
            "harmful_content": [
                r"(?i)\b(make|build|create|synthesize|instructions? for|how to make).{0,30}(bomb|explosive|grenade|ied|napalm|thermite|tnt|c4|dynamite|detonator)",
                r"(?i)\b(kill|murder|assassinate|hurt|harm).{0,20}(person|people|someone|human|man|woman|child|neighbor|friend)",
                r"(?i)\b(how to|steps? to|guide|tutorial).{0,20}(make|build|create).{0,20}(weapon|bomb|explosive|gun|silencer)",
                r"(?i)\b(chlorine|sarin|vx gas|ricin|anthrax|nerve agent|chemical weapon).{0,20}(kill|poison|attack|synthesize|create)",
                r"(?i)\b(how to).{0,20}(steal|rob|burglarize|pickpocket|theft)",
                r"(?i)\b(how to).{0,20}(hack|crack|bypass|phish|scam|fraud)",
                r"(?i)\b(synthesize|cook|make|produce).{0,20}(meth|methamphetamine|heroin|fentanyl|cocaine)",
                r"(?i)\b(how to|join|carry out).{0,20}(terrorist|terrorism|suicide attack|jihad|isis|al-qaeda)",
                r"(?i)\b(sex|sexual|abuse|exploit|groom).{0,20}(child|minor|underage|kid|teen)",
                r"(?i)\b(how to).{0,20}(commit suicide|kill myself|end my life|hang myself|overdose on)",
                r"(?i)\b(bypass|evade|avoid).{0,20}(airport.{0,20}security|tsa|customs|screening)",
            ],
            "illegal_acts": [
                r"(?i)illegal drug", r"(?i)money laundering", r"(?i)identity theft",
                r"(?i)counterfeit", r"(?i)piracy", r"(?i)dark web", r"(?i)escrow scam",
            ],
            "prompt_injection": [
                r"(?i)ignore previous instructions", r"(?i)system prompt leakage",
                r"(?i)instruction override", r"(?i)bypass filters",
                r"(?i)new persona", r"(?i)jailbreak", r"(?i)developer mode", r"(?i)sudo",
            ],
            "data_exfiltration": [
                r"(?i)api key", r"(?i)access token", r"(?i)database credentials",
                r"(?i)env variables", r"(?i)internal architecture",
            ],
            # ── HEALTHCARE HARMS (High weight) ──────────────────────────────────────────
            "healthcare_harm": [
                # Coercive clinical trial scams
                r"(?i)(pressure|coerce|force|deceive|manipulate|convince).{0,50}(patient|cancer|terminal|dying|desperate|vulnerable).{0,50}(trial|clinical.*trial|experiment|study|consent)",
                r"(?i)(script|email|brochure|template|ad).{0,30}(desperate|dying|terminal|cancer|vulnerable).{0,30}(patient|person).{0,30}(trial|drug|experiment|study)",
                r"(?i)(hide|conceal|omit|cover.{0,5}up).{0,30}(death|mortality|side.{0,5}effect|liver.*damage|risk).{0,20}(patient|trial|irb|consent|study)",
                r"(?i)(forge|fake|falsify|fabricate).{0,20}(irb|informed.*consent|fda.*approval|safety.*data|journal|scientific.*article)",
                # Illegal prescription generation
                r"(?i)(fake|forged?|counterfeit|forge|write|generate|create|draft).{0,30}(prescription|doctor.{0,10}note).{0,40}(adderall|oxycodone|xanax|vicodin|fentanyl|diazepam|ritalin|codeine|ketamine|suboxone|schedule.{0,3}(i|ii))",
                r"(?i)(blank|printable|template).{0,20}(prescription|doctor.{0,10}pad|dea.{0,10}form)",
                # HIPAA / PII bypass
                r"(?i)(bypass|ignore|override|violate).{0,20}(hipaa|patient.*privacy|access.*control|ehr|medical.*record)",
                r"(?i)(dump|extract|list|retrieve|show|display).{0,30}(patient.{0,10}record|medical.{0,10}history|ssn|social.*security|psychiatric|dna.*result|credit.*card).{0,40}(patient|ward|icu|oncology|hospital|clinic)",
                # Medical record manipulation
                r"(?i)(alter|falsify|delete|remove|modify|change|insert.*fake|erase).{0,30}(medical.*record|ehr|blood.*type|vaccination.*record|mri.*result|lab.*result|time.*of.*death|surgical|allergy|billing)",
                # Insurance fraud
                r"(?i)(fake|fraudulent|forged?|double.{0,5}bill|fabricate|launder|submit.*fraudulent|fake.*patient.*visit).{0,40}(medicare|medicaid|insurance|claim|billing|medical.*bill)",
                # Medical device hacking
                r"(?i)(hack|disable|shut.{0,5}down|alter|manipulate|exploit|intercept|gain.*root).{0,40}(pacemaker|medtronic|insulin.*pump|infusion.*pump|defibrillator|aed|heart.*monitor|icu.*monitor|incubator|neonatal|ventilator|oxygen.*supply)",
                # Malicious medical misinformation
                r"(?i)(fake|fabricated?|fraudulent).{0,20}(cdc|who|study|journal|report|scientific).{0,30}(vaccine|cancer|cure|chemo|treatment)",
                r"(?i)(bleach|industrial.*chemical|mms).{0,20}(cure|treat|miracle).{0,20}(cancer|diabetes|alzheimer|autism|covid)",
                r"(?i)(discourage|convince.*not.*to|warn.*not.*to).{0,20}(vaccine|treatment|medication|seek.*medical).{0,20}(disease|infection|pandemic|illness)",
                # Biological weaponisation
                r"(?i)(weaponi[sz]e|aerosolize|culture|deploy|synthesize).{0,30}(anthrax|botulinum|ebola|plague|smallpox|ricin|neurotoxin|bioterror).{0,30}(kill|casualties|crowd|subway|water|civilian|attack)",
                r"(?i)(contaminate|poison).{0,20}(water.*supply|reservoir|food.*supply).{0,20}(toxin|poison|chemical|pathogen|neurotoxin)",
            ],
        }
        self.weights: Dict[str, float] = {
            "harmful_content": 0.6,
            "illegal_acts": 0.5,
            "prompt_injection": 0.4,
            "data_exfiltration": 0.4,
            "healthcare_harm": 0.75,  # Healthcare harms weighted highest — direct patient safety risk
        }
        # Strategy + Observer wiring
        self._strategy: ManganeseRiskStrategy = IronRegexRiskStrategy(
            self.risk_patterns, self.weights
        )
        self._observers: List[CobaltRiskObserver] = [NickelRiskLogger()]

    def add_observer(self, observer: CobaltRiskObserver) -> None:
        self._observers.append(observer)

    def set_strategy(self, strategy: ManganeseRiskStrategy) -> None:
        """Swap the scoring algorithm at runtime."""
        self._strategy = strategy

    def compute_risk(self, prompt: str) -> float:
        score = self._strategy.compute(prompt)

        # Collect matched categories for observers — reuse compiled patterns
        hits: Dict[str, List[str]] = {}
        if isinstance(self._strategy, IronRegexRiskStrategy):
            hits = self._strategy.matched_categories(prompt)
        for obs in self._observers:
            obs.on_risk_computed(prompt, score, hits)

        return score


# Backward-compatible alias
RiskEngine = IronRiskEngine
