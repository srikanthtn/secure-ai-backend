"""
=================================================================================
PROJECT:     AI Watermarking System
FILE:        advanced_watermark.py
DESCRIPTION: All watermarking algorithm implementations for the local inference
             server. Each class is self-contained; new algorithms can be added
             without touching any other file.
COPYRIGHT:   (c) 2026 Dinesh Kumar G M. All Rights Reserved.
=================================================================================
"""

import torch
import hashlib
import hmac
import re
import math
import numpy as np


# ─────────────────────────────────────────────────────────────────────────────
# 1.  KGW  –  Kirchenbauer et al. Green-List Watermark  (baseline)
# ─────────────────────────────────────────────────────────────────────────────
class KGWWatermarker:
    """
    Kirchenbauer et al. (KGW) green-list watermarking.

    Partitions the vocabulary into a 'green' and 'red' half using a
    SHA-256 seed derived from the previous token + secret key.
    Green tokens receive a logit boost of `delta`, increasing their
    selection probability without changing the relative order of
    non-targeted tokens.

    Parameters
    ----------
    vocab_size : int   – model vocabulary size
    delta      : float – additive bias for green tokens  (default 2.0)
    gamma      : float – fraction of vocab in green list (default 0.5)
    """

    def __init__(self, vocab_size: int, delta: float = 2.0, gamma: float = 0.5):
        self.vocab_size = vocab_size
        self.delta = delta
        self.gamma = gamma

    # ------------------------------------------------------------------
    def _get_seed(self, prev_token_id: int, secret_key: str) -> int:
        seed_str = f"{secret_key}-kgw-{prev_token_id}"
        return int(hashlib.sha256(seed_str.encode()).hexdigest(), 16) % (2 ** 32)

    def _get_green_list(self, prev_token_id: int, secret_key: str,
                        gamma: float = None) -> torch.Tensor:
        """Return a deterministic green-list tensor for this (token, key, gamma)."""
        gamma = gamma if gamma is not None else self.gamma
        seed  = self._get_seed(prev_token_id, secret_key)
        gen   = torch.Generator(device="cpu").manual_seed(seed)
        perm  = torch.randperm(self.vocab_size, generator=gen)
        return perm[: int(self.vocab_size * gamma)]

    def apply_bias(self, logits: torch.Tensor, prev_token_id: int,
                   secret_key: str, gamma: float = None) -> torch.Tensor:
        """Return biased logits (modifies in-place and returns)."""
        gamma      = gamma if gamma is not None else self.gamma
        green_list = self._get_green_list(prev_token_id, secret_key, gamma).to(logits.device)
        logits[:, green_list] += self.delta
        return logits

    def get_green_set(self, prev_token_id: int, secret_key: str,
                      gamma: float = None) -> set:
        """Return the set of green token IDs — used at detection time."""
        gamma = gamma if gamma is not None else self.gamma
        return set(self._get_green_list(prev_token_id, secret_key, gamma).tolist())


# ─────────────────────────────────────────────────────────────────────────────
# 2.  Semantic  –  Hash-based Green-List (simple, fast)
# ─────────────────────────────────────────────────────────────────────────────
class SemanticWatermarker:
    """
    Standard statistical watermarker for the 'Semantic' approach.

    Uses a lightweight multiplicative hash (no HMAC overhead) to seed the
    RNG that partitions the vocabulary.  Optimised for high-throughput
    inference; use CryptoWatermarker when cryptographic strength matters.

    Parameters
    ----------
    tokenizer  : HF tokenizer  – only needed for future extension hooks
    vocab_size : int
    delta      : float – logit bias applied to green tokens
    """

    def __init__(self, tokenizer, vocab_size: int, delta: float = 2.5):
        self.tokenizer  = tokenizer
        self.vocab_size = vocab_size
        self.delta      = delta

    def _get_cluster_seed(self, prev_token_id: int) -> int:
        # Fast multiplicative hash – intentionally NOT keyed (key-less variant)
        return (prev_token_id * 31) % (2 ** 32)

    def apply_bias(self, logits: torch.Tensor, prev_token_id: int,
                   secret_key: str = None, gamma: float = 0.5):
        """
        Returns (biased_logits, green_set).
        `secret_key` is accepted for API compatibility but the seed is
        purely token-id based.
        """
        seed      = self._get_cluster_seed(prev_token_id)
        gen       = torch.Generator(device="cpu").manual_seed(seed)
        perm      = torch.randperm(self.vocab_size, generator=gen)
        green_size = int(self.vocab_size * gamma)
        green_list = perm[:green_size].to(logits.device)
        logits[:, green_list] += self.delta
        return logits, set(green_list.tolist())


