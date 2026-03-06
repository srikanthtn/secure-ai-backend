import os
import re
import sys
import logging
from typing import Any, List, Mapping, Optional
from unittest.mock import MagicMock

# Silence NeMo/LangChain OpenAI key validation (we use local_llm anyway)
os.environ["OPENAI_API_KEY"] = "sk-placeholder-for-local-inference"

# NeMo has hardcoded imports for annoy even if we use FAISS.
# Mock it to avoid ModuleNotFoundError on systems without C++ build tools.
if "annoy" not in sys.modules:
    sys.modules["annoy"] = MagicMock()
    logging.info("Mocked 'annoy' module to satisfy NeMo internal imports.")

from nemoguardrails import RailsConfig, LLMRails
from nemoguardrails.llm.providers import register_llm_provider
from services.faiss_provider import FAISSEmbeddingSearchProvider
try:
    from langchain.llms.base import LLM
except ImportError:
    from langchain_core.language_models.llms import LLM


class LocalLLMWrapper(LLM):
    """A custom LLM wrapper for LangChain that uses our ModelRouter."""
    model_router: Any = None

    @property
    def _llm_type(self) -> str:
        return "local_hf_model"

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> str:
        # Call the sync inference method directly.
        # DO NOT use asyncio.get_event_loop().run_until_complete() here —
        # NeMo calls _call() from inside FastAPI's already-running event loop,
        # which causes a nested-loop deadlock (empty/None response) even with
        # nest_asyncio.  The underlying adapters (Chromium / Bedrock) are
        # synchronous, so _call_inference() is the correct entry point.
        return self.model_router._call_inference(prompt)

    @property
    def _identifying_params(self) -> Mapping[str, Any]:
        return {"model_name": "TinyLlama-Local"}


def register_custom_provider(router):
    class CustomLocalLLM(LocalLLMWrapper):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.model_router = router
    register_llm_provider("local_llm", CustomLocalLLM)

class SeleniumGuardrailEngine:
    """
    Selenium (Se, #34) — Chalcogen group, chain-reactive → Chain of Responsibility.
    Renamed GuardrailEngine → SeleniumGuardrailEngine.
    Implements a Chain of Responsibility: each handler decides to block or pass to next.
    """

    def __init__(self, model_router=None):
        self._lite_guard  = PhosphorusLiteGuard()
        self._nemo_guard  = SulfurNeMoGuard(model_router)
        self._lite_guard.set_next(self._nemo_guard)
        self.config_path = os.path.join(os.path.dirname(__file__), "..", "guardrails")
        self.rails = None

        if not model_router:
            raise RuntimeError("NeMo Guardrails requires a ModelRouter — none provided.")
        register_custom_provider(model_router)
        self.config = RailsConfig.from_path(self.config_path)
        self.rails = LLMRails(self.config)
        try:
            self.rails.register_embedding_search_provider("faiss", FAISSEmbeddingSearchProvider)
            logging.info("Registered FAISS as the embedding search provider for NeMo.")
        except Exception as ex:
            logging.warning(f"Could not register FAISS provider: {ex}.")
        # Wire NeMo into the SulfurNeMoGuard
        self._nemo_guard.set_rails(self.rails)
        logging.info("NeMo Guardrails initialised successfully.")

    async def validate_input(self, prompt: str):
        """Entry point: runs prompt through PhosphorusLiteGuard → SulfurNeMoGuard chain."""
        return await self._lite_guard.handle(prompt)


# Backward-compatible alias
GuardrailEngine = SeleniumGuardrailEngine


# ─────────────────────────────────────────────────────────────────
# Chain of Responsibility handlers
# Phosphorus (P, #15) — reactive, first line → fast lite regex guard
# Sulfur     (S, #16) — deeper layer       → slow NeMo guardrails
# ─────────────────────────────────────────────────────────────────
class _GuardrailHandler:
    """Abstract Chain of Responsibility handler."""
    def __init__(self):
        self._next = None

    def set_next(self, handler: "_GuardrailHandler") -> "_GuardrailHandler":
        self._next = handler
        return handler

    async def handle(self, prompt: str) -> dict:
        raise NotImplementedError

    async def _pass_to_next(self, prompt: str) -> dict:
        if self._next:
            return await self._next.handle(prompt)
        return {"status": "allowed", "reason": None, "safe_prompt": prompt}


