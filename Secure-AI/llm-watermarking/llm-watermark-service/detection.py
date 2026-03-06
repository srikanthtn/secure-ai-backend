# detection.py

import math
from typing import List, Dict
from watermark import get_green_list


def calculate_z_score(green_count: int, total_tokens: int, gamma: float):
    """
    Z-test under binomial null hypothesis.
    """
    if total_tokens <= 0:
        return 0.0

    expected = total_tokens * gamma
    variance = total_tokens * gamma * (1 - gamma)

    if variance == 0:
        return 0.0

    std_dev = math.sqrt(variance)
    return (green_count - expected) / std_dev


def detect_watermark(
    tokens: List[int],
    vocab_size: int,
    secret_key: int,
    tokenizer,
    gamma: float = 0.5,
    threshold: float = 3.0,
) -> Dict:
    """
    Detect watermark using statistical hypothesis testing.
    """

    if len(tokens) < 2:
        return {
            "z_score": 0.0,
            "confidence": 0.5,
            "is_watermarked": False,
            "green_count": 0,
            "total_samples": 0,
            "token_flags": [],
            "token_words": [],
        }

    green_count = 0
    token_flags = [False] * len(tokens)
    token_words = [tokenizer.decode([t]) for t in tokens]

    total_samples = len(tokens) - 1

    for i in range(1, len(tokens)):
        prev_token = tokens[i - 1]
        current_token = tokens[i]

        green_list = get_green_list(
            prev_token,
            vocab_size,
            secret_key,
            gamma,
        )

        green_set = set(green_list.tolist())

        if current_token in green_set:
            green_count += 1
            token_flags[i] = True

    z_score = calculate_z_score(green_count, total_samples, gamma)

    # Convert z-score to probability (one-tailed)
    confidence = 0.5 * (1 + math.erf(z_score / math.sqrt(2)))

    return {
        "z_score": round(z_score, 4),
        "confidence": round(confidence, 6),
        "is_watermarked": z_score > threshold,
        "green_count": green_count,
        "total_samples": total_samples,
        "token_flags": token_flags,
        "token_words": token_words,
    }