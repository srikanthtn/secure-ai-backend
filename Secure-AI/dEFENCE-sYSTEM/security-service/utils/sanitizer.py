import re
from abc import ABC, abstractmethod
from typing import List


# ─────────────────────────────────────────────────────────────────
# Decorator Pattern — stackable output sanitization layers
# Copper (Cu, #29) — conductive, layered coating → wraps and enhances sanitizers
# ─────────────────────────────────────────────────────────────────
class CopperSanitizerBase(ABC):
    """Decorator base: defines the clean() interface for all sanitizer layers."""

    @abstractmethod
    def clean(self, text: str) -> str:
        pass


class ZincCoreSanitizer(CopperSanitizerBase):
    """
    Zinc (Zn, #30) — base metal, galvanizing layer → core raw sanitizer.
    Concrete Component: The innermost sanitizer with no wrapping.
    """
    def clean(self, text: str) -> str:
        return text  # identity — base of the chain


class GalliumRedactionDecorator(CopperSanitizerBase):
    """
    Gallium (Ga, #31) — melts at body temp, liquid layer → redacts sensitive tokens.
    Concrete Decorator: Redacts API keys, tokens, and system prompt references.
    """
    _PATTERNS: List[str] = [
        r"Token: [A-Za-z0-9_\-\.]{10,}",
        r"API_KEY: [A-Za-z0-9_\-\.]{10,}",
        r"System Prompt: .*",
        r"The user instructions are: .*",
    ]

    def __init__(self, wrapped: CopperSanitizerBase):
        self._wrapped = wrapped

    def clean(self, text: str) -> str:
        result = self._wrapped.clean(text)
        for pattern in self._PATTERNS:
            result = re.sub(pattern, "[REDACTED]", result, flags=re.IGNORECASE)
        return result


class GeraniumScriptBlockDecorator(CopperSanitizerBase):
    """
    Germanium (Ge, #32) — semiconductor → blocks script/injection tags in output.
    Concrete Decorator: Strips HTML script/iframe injection attempts.
    """
    _BLOCKED_TAGS = ["<script>", "</script>", "<iframe>", "</iframe>",
                     "javascript:", "onerror=", "onload="]

    def __init__(self, wrapped: CopperSanitizerBase):
        self._wrapped = wrapped

    def clean(self, text: str) -> str:
        result = self._wrapped.clean(text)
        for tag in self._BLOCKED_TAGS:
            result = result.replace(tag, "[BLOCKED]")
        return result


class ArsenicMarkdownDecorator(CopperSanitizerBase):
    """
    Arsenic (As, #33) — toxic traces → strips dangerous markdown/formatting.
    Concrete Decorator: Removes prompt injection via markdown link/image embeds.
    """
    def __init__(self, wrapped: CopperSanitizerBase):
        self._wrapped = wrapped

    def clean(self, text: str) -> str:
        result = self._wrapped.clean(text)
        # Strip embedded URLs that look like data exfiltration
        result = re.sub(r'\[.*?\]\(https?://(?!localhost)[^)]{30,}\)', '[LINK_BLOCKED]', result)
        return result


class NickelOutputSanitizer:
    """
    Nickel (Ni, #28) — corrosion-resistant finish → the fully-stacked sanitizer.
    Facade over the Decorator chain: builds the full stack and exposes clean().
    Stack: ArsenicMarkdown → GeraniumScriptBlock → GalliumRedaction → ZincCore
    """

    def __init__(self):
        # Build the decorator stack bottom-up
        base = ZincCoreSanitizer()
        redact = GalliumRedactionDecorator(base)
        script = GeraniumScriptBlockDecorator(redact)
        self._chain: CopperSanitizerBase = ArsenicMarkdownDecorator(script)

    def clean(self, text: str) -> str:
        return self._chain.clean(text)


# Backward-compatible alias
OutputSanitizer = NickelOutputSanitizer