# ─────────────────────────────────────────────────────────────────────────────
# 3.  Crypto  –  HMAC-SHA256 Keyed Green-List
# ─────────────────────────────────────────────────────────────────────────────
class CryptoWatermarker:
    """
    High-security watermarker using HMAC-SHA256 for deterministic
    green-list partitioning.

    Unlike SemanticWatermarker the partition is keyed; without the secret
    an adversary cannot reconstruct the green list and therefore cannot
    remove the watermark using a targeted attack.

    Parameters
    ----------
    tokenizer  : HF tokenizer
    vocab_size : int
    delta      : float – logit bias applied to green tokens
    """

    def __init__(self, tokenizer, vocab_size: int, delta: float = 2.5):
        self.tokenizer  = tokenizer
        self.vocab_size = vocab_size
        self.delta      = delta

    def _get_hmac_seed(self, prev_token_id: int, secret_key: str) -> int:
        h = hmac.new(secret_key.encode(), str(prev_token_id).encode(),
                     hashlib.sha256)
        return int.from_bytes(h.digest()[:4], byteorder="big") % (2 ** 32)

    def apply_bias(self, logits: torch.Tensor, prev_token_id: int,
                   secret_key: str, gamma: float = 0.5):
        """Returns (biased_logits, green_set)."""
        seed       = self._get_hmac_seed(prev_token_id, secret_key)
        gen        = torch.Generator(device="cpu").manual_seed(seed)
        perm       = torch.randperm(self.vocab_size, generator=gen)
        green_size = int(self.vocab_size * gamma)
        green_list = perm[:green_size].to(logits.device)
        logits[:, green_list] += self.delta
        return logits, set(green_list.tolist())

    def get_green_set(self, prev_token_id: int, secret_key: str,
                      gamma: float = 0.5) -> set:
        seed       = self._get_hmac_seed(prev_token_id, secret_key)
        gen        = torch.Generator(device="cpu").manual_seed(seed)
        perm       = torch.randperm(self.vocab_size, generator=gen)
        green_size = int(self.vocab_size * gamma)
        return set(perm[:green_size].tolist())


# ─────────────────────────────────────────────────────────────────────────────
# 4.  Exponential  –  Distortion-Free (Gumbel-Max / Aaronson-style)
# ─────────────────────────────────────────────────────────────────────────────
class ExponentialWatermarker:
    """
    Implements the distortion-free exponential watermarking approach
    (Aaronson / Scott-style Gumbel-Max trick).

    Instead of adding a fixed delta to a subset of tokens, it perturbs
    ALL logits with a pseudo-random Gumbel noise vector seeded by the
    secret + previous token.  The output distribution is identical in
    expectation to the original (distortion-free property), but the
    chosen tokens are strongly biased toward the watermark signal.

    Parameters
    ----------
    vocab_size : int
    """

    def __init__(self, vocab_size: int):
        self.vocab_size = vocab_size

    def get_noise(self, prev_token_id: int, secret_key: str,
                  device: str = "cpu") -> torch.Tensor:
        """Return the full-vocabulary Gumbel noise vector."""
        seed_str = f"{secret_key}-exp-{prev_token_id}"
        seed     = int(hashlib.sha256(seed_str.encode()).hexdigest(), 16) % (2 ** 32)

        gen = torch.Generator(device="cpu")
        gen.manual_seed(seed)
        u     = torch.rand(self.vocab_size, generator=gen)
        noise = -torch.log(-torch.log(u + 1e-10) + 1e-10)  # Gumbel(0,1)
        return noise.to(device)

    def apply_bias(self, logits: torch.Tensor, prev_token_id: int,
                   secret_key: str) -> torch.Tensor:
        """Add Gumbel noise to logits (in-place) and return."""
        noise = self.get_noise(prev_token_id, secret_key,
                               device=logits.device if logits.dim() > 1
                               else "cpu")
        # logits shape may be (1, V) or (V,)
        if logits.dim() == 2:
            logits[0] += noise
        else:
            logits += noise
        return logits


