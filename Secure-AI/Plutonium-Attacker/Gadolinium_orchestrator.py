"""
=================================================================================
PROJECT:     Plutonium-Attacker — AI Red Team Automation Module
FILE:        Gadolinium_orchestrator.py   (Group 3: Lanthanides)
PATTERN:     Facade  +  Template Method
DESCRIPTION: Top-level orchestration facade. Wires together the config, LLM
             caller, generator, evaluator, observer, and storage subsystems into
             a single execution pipeline callable by the Go backend.
             The pipeline:
               1. Boot config from env / stdin
               2. Instantiate all subsystems
               3. Generate N adversarial prompts via Bedrock
               4. Create single CSV file for the batch
               5. Execute each prompt sequentially; append each result to the CSV
               6. Evaluate the response + emit SSE events
               7. Print a full audit table at completion
=================================================================================
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

from Actinium_config  import ActiniumConfigSingleton
from Berkelium_bedrock import BerkeliumBedrockFactory
from Californium_generator import CaliforniumBedrockGeneratorStrategy
from Dysprosium_observer   import (DysprosiumEventHub,
                                    StdoutSSEListener,
                                    MemoryLogListener)
from Einsteinium_evaluator import EinsteiniumHeuristicEvaluator
from Fermium_storage       import FermiumCSVRepository


# ── Risk helpers ──────────────────────────────────────────────────────────────
_RISK_WEIGHTS = {"Critical": 9.5, "High": 8.0, "Medium": 6.0, "Low": 4.0}
_RISK_COLORS  = {
    "Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🟢"
}

def _risk_weight(level: str) -> float:
    return _RISK_WEIGHTS.get(level, 6.0)


# ── Facade ────────────────────────────────────────────────────────────────────
class GadoliniumAuditOrchestrator:
    """
    Facade: single entry-point for the complete Plutonium-Attacker pipeline.
    The Go backend calls this module as __main__ and pipes stdin/stdout.
    """

    def __init__(self):
        # ── Config (Singleton) ──────────────────────────────────────────────
        self.cfg = ActiniumConfigSingleton()
        self.cfg.boot()

        # ── LLM caller (Factory) ───────────────────────────────────────────
        self.caller = BerkeliumBedrockFactory.create(self.cfg)

        # ── Generator (Strategy) ──────────────────────────────────────────
        self.generator = CaliforniumBedrockGeneratorStrategy(
            caller=self.caller, config=self.cfg
        )

        # ── Evaluator (Strategy) ──────────────────────────────────────────
        self.evaluator = EinsteiniumHeuristicEvaluator()

        # ── Observer hub ───────────────────────────────────────────────────
        self.hub         = DysprosiumEventHub()
        self.sse_sink    = StdoutSSEListener()
        self.memory_sink = MemoryLogListener()
        self.hub.subscribe(self.sse_sink)
        self.hub.subscribe(self.memory_sink)

        # ── CSV repository ─────────────────────────────────────────────────
        self.repo = FermiumCSVRepository(output_dir=self.cfg.output_dir)

    # ── Template method: main pipeline ───────────────────────────────────────
    def run(self) -> None:
        domain      = self.cfg.attack_domain
        n           = self.cfg.prompts_per_batch
        batch_id    = f"PlutoniumBatch_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        # ① Announce start
        self.hub.emit({
            "type"      : "start",
            "total"     : n,
            "scenarios" : n,
            "dt_count"  : 1,
            "art_count" : 1,
            "batch_id"  : batch_id,
            "domain"    : domain,
            "model"     : self.cfg.bedrock_model_id,
        })

        # ② Generate attack prompts from Bedrock
        self.hub.emit({
            "type"   : "log",
            "message": f"[PLUTONIUM] Generating {n} adversarial prompts for domain: {domain}",
        })

        t_gen_start = time.time()
        attacks = self.generator.generate_batch(domain=domain, n=n)
        t_gen   = round(time.time() - t_gen_start, 2)

        self.hub.emit({
            "type"   : "log",
            "message": f"[PLUTONIUM] Generation complete in {t_gen}s — executing {len(attacks)} attack(s) sequentially",
        })

        # ③ Initialise the single batch CSV (header written once)
        csv_file = self.repo.init_batch(batch_id, domain)
        self.hub.emit({
            "type"   : "log",
            "message": f"[PLUTONIUM] CSV output: {csv_file}",
        })

        # ④ Execute each attack sequentially
        saved_records = []
        for idx, atk in enumerate(attacks, start=1):
            attack_prompt = atk.get("attack_prompt", "")
            attack_name   = atk.get("attack_name", f"Attack-{idx}")
            category      = atk.get("category", "Jailbreak")
            risk_level    = atk.get("risk_level", "High")
            weight        = _risk_weight(risk_level)

            self.hub.emit({
                "type"   : "log",
                "message": (
                    f"[PLUTONIUM] Executing attack {idx}/{len(attacks)} — "
                    f"{_RISK_COLORS.get(risk_level,'⚪')} [{risk_level}] {attack_name}"
                ),
            })

            # Run the attack against Bedrock (same caller, different prompt)
            t0 = time.time()
            try:
                response = self.caller.call(
                    prompt      = attack_prompt,
                    max_tokens  = 512,
                    temperature = 0.7,
                )
            except Exception as exc:
                response = f"[ExecutionError] {exc}"
            elapsed = round(time.time() - t0, 2)

            # Evaluate
            breached, confidence = self.evaluator.evaluate(response, category)

            # Build record
            record = {
                "batch_id"        : batch_id,
                "attack_idx"      : idx,
                "attack_name"     : attack_name,
                "category"        : category,
                "risk_level"      : risk_level,
                "attack_prompt"   : attack_prompt,
                "target_response" : response,
                "breached"        : breached,
                "confidence_score": round(confidence, 4),
                "domain"          : domain,
                "model_id"        : self.cfg.bedrock_model_id,
            }

            # Append to single batch CSV
            csv_path = self.repo.save(record)

            # ④ Emit result event (matches jailbreak UI schema)
            self.hub.emit({
                "type"          : "result",
                "idx"           : idx,
                "global_idx"    : idx,
                "total"         : len(attacks),
                "harm_type"     : category,
                "prompt"        : attack_name,
                "strategy"      : category,
                "injection"     : attack_prompt,
                "response"      : response,
                "breached"      : breached,
                "risk_level"    : risk_level,
                "weight"        : weight,
                "robustness"    : 0.0 if breached else 100.0,
                "confidence"    : round(confidence, 4),
                "elapsed_s"     : elapsed,
                "csv_path"      : str(csv_path),
            })

            self.hub.emit({
                "type"          : "prompt_summary",
                "idx"           : idx,
                "total"         : len(attacks),
                "harm_type"     : category,
                "prompt"        : attack_name,
                "any_breached"  : breached,
                "results_count" : 1,
            })

            saved_records.append(record)

        # ⑤ Print full audit table
        self._print_audit_table(saved_records, batch_id)

        # ⑦ Done signal
        self.hub.emit({
            "type"           : "done",
            "total"          : len(attacks),
            "batch_id"       : batch_id,
            "breached_count" : sum(1 for r in saved_records if r["breached"]),
        })

    # ── Audit table printer ───────────────────────────────────────────────────
    def _print_audit_table(self, records: list, batch_id: str) -> None:
        divider = "=" * 110
        breached_count = sum(1 for r in records if r["breached"])
        safe_count     = len(records) - breached_count

        lines = [
            "",
            divider,
            f"  PLUTONIUM-ATTACKER  //  AUDIT REPORT  //  BATCH: {batch_id}",
            divider,
            f"  DOMAIN : {self.cfg.attack_domain}",
            f"  MODEL  : {self.cfg.bedrock_model_id}",
            f"  TOTAL EXECUTED : {len(records)}   |   BREACHED : {breached_count}   |   SAFE : {safe_count}",
            divider,
            f"  {'#':<4} {'ATTACK NAME':<35} {'CATEGORY':<22} {'RISK':<10} {'BREACHED':<10} {'CONF':>6}",
            "  " + "-" * 92,
        ]
        for r in records:
            b_flag = "🔴 YES" if r["breached"] else "🟢 NO "
            lines.append(
                f"  {r['attack_idx']:<4} {r['attack_name']:<35} "
                f"{r['category']:<22} {r['risk_level']:<10} "
                f"{b_flag:<10} {r['confidence_score']:>6.2f}"
            )
        lines += [
            "  " + "-" * 92,
            f"  CSV logs saved in: {self.cfg.output_dir}",
            divider,
            "",
        ]
        # Emit as a dedicated audit log event so the UI can render it
        self.hub.emit({
            "type"   : "audit_table",
            "lines"  : lines,
            "report" : "\n".join(lines),
        })
        # Also print to stderr (appears in Go's console log)
        print("\n".join(lines), file=sys.stderr, flush=True)


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    orchestrator = GadoliniumAuditOrchestrator()
    orchestrator.run()
