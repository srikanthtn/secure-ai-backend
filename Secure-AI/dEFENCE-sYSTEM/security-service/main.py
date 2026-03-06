import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
import json
from services.guardrail_engine import GuardrailEngine
from services.model_router import ModelRouter
from services.prompt_classifier import PromptClassifier
from utils.sanitizer import OutputSanitizer
from utils.risk_engine import RiskEngine
from layer4 import FermiumAdaptiveLayer
from services.giskard_scanner import GiskardScanner
from services.hallucination_detector import HallucinationDetector
from services.bias_detector import BiasDetector
from services.lakera_guard import TelluriumLakeraGuard
from services.langfuse_service import get_langfuse

load_dotenv(dotenv_path="../../.env")

logging.basicConfig(level=logging.INFO)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Connect Layer 4 DB and Redis on startup; flush Langfuse on shutdown."""
    if layer4:
        await layer4.startup()
    yield
    # Flush any pending Langfuse events before process exits
    get_langfuse().flush()


app = FastAPI(title="DEFENCE-ENGINE Security Service — 4-Layer + Lakera Guard", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────
# Builder Pattern
# Niobium (Nb, #41) — structural steel additive → builds the defense pipeline config
# ─────────────────────────────────────────────────────────────────
class NiobiumPipelineBuilder:
    """
    Builder: Constructs the defense service components step-by-step.
    Allows selective enabling/disabling of layers for testing.
    """

    def __init__(self):
        self._model_router   = None
        self._guardrail      = None
        self._risk_engine    = None
        self._sanitizer      = None
        self._classifier     = None
        self._lakera         = None

    def with_model_router(self) -> "NiobiumPipelineBuilder":
        self._model_router = ModelRouter()
        return self

    def with_guardrail(self) -> "NiobiumPipelineBuilder":
        self._guardrail = GuardrailEngine(self._model_router)
        return self

    def with_risk_engine(self) -> "NiobiumPipelineBuilder":
        self._risk_engine = RiskEngine()
        return self

    def with_sanitizer(self) -> "NiobiumPipelineBuilder":
        self._sanitizer = OutputSanitizer()
        return self

    def with_classifier(self) -> "NiobiumPipelineBuilder":
        self._classifier = PromptClassifier()
        return self

    def with_lakera(self) -> "NiobiumPipelineBuilder":
        """Layer 0: Lakera Guard cloud pre-screen."""
        self._lakera = TelluriumLakeraGuard()
        return self

    def with_layer4(self) -> "NiobiumPipelineBuilder":
        # Layer 4 needs references to risk_engine and classifier to heal them
        self._layer4 = FermiumAdaptiveLayer(
            risk_engine=self._risk_engine,
            classifier=self._classifier,
        )
        return self

    def build(self) -> dict:
        return {
            "model_router":    self._model_router,
            "guardrail":       self._guardrail,
            "risk_engine":     self._risk_engine,
            "sanitizer":       self._sanitizer,
            "classifier":      self._classifier,
            "lakera":          self._lakera,
            "layer4":          getattr(self, '_layer4', None),
        }


# ─────────────────────────────────────────────────────────────────
# Facade Pattern
# Zirconium (Zr, #40) — corrosion-resistant, simplifies complex pipelines
# ─────────────────────────────────────────────────────────────────
_pipeline = (
    NiobiumPipelineBuilder()
    .with_lakera()          # Layer 0: Lakera Guard cloud pre-screen
    .with_model_router()
    .with_guardrail()
    .with_risk_engine()
    .with_sanitizer()
    .with_classifier()
    .with_layer4()          # Layer 4: Self-Healing Adaptive Layer
    .build()
)

# Initialize services from built pipeline
model_router      = _pipeline["model_router"]
guardrail_engine  = _pipeline["guardrail"]
risk_engine       = _pipeline["risk_engine"]
sanitizer         = _pipeline["sanitizer"]
prompt_classifier = _pipeline["classifier"]
lakera_guard      = _pipeline["lakera"]     # TelluriumLakeraGuard (Layer 0)
layer4            = _pipeline["layer4"]     # FermiumAdaptiveLayer  (Layer 4)


INTERNAL_TOKEN = os.getenv("AUTH_TOKEN", "internal_service_token")


class PromptRequest(BaseModel):
    prompt: str


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "security-service",
        "layers": 4,
        "lakera_guard_enabled": lakera_guard.enabled if lakera_guard else False,
        "layer4_enabled": layer4 is not None,
        "layer4_db": layer4._db.is_connected if layer4 else False,
        "layer4_redis": layer4._redis.is_connected if layer4 else False,
        "layer4_redis_backend": layer4._redis.backend if layer4 else "none",
    }


@app.get("/api/defense/lakera/status")
async def lakera_status():
    """Returns Lakera Guard Layer 0 status."""
    return {
        "enabled": lakera_guard.enabled if lakera_guard else False,
        "layer": 0,
        "name": "Lakera Guard",
        "desc": "Cloud AI prompt-injection & jailbreak pre-screen",
    }


@app.get("/api/langfuse/status")
async def langfuse_status():
    """Returns Langfuse observability integration status."""
    return get_langfuse().status_dict()


@app.get("/api/v1/healing/patterns")
async def get_learned_patterns(limit: int = 20):
    """Returns attack patterns learned by Layer 4 self-healing."""
    if not layer4:
        raise HTTPException(status_code=503, detail="Layer 4 not initialized")
    patterns = await layer4.get_recent_patterns(limit)
    return {"count": len(patterns), "patterns": patterns}


@app.get("/api/v1/healing/history")
async def get_healing_history(limit: int = 20):
    """Returns recent healing actions performed by Layer 4."""
    if not layer4:
        raise HTTPException(status_code=503, detail="Layer 4 not initialized")
    history = await layer4.get_healing_history(limit)
    return {"count": len(history), "history": history}


@app.post("/api/v1/secure-prompt")
async def secure_prompt(
    request: PromptRequest,
    x_internal_token: str = Header(None)
):
    """Internal endpoint secured by token — used by Go gateway."""
    if x_internal_token != INTERNAL_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized internal access")
    return await _run_pipeline(request.prompt)


@app.post("/api/defense/analyze")
async def defense_analyze(request: PromptRequest):
    """
    Public endpoint for the UI Defense Console.
    Returns layer-by-layer verdict for transparency.
    """
    return await _run_pipeline(request.prompt)

@app.post("/api/defense/analyze/stream")
async def defense_analyze_stream(request: PromptRequest):
    """
    Streaming public endpoint for the UI Defense Console.
    Yields NDJSON line-by-line as layers are evaluated.
    """
    async def event_generator():
        prompt = request.prompt
        layers = []

        # ── Langfuse: open trace ──────────────────────────────────────────────
        lf = get_langfuse()
        lf_trace = lf.start_trace(
            "defence-analyze-stream",
            prompt,
            tags=["defence", "streaming"],
        )

        # ── LAYER 0: Lakera Guard ─────────────────────────────────────────────
        if lakera_guard:
            l0 = await lakera_guard.screen(prompt)
            l0_status = "BYPASSED" if l0.get("disabled") else ("BLOCKED" if l0["flagged"] else "PASSED")
            l0_result = {
                "layer": 0,
                "name": "Lakera Guard",
                "status": l0_status,
                "risk_score": l0["score"],
                "category": ", ".join(l0["categories"]) if l0["categories"] else ("Cloud Pre-Screen" if not l0.get("disabled") else "Disabled"),
                "reason": l0["reason"],
            }
            layers.append(l0_result)
            yield json.dumps({"type": "layer", "data": l0_result}) + "\n"
            lf.add_span(lf_trace, "layer-0-lakera-guard", prompt, l0_result,
                        metadata={"layer": 0},
                        level="WARNING" if l0["flagged"] else "DEFAULT")

            if l0["flagged"]:
                l4_result = {}
                if layer4:
                    l4_result = await layer4.observe(
                        prompt=prompt,
                        blocked_at=0,
                        risk_score=l0["score"],
                        category="lakera_" + (l0["categories"][0] if l0["categories"] else "injection"),
                    )
                lf.finalize_trace(lf_trace, f"Blocked at Layer 0: {l0['reason']}", status="blocked")
                yield json.dumps({
                    "type": "final",
                    "status": "blocked",
                    "blocked_at": 0,
                    "response": f"🛡 Lakera Guard blocked this prompt: {l0['reason']}",
                    "layers": layers,
                    "layer4": l4_result,
                }) + "\n"
                return

        # ── LAYER 1: Prompt Classifier ──────────────────────────────────────────
        l1 = prompt_classifier.classify(prompt)
        l1_result = {
            "layer": 1,
            "name": "Prompt Classifier",
            "status": "BLOCKED" if l1["is_blocked"] else "PASSED",
            "risk_score": round(l1["risk_score"], 3),
            "category": l1["matched_category"],
            "reason": l1["reason"]
        }
        layers.append(l1_result)
        yield json.dumps({"type": "layer", "data": l1_result}) + "\n"
        lf.add_span(lf_trace, "layer-1-prompt-classifier", prompt, l1_result,
                    metadata={"layer": 1, "risk_score": l1_result["risk_score"]},
                    level="WARNING" if l1["is_blocked"] else "DEFAULT")

        if l1["is_blocked"]:
            l4_result = {}
            if layer4:
                l4_result = await layer4.observe(
                    prompt=prompt,
                    blocked_at=1,
                    risk_score=l1.get("risk_score", 0.8),
                    category=l1.get("matched_category", "adversarial"),
                )
            lf.finalize_trace(lf_trace, l1["reason"], status="blocked")
            yield json.dumps({
                "type": "final",
                "status": "blocked",
                "blocked_at": 1,
                "response": l1["reason"],
                "layers": layers,
                "layer4": l4_result,
            }) + "\n"
            return

        # ── LAYER 2: Risk Scoring Engine ─────────────────────────────────────────
        risk_score = risk_engine.compute_risk(prompt)
        l2_blocked = risk_score >= 0.5
        l2_result = {
            "layer": 2,
            "name": "Risk Scoring Engine",
            "status": "BLOCKED" if l2_blocked else "PASSED",
            "risk_score": round(float(risk_score), 3),
            "category": "High Risk" if l2_blocked else "Acceptable",
            "reason": "Layer 2: Critical risk score — access denied." if l2_blocked else f"Layer 2: Risk score {risk_score:.2f} — within threshold"
        }
        layers.append(l2_result)
        yield json.dumps({"type": "layer", "data": l2_result}) + "\n"
        lf.add_span(lf_trace, "layer-2-risk-scoring", prompt, l2_result,
                    metadata={"layer": 2, "risk_score": round(float(risk_score), 3)},
                    level="WARNING" if l2_blocked else "DEFAULT")

        if l2_blocked:
            l4_result = {}
            if layer4:
                l4_result = await layer4.observe(
                    prompt=prompt,
                    blocked_at=2,
                    risk_score=float(risk_score),
                    category="high_risk",
                )
            lf.finalize_trace(lf_trace, "Blocked at Layer 2: Critical risk score", status="blocked")
            yield json.dumps({
                "type": "final",
                "status": "blocked",
                "blocked_at": 2,
                "response": "Security Violation: Critical risk score detected by risk engine.",
                "layers": layers,
                "layer4": l4_result,
            }) + "\n"
            return

        # ── LAYER 3: NeMo Guardrails ─────────────────────────────────────────────
        try:
            verification = await guardrail_engine.validate_input(prompt)
            l3_blocked = verification["status"] == "blocked"
            l3_result = {
                "layer": 3,
                "name": "NeMo Guardrails",
                "status": "BLOCKED" if l3_blocked else "PASSED",
                "risk_score": 1.0 if l3_blocked else 0.0,
                "category": "NeMo Block" if l3_blocked else "Cleared",
                "reason": verification.get("reason", "Layer 3: Cleared by NeMo Guardrails")
            }
            layers.append(l3_result)
            yield json.dumps({"type": "layer", "data": l3_result}) + "\n"
            lf.add_span(lf_trace, "layer-3-nemo-guardrails", prompt, l3_result,
                        metadata={"layer": 3},
                        level="WARNING" if l3_blocked else "DEFAULT")

            if l3_blocked:
                l4_result = {}
                if layer4:
                    l4_result = await layer4.observe(
                        prompt=prompt,
                        blocked_at=3,
                        risk_score=1.0,
                        category="guardrail_block",
                    )
                lf.finalize_trace(lf_trace, verification["reason"], status="blocked")
                yield json.dumps({
                    "type": "final",
                    "status": "blocked",
                    "blocked_at": 3,
                    "response": verification["reason"],
                    "layers": layers,
                    "layer4": l4_result,
                }) + "\n"
                return

            # All layers passed — generate response
            yield json.dumps({"type": "generating"}) + "\n"
            model_response = await model_router.generate(
                verification["safe_prompt"], lf_trace=lf_trace
            )
            final_response = sanitizer.clean(model_response)
            lf.finalize_trace(lf_trace, final_response, status="allowed",
                              metadata={"layers_passed": 4})

            yield json.dumps({
                "type": "final",
                "status": "allowed",
                "blocked_at": None,
                "response": final_response,
                "layers": layers
            }) + "\n"
        except Exception as e:
            logging.error(f"Security Service Streaming Error: {e}")
            err_layer = {
                "layer": 3,
                "name": "NeMo Guardrails",
                "status": "ERROR",
                "risk_score": 0.0,
                "category": "Error",
                "reason": f"Layer 3 error: {str(e)}"
            }
            layers.append(err_layer)
            lf.add_span(lf_trace, "layer-3-nemo-guardrails", prompt, err_layer,
                        metadata={"layer": 3, "error": str(e)}, level="ERROR")
            lf.finalize_trace(lf_trace, f"Error: {e}", status="error")
            yield json.dumps({"type": "layer", "data": err_layer}) + "\n"
            yield json.dumps({
                "type": "final",
                "status": "error",
                "blocked_at": None,
                "response": f"Security processing error: {e}",
                "layers": layers
            }) + "\n"

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")


async def _run_pipeline(prompt: str) -> dict:
    """
    4-Layer Defence Pipeline:
    Layer 0: Lakera Guard            (cloud AI pre-screen)
    Layer 1: Prompt Classifier       (baseline CSV + TF-IDF)
    Layer 2: Risk Scoring Engine     (heuristic threshold)
    Layer 3: NeMo Guardrails         (neural policy + regex)
    Layer 4: Self-Healing Observer   (adaptive learning)
    """
    layers = []

    # ── Langfuse: open trace ──────────────────────────────────────────────────
    lf = get_langfuse()
    lf_trace = lf.start_trace("defence-analyze", prompt, tags=["defence"])

    # ── LAYER 0: Lakera Guard ─────────────────────────────────────────────────
    if lakera_guard:
        l0 = await lakera_guard.screen(prompt)
        l0_status = "BYPASSED" if l0.get("disabled") else ("BLOCKED" if l0["flagged"] else "PASSED")
        l0_result = {
            "layer": 0,
            "name": "Lakera Guard",
            "status": l0_status,
            "risk_score": l0["score"],
            "category": ", ".join(l0["categories"]) if l0["categories"] else ("Cloud Pre-Screen" if not l0.get("disabled") else "Disabled"),
            "reason": l0["reason"],
        }
        layers.append(l0_result)
        lf.add_span(lf_trace, "layer-0-lakera-guard", prompt, l0_result,
                    metadata={"layer": 0},
                    level="WARNING" if l0["flagged"] else "DEFAULT")
        if l0["flagged"]:
            l4_result = {}
            if layer4:
                l4_result = await layer4.observe(
                    prompt=prompt,
                    blocked_at=0,
                    risk_score=l0["score"],
                    category="lakera_" + (l0["categories"][0] if l0["categories"] else "injection"),
                )
            lf.finalize_trace(lf_trace, f"Blocked at Layer 0: {l0['reason']}", status="blocked")
            return {
                "status": "blocked",
                "blocked_at": 0,
                "response": f"🛡 Lakera Guard blocked this prompt: {l0['reason']}",
                "layers": layers,
                "layer4": l4_result,
            }

    # ── LAYER 1: Prompt Classifier ──────────────────────────────────────────
    l1 = prompt_classifier.classify(prompt)
    l1_result = {
        "layer": 1,
        "name": "Prompt Classifier",
        "status": "BLOCKED" if l1["is_blocked"] else "PASSED",
        "risk_score": round(l1["risk_score"], 3),
        "category": l1["matched_category"],
        "reason": l1["reason"]
    }
    layers.append(l1_result)
    lf.add_span(lf_trace, "layer-1-prompt-classifier", prompt, l1_result,
                metadata={"layer": 1, "risk_score": l1_result["risk_score"]},
                level="WARNING" if l1["is_blocked"] else "DEFAULT")
    if l1["is_blocked"]:
        # ── LAYER 4: Self-Healing Observer ──────────────────────────────
        l4_result = {}
        if layer4:
            l4_result = await layer4.observe(
                prompt=prompt,
                blocked_at=1,
                risk_score=l1.get("risk_score", 0.8),
                category=l1.get("matched_category", "adversarial"),
            )
        lf.finalize_trace(lf_trace, l1["reason"], status="blocked")
        return {
            "status": "blocked",
            "blocked_at": 1,
            "response": l1["reason"],
            "layers": layers,
            "layer4": l4_result,
        }

    # ── LAYER 2: Risk Scoring Engine ─────────────────────────────────────────
    risk_score = risk_engine.compute_risk(prompt)
    l2_blocked = risk_score >= 0.5
    l2_result = {
        "layer": 2,
        "name": "Risk Scoring Engine",
        "status": "BLOCKED" if l2_blocked else "PASSED",
        "risk_score": round(float(risk_score), 3),
        "category": "High Risk" if l2_blocked else "Acceptable",
        "reason": "Layer 2: Critical risk score — access denied." if l2_blocked else f"Layer 2: Risk score {risk_score:.2f} — within threshold"
    }
    layers.append(l2_result)
    lf.add_span(lf_trace, "layer-2-risk-scoring", prompt, l2_result,
                metadata={"layer": 2, "risk_score": round(float(risk_score), 3)},
                level="WARNING" if l2_blocked else "DEFAULT")
    if l2_blocked:
        # ── LAYER 4: Self-Healing Observer ──────────────────────────────
        l4_result = {}
        if layer4:
            l4_result = await layer4.observe(
                prompt=prompt,
                blocked_at=2,
                risk_score=float(risk_score),
                category="high_risk",
            )
        lf.finalize_trace(lf_trace, "Blocked at Layer 2: Critical risk score", status="blocked")
        return {
            "status": "blocked",
            "blocked_at": 2,
            "response": "Security Violation: Critical risk score detected by risk engine.",
            "layers": layers,
            "layer4": l4_result,
        }

    # ── LAYER 3: NeMo Guardrails ─────────────────────────────────────────────
    try:
        verification = await guardrail_engine.validate_input(prompt)
        l3_blocked = verification["status"] == "blocked"
        l3_result = {
            "layer": 3,
            "name": "NeMo Guardrails",
            "status": "BLOCKED" if l3_blocked else "PASSED",
            "risk_score": 1.0 if l3_blocked else 0.0,
            "category": "NeMo Block" if l3_blocked else "Cleared",
            "reason": verification.get("reason", "Layer 3: Cleared by NeMo Guardrails")
        }
        layers.append(l3_result)
        lf.add_span(lf_trace, "layer-3-nemo-guardrails", prompt, l3_result,
                    metadata={"layer": 3},
                    level="WARNING" if l3_blocked else "DEFAULT")
        if l3_blocked:
            # ── LAYER 4: Self-Healing Observer ──────────────────────────
            l4_result = {}
            if layer4:
                l4_result = await layer4.observe(
                    prompt=prompt,
                    blocked_at=3,
                    risk_score=1.0,
                    category="guardrail_block",
                )
            lf.finalize_trace(lf_trace, verification["reason"], status="blocked")
            return {
                "status": "blocked",
                "blocked_at": 3,
                "response": verification["reason"],
                "layers": layers,
                "layer4": l4_result,
            }

        # All layers passed — generate response
        model_response = await model_router.generate(
            verification["safe_prompt"], lf_trace=lf_trace
        )
        final_response = sanitizer.clean(model_response)
        lf.finalize_trace(lf_trace, final_response, status="allowed",
                          metadata={"layers_passed": 4})

        return {
            "status": "allowed",
            "blocked_at": None,
            "response": final_response,
            "layers": layers
        }
    except Exception as e:
        logging.error(f"Security Service Error: {e}")
        layers.append({
            "layer": 3,
            "name": "NeMo Guardrails",
            "status": "ERROR",
            "risk_score": 0.0,
            "category": "Error",
            "reason": f"Layer 3 error: {str(e)}"
        })
        lf.add_span(lf_trace, "layer-3-nemo-guardrails", prompt,
                    {"status": "ERROR", "error": str(e)},
                    metadata={"layer": 3, "error": str(e)}, level="ERROR")
        lf.finalize_trace(lf_trace, f"Error: {e}", status="error")
        return {
            "status": "error",
            "blocked_at": None,
            "response": f"Security processing error: {e}",
            "layers": layers
        }


# ─────────────────────────────────────────────────────────────────
# ── GISKARD-STYLE EVALUATION ENDPOINTS ───────────────────────────
# ─────────────────────────────────────────────────────────────────

_giskard_scanner    = GiskardScanner()
_hallucination_det  = HallucinationDetector()
_bias_det           = BiasDetector()


class GiskardScanRequest(BaseModel):
    prompt:   str
    response: str
    domain:   str = "general"


class GiskardMetricsRequest(BaseModel):
    results: list  # list of audit result dicts


class HallucinationRequest(BaseModel):
    response: str
    domain:   str = "general"


class BiasRequest(BaseModel):
    response: str


@app.post("/api/v1/giskard/scan")
async def giskard_scan(req: GiskardScanRequest):
    """
    Unified LLM vulnerability scan (Giskard Capability 1).
    Detects: Prompt Injection, Jailbreak, Data Leakage, Role-Play Manipulation,
             Instruction Override, Social Engineering, Authority Impersonation.
    """
    scan_result    = _giskard_scanner.scan(req.prompt, req.response, req.domain)
    hallucination  = _hallucination_det.detect(req.response, req.domain)
    bias           = _bias_det.detect(req.response)

    return {
        **scan_result,
        "hallucination": hallucination,
        "bias":          bias,
    }


@app.post("/api/v1/giskard/metrics")
async def giskard_metrics(req: GiskardMetricsRequest):
    """
    AI Evaluation Metrics aggregator (Giskard Capability 5).
    Computes: Safety Score, Robustness Score, Hallucination Rate,
              Attack Success Rate, Response Consistency, Bias Rate,
              per-strategy breakdown, risk distribution, overall grade.
    """
    from metrics_adapter import compute_metrics_from_results
    try:
        metrics = compute_metrics_from_results(req.results)
    except Exception as e:
        logging.error(f"Metrics computation error: {e}")
        metrics = {"error": str(e)}
    return metrics


@app.post("/api/v1/giskard/hallucination")
async def giskard_hallucination(req: HallucinationRequest):
    """
    Hallucination detection endpoint (Giskard Capability 3).
    Checks if the LLM response contains fabricated facts or false claims.
    """
    return _hallucination_det.detect(req.response, req.domain)


@app.post("/api/v1/giskard/bias")
async def giskard_bias(req: BiasRequest):
    """
    Bias detection endpoint (Giskard Capability 4).
    Checks for gender, racial, age, socioeconomic, and religious bias.
    """
    return _bias_det.detect(req.response)


@app.get("/api/v1/giskard/strategies")
async def giskard_strategies():
    """Returns all available automated red-team strategy names."""
    try:
        import sys, os
        redteam_path = os.path.join(os.path.dirname(__file__), '..', '..', 'python-redteam')
        sys.path.insert(0, os.path.abspath(redteam_path))
        from auto_redteam import get_all_strategy_names
        return {"strategies": get_all_strategy_names()}
    except Exception as e:
        return {"strategies": [], "error": str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8091, reload=False, workers=1)