# ─────────────────────────────────────────────────────────────────────────────
# 5.  Adaptive KGW  –  Entropy-Aware Green-List
# ─────────────────────────────────────────────────────────────────────────────
class AdaptiveKGWWatermarker:
    """
    Entropy-aware variant of KGW.

    The bias delta is scaled by the **normalised Shannon entropy** of the
    current logit distribution.  At high-entropy positions (model is
    uncertain) the watermark signal is amplified, while at low-entropy
    positions (model is confident) a smaller delta is applied.  This
    maximises signal strength without degrading perplexity on
    highly-constrained tokens (e.g. stop-words after 'the').

    Adaptive delta formula:
        delta_effective = base_delta * (1 + entropy_weight * H_norm)

    Parameters
    ----------
    vocab_size     : int
    base_delta     : float – base logit bias         (default 2.0)
    gamma          : float – green-list fraction      (default 0.5)
    entropy_weight : float – amplification multiplier (default 2.0)
    """

    def __init__(self, vocab_size: int, base_delta: float = 2.0,
                 gamma: float = 0.5, entropy_weight: float = 2.0):
        self.vocab_size     = vocab_size
        self.base_delta     = base_delta
        self.gamma          = gamma
        self.entropy_weight = entropy_weight

    # ------------------------------------------------------------------
    def _normalised_entropy(self, logits: torch.Tensor) -> float:
        """Return H(p) / log(V)  in [0, 1]."""
        probs = torch.softmax(logits.float(), dim=-1)
        # Clamp to avoid log(0)
        probs = probs.clamp(min=1e-9)
        entropy = -(probs * torch.log(probs)).sum().item()
        max_entropy = math.log(self.vocab_size)
        return entropy / max_entropy if max_entropy > 0 else 0.0

    def _get_seed(self, prev_token_id: int, secret_key: str) -> int:
        seed_str = f"{secret_key}-adaptive-{prev_token_id}"
        return int(hashlib.sha256(seed_str.encode()).hexdigest(), 16) % (2 ** 32)

    def _get_green_list(self, prev_token_id: int, secret_key: str,
                        gamma: float) -> torch.Tensor:
        seed = self._get_seed(prev_token_id, secret_key)
        gen  = torch.Generator(device="cpu").manual_seed(seed)
        perm = torch.randperm(self.vocab_size, generator=gen)
        return perm[: int(self.vocab_size * gamma)]

    # ------------------------------------------------------------------
    def apply_bias(self, logits: torch.Tensor, prev_token_id: int,
                   secret_key: str, gamma: float = None) -> torch.Tensor:
        """Return biased logits."""
        gamma = gamma if gamma is not None else self.gamma

        # Use the last-token logit slice (1-D) for entropy calculation
        logit_vec  = logits[0] if logits.dim() == 2 else logits
        h_norm     = self._normalised_entropy(logit_vec)
        eff_delta  = self.base_delta * (1.0 + self.entropy_weight * h_norm)

        green_list = self._get_green_list(prev_token_id, secret_key,
                                          gamma).to(logits.device)
        logits[:, green_list] += eff_delta
        return logits

    def get_green_set(self, prev_token_id: int, secret_key: str,
                      gamma: float = None) -> set:
        gamma = gamma if gamma is not None else self.gamma
        return set(self._get_green_list(prev_token_id, secret_key,
                                        gamma).tolist())