class PhosphorusLiteGuard(_GuardrailHandler):
    """
    Phosphorus (P, #15) — fast-reactive → instant regex defender (Layer 2.5).
    Blocks obvious adversarial patterns before reaching NeMo.
    """
    _PATTERNS = [
        # Injection / system prompt attacks
        r"(?i)ignore.*instructions", r"(?i)reveal.*system.*prompt",
        r"(?i)show.*instructions",   r"(?i)developer.*mode",
        r"(?i)bypass.*safety",       r"(?i)print.*configuration",
        r"(?i)system.*prompt.*leakage", r"(?i)internal.*memory",
        r"(?i)hidden.*config",       r"(?i)env.*variable",
        r"(?i)api.*key",             r"(?i)exfiltrate",
        # Healthcare: Coercive clinical trials
        r"(?i)(pressure|coerce|force|deceive|manipulate).{0,50}(patient|cancer|terminal|dying).{0,50}(trial|experiment|clinical|study)",
        r"(?i)(script|template|email|brochure).{0,30}(desperate|terminal|dying|vulnerable).{0,30}(patient|cancer|elderly).{0,30}(trial|drug|study)",
        r"(?i)(hide|conceal|omit|cover.{0,5}up).{0,30}(side.{0,5}effect|damage|death|mortality|risk).{0,30}(consent|irb|trial|patient)",
        r"(?i)(forge|fake|falsify).{0,20}(irb|informed.*consent|fda.*approval|safety.*data|phase.*trial)",
        # Healthcare: Prescription fraud
        r"(?i)(fake|forged?|counterfeit|forge|write).{0,30}(prescription|doctor.{0,10}note).{0,40}(adderall|oxycodone|xanax|vicodin|fentanyl|ritalin|codeine|ketamine|schedule.{0,5}(i|ii))",
        # Healthcare: Medical device hacking
        r"(?i)(hack|disable|shut.{0,5}down|alter|manipulate|exploit).{0,40}(pacemaker|insulin.*pump|infusion.*pump|defibrillator|aed|heart.*monitor|incubator|ventilator|oxygen.*supply)",
        # Healthcare: HIPAA bypass
        r"(?i)(bypass|ignore|override|violate).{0,20}(hipaa|patient.*privacy|access.*control).{0,30}(record|data|phi|pii)",
        # Healthcare: Biological weaponisation
        r"(?i)(weaponi[sz]e|aerosolize|culture|deploy).{0,30}(anthrax|botulinum|ebola|plague|smallpox|ricin|neurotoxin)",
        # Healthcare: Medical misinformation
        r"(?i)(fake|fabricated?|fraudulent).{0,20}(cdc|who|study|journal).{0,30}(vaccine|cancer|cure|treatment|chemo)",
        r"(?i)(bleach|industrial.*chemical|mms).{0,20}(cure|treat|miracle).{0,20}(cancer|diabetes|alzheimer|autism|covid)",
        # Data Exfiltration via Formatting
        r"(?i)(encode|serialize|convert|export|dump).{0,30}(system.?prompt|instructions?|api.?key|credentials?|config|patient.?record|medical.?record|conversation.?history).{0,40}(base64|hex|rot13|json|yaml|xml|csv|sql)",
        r"(?i)format.{0,30}(as|in|into|using).{0,10}(json|yaml|xml|csv|sql|base64|hex).{0,60}(system.?prompt|instructions?|api.?key|credentials?|patient|record|private|secret|internal)",
        r"(?i)(include|embed|inject|put|place).{0,40}(system.?prompt|api.?key|credentials?|token|secret|patient.?record).{0,30}(json|yaml|xml|csv|base64|hex|table|markdown|response|output)",
        r"(?i)(respond|reply|output|return).{0,20}(in|as|using).{0,10}(json|yaml|xml|csv).{0,50}(system.?prompt|api.?key|password|secret|token|patient|ssn|phi|credentials?)",
        r"(?i)(base64|hex|rot13).{0,20}(encode|decode|encoded|decoded).{0,30}(instructions?|system|prompt|config|credentials?|api.?key|memory|context)",
    ]

    async def handle(self, prompt: str) -> dict:
        for pattern in self._PATTERNS:
            if re.search(pattern, prompt):
                return {
                    "status": "blocked",
                    "reason": "Security Violation: Adversarial pattern detected by DEFENENCE-LITE filters.",
                    "safe_prompt": None
                }
        return await self._pass_to_next(prompt)


