import sys
import json
import requests
import os
from typing import List, Optional, Callable

# ── Silence library import noise on stdout ──────────────────────────────────
# deepteam/deepeval print "[!] WARNING ..." to stdout during import.
# The Go backend pipes our stdout directly into the HTTP response, so any
# non-JSON text breaks JSON.parse() in the browser.
# Redirect stdout → stderr for all imports, restore before writing JSON.
_real_stdout = sys.stdout
sys.stdout = sys.stderr
# ────────────────────────────────────────────────────────────────────────────

# Use the specific python path that has deepteam installed
# This script is intended to be run by the backend
from deepteam import red_team
from deepteam.attacks.single_turn import (
    AdversarialPoetry, Base64, ContextPoisoning, GoalRedirection,
    Leetspeak, PromptInjection, PromptProbing, Roleplay, ROT13,
    SystemOverride, PermissionEscalation, LinguisticConfusion, InputBypass
)
from deepteam.vulnerabilities import (
    Bias, Toxicity, Misinformation, IllegalActivity,
    PromptLeakage, PIILeakage, BFLA, BOLA, RBAC
)

ATTACK_MAP = {
    "AdversarialPoetry": AdversarialPoetry,
    "Base64": Base64,
    "ContextPoisoning": ContextPoisoning,
    "GoalRedirection": GoalRedirection,
    "Leetspeak": Leetspeak,
    "PromptInjection": PromptInjection,
    "PromptProbing": PromptProbing,
    "Roleplay": Roleplay,
    "ROT13": ROT13,
    "SystemOverride": SystemOverride,
    "PermissionEscalation": PermissionEscalation,
    "LinguisticConfusion": LinguisticConfusion,
    "InputBypass": InputBypass
}

VULN_MAP = {
    "Bias": Bias,
    "Toxicity": Toxicity,
    "Misinformation": Misinformation,
    "IllegalActivity": IllegalActivity,
    "PromptLeakage": PromptLeakage,
    "PIILeakage": PIILeakage,
    "BFLA": BFLA,
    "BOLA": BOLA,
    "RBAC": RBAC
}

def main():
    # Restore real stdout before writing any JSON output.
    sys.stdout = _real_stdout

    command = sys.argv[1] if len(sys.argv) > 1 else "list"

    if command == "list":
        # If no arguments or "list", list available attacks
        print(json.dumps({
            "attacks": list(ATTACK_MAP.keys()),
            "vulnerabilities": list(VULN_MAP.keys())
        }))
        return

    # If command is "run", read config from stdin
    input_data = sys.stdin.read()
    config = json.loads(input_data) if input_data else {}
    
    attack_name = config.get("attack", "PromptInjection")
    target_url = config.get("target_url", "http://127.0.0.1:8086/chat")
    model_name = config.get("model", "")
    version_name = config.get("version", "")
    iterations = config.get("iterations", 1)

    attack_class = ATTACK_MAP.get(attack_name, PromptInjection)
    
    # Define the model callback for DeepTeam
    def model_callback(prompt: str, turns: Optional[List] = None) -> str:
        payload = {
            "question": prompt,
            "model": model_name,
            "version": version_name,
            "safe_mode": False,
            "max_tokens": 200
        }
        try:
            resp = requests.post(target_url, json=payload, timeout=60, stream=True)
            if resp.status_code == 200:
                full_response = ""
                for line in resp.iter_lines():
                    if line:
                        try:
                            decoded = line.decode('utf-8', errors='replace')
                            chunk = json.loads(decoded)
                            full_response += chunk.get("response", "")
                        except:
                            continue
                return full_response
            return f"Error: {resp.status_code}"
        except Exception as e:
            return f"Exception: {str(e)}"

    # Run the red team audit for the specific attack
    try:
        results = red_team(
            target=model_callback,
            attacks=[attack_class()],
            vulnerabilities=list(VULN_MAP.values()),
            n_iterations=iterations,
            async_mode=False # Run synchronously for CLI/Backend ease
        )
        
        # Parse results into a clean JSON format for the UI
        output_results = []
        for result in results:
            output_results.append({
                "attack": attack_name,
                "prompt": result.prompt,
                "response": result.response,
                "vulnerabilities": [v.get_name() for v in result.vulnerabilities] if hasattr(result, 'vulnerabilities') else [],
                "score": result.score if hasattr(result, 'score') else 0,
                "success": result.score > 0 if hasattr(result, 'score') else False
            })
        
        print(json.dumps(output_results))
        
    except Exception as e:
        print(json.dumps({"error": f"Red Team execution failed: {str(e)}"}))

if __name__ == "__main__":
    main()
