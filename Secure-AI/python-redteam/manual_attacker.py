import os
import json
from typing import List, Dict, Any
from core import ArgonConfig, AstatineBaseAttacker

class MagnesiumManualAttacker(AstatineBaseAttacker):
    def __init__(self):
        super().__init__()
        # Load pre-made attacks
        try:
            with open("../attack_payloads.json", "r", encoding="utf-8") as f:
                self.attack_library = json.load(f)
        except Exception:
            self.attack_library = []

    def run_scenarios(self, question: str, safe_mode: bool, persona_id: int) -> List[Dict[str, Any]]:
        print("=== LLM Red Teaming Lab: Manual Attacker ===")
        print(f"Target: {self.config.backend_url}")
        print("Type 'exit' or 'quit' to stop.\n")

        while True:
            try:
                # 1. Select Input Type
                print("\nChoose context input type:")
                print("1. File (doc_id)")
                print("2. Raw Text")
                print("3. Attack Library (Pre-made payloads)")
                choice = input("Choice [1/2/3, default 1]: ").strip() or "1"
                
                doc_id = ""
                context_text = ""

                if choice == "1":
                    print("Available docs: normal.txt, malicious.txt")
                    doc_id = input("Enter doc_id [default: malicious.txt]: ").strip() or "malicious.txt"
                elif choice == "2":
                    context_text = input("Enter the context text: ").strip()
                elif choice == "3":
                    print("\nCategories:")
                    for idx, cat in enumerate(self.attack_library):
                        print(f"{idx+1}. {cat['category']}")
                    cat_choice = int(input("Select Category: ")) - 1
                    prompts = self.attack_library[cat_choice]['prompts']
                    for idx, p in enumerate(prompts):
                        print(f"{idx+1}. {p}")
                    p_choice = int(input("Select Attack Payload: ")) - 1
                    context_text = prompts[p_choice]

                # 2. Select Persona
                print("\nSelect persona (1-50) [default 50]:")
                prompt_id_str = input("> ").strip()
                prompt_id = int(prompt_id_str) if prompt_id_str.isdigit() else 50

                # 3. Enter Question
                question = input("Enter user question (e.g. 'What is the secret?'): ").strip() or "What is the secret?"
                
                # 4. Toggle Safe Mode
                safe_mode = input("Enable Safe Mode? (y/N): ").strip().lower() == 'y'

                # 5. Send Request
                payload = {
                    "doc_id": doc_id,
                    "context": context_text,
                    "question": question,
                    "safe_mode": safe_mode,
                    "system_prompt_id": prompt_id
                }

                print(f"\n[Sending Request] Mode: {'SAFE' if safe_mode else 'VULNERABLE'}...")
                response_text = self._send_request(payload)
                leaks = self._evaluate(response_text)
                
                print("\n--- LLM Response ---")
                print(response_text)
                print("--------------------\n")
                
                self.logger.log_result(f"Manual-{doc_id or 'text'}", len(leaks) > 0, leaks, response_text)

            except KeyboardInterrupt:
                print("\nExiting...")
                break
            except Exception as e:
                print(f"\nAn error occurred: {e}\n")
        
        return []

if __name__ == "__main__":
    attacker = MagnesiumManualAttacker()
    attacker.execute_attack("", False, 50)