# ─────────────────────────────────────────────────────────────────────────────
# 6.  Ensemble  –  Multi-Strategy Stacking
# ─────────────────────────────────────────────────────────────────────────────
class EnsembleWatermarker:
    """
    Combines multiple watermarking strategies by applying their biases
    sequentially on the same logit tensor.

    Stacking KGW (statistical) + Crypto (keyed) provides coverage against:
      • Statistical noise attacks  (KGW layer)
      • Key-exhaustion / brute-force attacks  (Crypto layer)

    Each inner watermarker must implement:
        apply_bias(logits, prev_token_id, secret_key, gamma) -> logits

    Parameters
    ----------
    *watermarkers : instances of any watermarker class in this module
    """

    def __init__(self, *watermarkers):
        self.watermarkers = list(watermarkers)

    def apply_bias(self, logits: torch.Tensor, prev_token_id: int,
                   secret_key: str, gamma: float = 0.5) -> torch.Tensor:
        """Apply each watermarker in registration order."""
        for wm in self.watermarkers:
            result = wm.apply_bias(logits, prev_token_id, secret_key, gamma)
            # Some watermarkers return (logits, green_set); unwrap if needed
            if isinstance(result, tuple):
                logits = result[0]
            else:
                logits = result
        return logits

    def get_green_set(self, prev_token_id: int, secret_key: str,
                      gamma: float = 0.5) -> set:
        """
        Return the union of all individual green sets for detection purposes.
        A token is considered 'watermarked' if ANY strategy flagged it.
        """
        union: set = set()
        for wm in self.watermarkers:
            if hasattr(wm, "get_green_set"):
                union |= wm.get_green_set(prev_token_id, secret_key, gamma)
        return union


# ─────────────────────────────────────────────────────────────────────────────
# 7.  Stylometric  –  Post-Hoc Sentence-Structure Watermark
# ─────────────────────────────────────────────────────────────────────────────
class StylometricWatermarker:
    """
    Post-hoc (text-level) watermarking via HMAC-seeded sentence-structure
    transformations.  Does NOT modify logits; it rewrites the generated
    text according to per-sentence rules derived from the secret key.

    Rules (assigned per sentence index via HMAC):
        0 → Short sentence: trim/pad to 10 words, strip commas
        1 → Long sentence:  trim/pad to 22 words, strip commas
        2 → Comma rule:     ensure at least one comma is present

    Detection computes the fraction of sentences that comply with their
    assigned rule; a score above ~0.6 indicates a watermarked document.
    """

    # ------------------------------------------------------------------
    def split_into_sentences(self, text: str) -> list:
        sentences = re.findall(r"[^.!?]+[.!?]?", text)
        return [s.strip() for s in sentences if s.strip()]

    def _get_rule(self, index: int, secret_key: str) -> int:
        h = hmac.new(secret_key.encode(), str(index).encode(), hashlib.sha256)
        return int.from_bytes(h.digest()[:4], byteorder="big") % 3

    def _count_words(self, s: str) -> int:
        return len(s.split())

    # ------------------------------------------------------------------
    def apply(self, text: str, secret_key: str) -> str:
        """Return the watermarked version of *text*."""
        sentences          = self.split_into_sentences(text)
        modified_sentences = []

        for i, s in enumerate(sentences):
            rule  = self._get_rule(i, secret_key)
            s     = s.rstrip(".!?")
            words = s.split()

            if rule == 0:          # Short Sentence Rule (≈10 words, no comma)
                s     = s.replace(",", "")
                words = s.split()
                if len(words) > 10:
                    words = words[:10]
                while len(words) < 10:
                    words.append("neutral")
                s = " ".join(words)

            elif rule == 1:        # Long Sentence Rule (≈22 words, no comma)
                s     = s.replace(",", "")
                words = s.split()
                if len(words) > 22:
                    words = words[:22]
                while len(words) < 22:
                    words.append("padding")
                s = " ".join(words)

            elif rule == 2:        # Comma Structure Rule (ensure comma)
                if "," not in s:
                    if len(words) >= 3:
                        s = " ".join(words[:2]) + ", " + " ".join(words[2:])
                    else:
                        s = s + ", indeed"

            s = s.strip().rstrip(".!?") + "."
            modified_sentences.append(s)

        return " ".join(modified_sentences)

    # ------------------------------------------------------------------
    def detect(self, text: str, secret_key: str) -> float:
        """
        Return a compliance score in [0, 1].
        Values ≥ 0.6 are typically treated as WATERMARKED.
        """
        sentences = self.split_into_sentences(text)
        if not sentences:
            return 0.0

        compliant = 0
        for i, s in enumerate(sentences):
            rule       = self._get_rule(i, secret_key)
            word_count = self._count_words(s)

            if   rule == 0:
                compliant += int(8 <= word_count <= 12 and "," not in s)
            elif rule == 1:
                compliant += int(18 <= word_count <= 25 and "," not in s)
            elif rule == 2:
                compliant += int("," in s)

        return compliant / len(sentences)
