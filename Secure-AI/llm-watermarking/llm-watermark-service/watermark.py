# watermark.py

import torch
import hashlib


def _compute_seed(prev_token_id: int, secret_key: int) -> int:
    """
    Deterministically compute seed from previous token and secret key.
    """
    seed_str = f"{secret_key}-{prev_token_id}"
    digest = hashlib.sha256(seed_str.encode()).hexdigest()
    return int(digest, 16) % (2**32)


def get_green_list(
    prev_token_id: int,
    vocab_size: int,
    secret_key: int,
    gamma: float = 0.5,
    device: torch.device = torch.device("cpu"),
):
    """
    Generate deterministic green list for given previous token.
    """
    seed = _compute_seed(prev_token_id, secret_key)

    gen = torch.Generator(device=device)
    gen.manual_seed(seed)

    perm = torch.randperm(vocab_size, generator=gen, device=device)

    green_size = int(vocab_size * gamma)
    green_list = perm[:green_size]

    return green_list


def apply_watermark_bias(
    logits: torch.FloatTensor,
    green_list: torch.LongTensor,
    delta: float = 1.0,
):
    """
    Apply watermark bias to logits before softmax.
    """
    logits[:, green_list] += delta
    return logits