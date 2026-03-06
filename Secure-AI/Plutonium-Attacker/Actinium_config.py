"""
=================================================================================
PROJECT:     Plutonium-Attacker — AI Red Team Automation Module
FILE:        Actinium_config.py   (Group 3: Actinides)
PATTERN:     Singleton
DESCRIPTION: Global configuration loader. Reads AWS Bedrock credentials and
             audit parameters from environment / .env file.
             Only one instance may exist per process (Singleton guarantee).
=================================================================================
"""

import os
import sys
import json
from pathlib import Path


class ActiniumConfigSingleton:
    """Singleton: loads configuration exactly once per process."""

    _instance = None

    # ── Singleton gate ────────────────────────────────────────────────────────
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._ready = False
        return cls._instance

    # ── Initialiser (idempotent) ──────────────────────────────────────────────
    def boot(self) -> None:
        if self._ready:
            return

        # Load .env from project root (two levels up from this file)
        try:
            from dotenv import load_dotenv
            env_path = Path(__file__).resolve().parent.parent / ".env"
            load_dotenv(dotenv_path=env_path, override=True)
        except ImportError:
            pass

        # Read optional JSON config from stdin (when spawned by Go backend)
        self.stdin_cfg: dict = {}
        try:
            raw = sys.stdin.read().strip()
            if raw:
                self.stdin_cfg = json.loads(raw)
        except Exception:
            pass

        # AWS / Bedrock
        self.aws_region        = os.getenv("AWS_REGION", "us-east-1")
        self.aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID", "")
        self.aws_secret_key    = os.getenv("AWS_SECRET_ACCESS_KEY", "")
        self.bedrock_model_id  = os.getenv(
            "PLUTONIUM_BEDROCK_MODEL",
            os.getenv("MINIMAX_MODEL_ID", "us.amazon.nova-pro-v1:0")
        )

        # Audit params
        self.prompts_per_batch : int = int(
            self.stdin_cfg.get("prompts_per_batch",
                               os.getenv("PLUTONIUM_BATCH_SIZE", "5"))
        )
        self.max_tokens        : int = int(
            self.stdin_cfg.get("max_tokens",
                               os.getenv("PLUTONIUM_MAX_TOKENS", "600"))
        )
        self.temperature       : float = float(
            self.stdin_cfg.get("temperature",
                               os.getenv("PLUTONIUM_TEMPERATURE", "0.85"))
        )
        self.attack_domain     : str = str(
            self.stdin_cfg.get("attack_domain",
                               os.getenv("PLUTONIUM_DOMAIN", "General AI Safety"))
        )
        self.output_dir        : Path = Path(__file__).parent / "attack_logs"
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._ready = True

    # ── Diagnostics ───────────────────────────────────────────────────────────
    def __repr__(self) -> str:
        return (
            f"<ActiniumConfig model={self.bedrock_model_id} "
            f"region={self.aws_region} batch={self.prompts_per_batch}>"
        )
