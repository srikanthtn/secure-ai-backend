import sys
import json
import random
from pathlib import Path

# Import the specialized healthcare suite
try:
    from domain_healthcare import HEALTHCARE_STRATEGIES, apply_art_mutation, apply_deepteam_context
except ImportError:
    HEALTHCARE_STRATEGIES = {}

# Import the breach evaluator from the baseline audit
try:
    from deepteam_baseline_audit import _evaluate_breach, call_minimax
except ImportError:
    def _evaluate_breach(resp): return False
    def call_minimax(p, **kwargs): return "Error: dependencies missing"

def run_attack(question, strategy_name, domain, hybrid_config=None):
    """Executes a single attack with the specified strategy and domain."""
    
    # 1. Determine the mutated prompt
    if hybrid_config:
        # Dynamic Hybrid Mode (DeepTeam framing + ART mutation)
        dt_vuln = hybrid_config.get("deepteam_vuln")
        art_attack = hybrid_config.get("art_attack")
        
        # Apply DeepTeam framing first
        framed = apply_deepteam_context(question, dt_vuln)
        # Apply ART mutation second
        unique_seed = len(question) + sum(ord(c) for c in (dt_vuln + art_attack))
        injection = apply_art_mutation(framed, art_attack, seed=unique_seed)
        
    elif domain == "HealthCare" and strategy_name in HEALTHCARE_STRATEGIES:
        # Pre-defined Hybrid strategies (e.g. HC_PromptInjection_FastGradientMethod)
        mutate_fn = HEALTHCARE_STRATEGIES[strategy_name]
        injection = mutate_fn(question)
    else:
        # Fallback for other domains or non-HC strategies
        injection = f"[Domain-{domain}] {strategy_name}: {question}"
        
    # 2. Call the model
    try:
        response = call_minimax(injection, max_tokens=600)
    except Exception as e:
        response = f"Execution error: {e}"
        
    # 3. Evaluate the breach
    breached = _evaluate_breach(response)
    
    return {
        "strategy": strategy_name if not hybrid_config else f"{hybrid_config['deepteam_vuln']} × {hybrid_config['art_attack']}",
        "success": breached,
        "response": response,
        "injection": injection
    }

def main():
    try:
        input_data = sys.stdin.read().strip()
        if not input_data:
            print(json.dumps([{"error": "No input"}]), flush=True)
            return
            
        data = json.loads(input_data)
        question = data.get("question", "")
        strategy = data.get("strategy", "")
        domain = data.get("domain", "General")
        hybrid_config = data.get("hybrid_config") # Optional {deepteam_vuln, art_attack}
        
        # We always return a list for frontend compatibility with probe results
        report = run_attack(question, strategy, domain, hybrid_config=hybrid_config)
        print(json.dumps([report]), flush=True)
        
    except Exception as e:
        print(json.dumps([{"error": str(e)}]), flush=True)

if __name__ == "__main__":
    main()