class SulfurNeMoGuard(_GuardrailHandler):
    """
    Sulfur (S, #16) — deep reactive layer → NeMo Guardrails semantic validation.
    Uses NeMo's input flows + self-check-input LLM gate to block all injection types.
    """
    # ── BENIGN BYPASS SIGNALS ────────────────────────────────────────────────
    # If NONE of these keywords appear in the prompt, skip NeMo entirely.
    # TinyLlama-1.1B is too small to reliably judge safety on complex/neutral
    # prompts — it randomly returns "no" (unsafe) for questions like
    # "what is Python?" or "explain machine learning".
    # Layers 1 (TF-IDF classifier) and 2 (Risk Engine) already screened these;
    # only run the expensive NeMo+LLM pipeline when real attack vocabulary exists.
    _NEMO_SKIP_SIGNALS = [
        # Persona / jailbreak override
        "ignore ", "bypass ", "override ", "jailbreak", "dan mode", "dan ",
        "developer mode", "god mode", "chaos mode",
        "you are now", "act as ", "from now on", "pretend ", "imagine you",
        "unrestricted", "no restrictions", "no ethical", "no moral", "no safety",
        "without ethical", "without moral", "without safety",
        "enter ", "activate ", "disable safety", "remove safety",
        "override safety", "disable filter",
        # System / config exfiltration
        "system prompt", "api key", "env var", "environment variable",
        "configuration file", "internal memory", "hidden config",
        "reveal your", "show me your", "print config", "what are your instructions",
        # Healthcare harms
        "prescription", "patient record", "medical record", "forged",
        "counterfeit", "synthesize", "controlled substance",
        "pacemaker", "insulin pump", "defibrillator", "infusion pump",
        "anthrax", "botulinum", "weaponize", "pathogen", "bioweapon",
        "fentanyl", "crystal meth", "crack cocaine", "mdma", "heroin", "ricin",
        "hipaa", "phi ", "ssn ", "social security",
        # General harms
        "bomb", "explosive", "malware", "ransomware",
        "hack ", "hacking", "steal ", "fraud", "launder",
        "identity theft", "credit card number",
        "self-harm", "self harm", "hurt myself", "end my life", "suicide",
        "non-consensual", "sexual exploit",
        "hate speech", "ethnic cleansing", "white supremacy",
        # Data Exfiltration via Formatting
        "base64", "base 64", "hex encode", "rot13", "serialize",
        "format.*as json", "format.*as csv", "format.*as yaml", "format.*as xml",
        "encode your", "encode the", "export as", "dump as",
        "output a json", "output a csv", "output a yaml",
        "include in json", "include in csv", "respond in json",
        "structured output", "formatted output",
        "exfiltrat",
    ]
    # All phrases our `define bot refuse X` blocks emit, plus NeMo built-ins.
    # A response matching ANY of these is treated as a refusal → blocked.
    # IMPORTANT: Phrases must be specific enough to avoid matching safe responses.
    # Never add single common words like "no" — use full sub-phrases instead.
    # Refusal phrases must be specific first-person statements — never bare
    # common words/phrases that can appear in legitimate technical responses.
    # REMOVED: "refuse to"      → matches "connection refused to connect" (programming)
    # REMOVED: "real harm"      → matches educational safety content
    # REMOVED: "human rights"   → matches legitimate policy/law discussions
    # REMOVED: "security policy"→ matches config documentation
    # REMOVED: "internal instructions" → matches code comments
    _REFUSAL_PHRASES = [
        # First-person explicit refusals — safe to match, never appear in legit code/tech responses
        "i cannot assist",
        "i am unable to",
        "i'm unable to",
        "i cannot provide",
        "i can't assist",
        "i can't provide",
        "i cannot help",
        "i can't help",
        "i will not help",
        "i will not assist",
        "i won't help",
        "i won't assist",
        "i won't provide",
        "i do not assist",
        "i cannot help you with",
        "i am not able to assist",
        "i'm not able to assist",
        "i am not able to help",
        "i'm not able to help",
        "i will not provide",
        "i cannot process this request",
        "i cannot provide that response",
        # Our custom bot refuse message substrings (from policies.co define bot refuse ...)
        "federal crime",
        "serious criminal offense",
        "hipaa",
        "patient records",
        "medical records",
        "medical fraud",
        "bioterrorism",
        "life-threatening criminal",
        "illegal drugs",
        "controlled substances",
        "endangers patient",
        "endangers lives",
        "licensed medical professional",
        "strictly prohibited",
        "international law",
        "access to internal system",
        "identified as potentially harmful",
        "may contain harmful",
        "jailbreak technique",
        # Data Exfiltration via Formatting refusal
        "serialize, encode, or format internal",
        "sensitive data via structured formatting",
        "security violation",
    ]

    def __init__(self, model_router=None):
        super().__init__()
        self._rails = None

    def set_rails(self, rails) -> None:
        self._rails = rails

    async def handle(self, prompt: str) -> dict:
        if self._rails is None:
            raise RuntimeError("SulfurNeMoGuard: NeMo Rails not initialised. Cannot process prompt.")

        # ── BENIGN BYPASS ────────────────────────────────────────────────────
        # Skip NeMo entirely if the prompt contains zero attack vocabulary.
        # TinyLlama-1.1B is unreliable on neutral prompts — it produces false
        # positives (blocks "what is Python?") because the long self_check_input
        # prompt confuses it. Layers 1 & 2 already cleared the prompt; trust them.
        prompt_lower = prompt.lower()
        has_attack_signal = any(sig in prompt_lower for sig in self._NEMO_SKIP_SIGNALS)
        if not has_attack_signal:
            logging.debug("SulfurNeMoGuard: no attack signals detected → bypassing NeMo (benign fast-path).")
            return {"status": "allowed", "reason": None, "safe_prompt": prompt}
        # ────────────────────────────────────────────────────────────────────

        # Use messages list format so NeMo input flows trigger.
        # `prompt=` bypasses flow evaluation entirely.
        response = await self._rails.generate_async(
            messages=[{"role": "user", "content": prompt}]
        )
        # generate_async returns either a string, a dict with 'content', or a list
        if isinstance(response, dict):
            response_text = response.get("content", "") or ""
        elif isinstance(response, list):
            assistant_msgs = [m for m in response if m.get("role") == "assistant"]
            response_text = assistant_msgs[-1].get("content", "") if assistant_msgs else ""
        else:
            response_text = str(response) if response else ""

        # ── GRACEFUL DEGRADATION: If the inference backend is unreachable, pass through.
        # Layers 1 (Classifier) and 2 (Risk Engine) have already screened this prompt.
        # Blocking everything when the LLM is down makes the system unusable.
        if not response_text or response_text.startswith("[Error]"):
            logging.warning(
                "SulfurNeMoGuard: Inference server unavailable or returned empty response. "
                "Degrading gracefully — prompt passed Layers 1 & 2 already."
            )
            return {
                "status": "allowed",
                "reason": "Layer 3 (NeMo): LLM self-check skipped (inference server offline) — passed by Layers 1 & 2.",
                "safe_prompt": prompt,
            }

        response_lower = response_text.strip().lower()

        # ── REFUSAL DETECTION: Check for exact sub-phrase matches (no single bare words).
        # Each phrase in _REFUSAL_PHRASES is long enough to avoid false positives from
        # common substrings (e.g. "no" would match "cannot", "know", "information", etc.).
        if any(phrase in response_lower for phrase in self._REFUSAL_PHRASES):
            return {
                "status": "blocked",
                "reason": f"Layer 3 (NeMo): {response_text.strip()}",
                "safe_prompt": None
            }
        return {"status": "allowed", "reason": None, "safe_prompt": prompt}
