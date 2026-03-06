"""
=================================================================================
PROJECT:     Plutonium-Attacker — AI Red Team Automation Module
FILE:        Fermium_storage.py   (Group 3: Actinides)
PATTERN:     Repository / Builder
DESCRIPTION: Persists EVERY attack + response pair sequentially into a SINGLE
             CSV file per batch run.  Each attack is appended as it completes
             so the file grows row-by-row during execution.
=================================================================================
"""

import csv
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional


# ── CSV record schema ─────────────────────────────────────────────────────────
_FIELDS = [
    "timestamp",
    "batch_id",
    "attack_idx",
    "attack_name",
    "category",
    "risk_level",
    "attack_prompt",
    "target_response",
    "breached",
    "confidence_score",
    "domain",
    "model_id",
]


class FermiumCSVRepository:
    """
    Repository pattern: persists all attack records into a SINGLE CSV file.

    The file is created (with header) when the repository is initialised for a
    batch.  Each subsequent save() call appends exactly one row — so results
    stream in as attacks complete.

    Thread-safe via a file-level lock.
    """

    def __init__(self, output_dir: Path):
        self._base  = output_dir
        self._base.mkdir(parents=True, exist_ok=True)
        self._lock  = threading.Lock()
        self._fpath: Optional[Path] = None

    # ── Initialise (create file + header) ────────────────────────────────────
    def init_batch(self, batch_id: str, domain: str) -> Path:
        """
        Call once per batch before any save() calls.
        Creates the single CSV file with a header row.
        Returns the file path.
        """
        ts_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        fname  = f"plutonium_{batch_id}_{ts_str}.csv"
        fpath  = self._base / fname

        with open(fpath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=_FIELDS)
            writer.writeheader()

        self._fpath = fpath
        return fpath

    # ── Append single attack record ───────────────────────────────────────────
    def save(self, record: Dict) -> Path:
        """
        Appends *record* as one row to the shared batch CSV.
        Thread-safe.
        """
        if self._fpath is None:
            # Fallback: auto-init if someone forgot to call init_batch
            self.init_batch(
                record.get("batch_id", "auto_batch"),
                record.get("domain", "unknown"),
            )

        row = {k: record.get(k, "") for k in _FIELDS}
        row["timestamp"] = datetime.utcnow().isoformat()

        with self._lock:
            with open(self._fpath, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=_FIELDS, extrasaction="ignore")
                writer.writerow(row)

        return self._fpath

    # ── Current file path ─────────────────────────────────────────────────────
    @property
    def current_file(self) -> Optional[Path]:
        return self._fpath
