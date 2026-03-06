"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        chlorine_factory.py
DESIGN PATTERN: Factory Method — ScannerFactory creates correct scanner per provider;
             FrameworkDetector identifies AI frameworks; AgentBuilder converts workloads.
DESCRIPTION: Factory Pattern — InfrastructureScanner aggregates workloads;
             FrameworkDetector identifies AI frameworks from signals;
             ScannerFactory creates the correct scanner per provider.
             Group 16 (Sulfur) / Group 17 (Chlorine) — reactive scanning layer.
=================================================================================
"""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple

from argon_models import (
    AgentFramework, AgentInfo, CloudProvider,
    RuntimeType, ToolUsage, ToolCategory, Workload,
)
from phosphorus_strategy import CloudConnector, ConnectorFactory

logger = logging.getLogger(__name__)


# ── Framework Signal Registry ──────────────────────────────────────────────────
# Maps AgentFramework → detection signals (image substrings + env-var keys).

FRAMEWORK_SIGNALS: Dict[AgentFramework, Dict[str, List[str]]] = {
    AgentFramework.LANGCHAIN: {
        "image_patterns": ["langchain", "langchain-openai", "langchain-community"],
        "env_keys":       ["LANGCHAIN_TRACING_V2", "LANGCHAIN_API_KEY", "LANGCHAIN_PROJECT", "LANGCHAIN_ENDPOINT"],
        "process_hints":  ["langchain", "langgraph"],
    },
    AgentFramework.CREWAI: {
        "image_patterns": ["crewai", "crew-ai", "crew_ai"],
        "env_keys":       ["CREWAI_VERBOSE", "CREWAI_TELEMETRY", "CREWAI_FLOW_LOGS"],
        "process_hints":  ["crewai"],
    },
    AgentFramework.AUTOGPT: {
        "image_patterns": ["autogpt", "significantgravitas", "auto-gpt"],
        "env_keys":       ["MEMORY_BACKEND", "ALLOWLISTED_PLUGINS", "EXECUTE_LOCAL_COMMANDS"],
        "process_hints":  ["autogpt"],
    },
    AgentFramework.LLAMAINDEX: {
        "image_patterns": ["llama-index", "llamaindex", "llama_index"],
        "env_keys":       ["LLAMA_INDEX_CACHE_DIR", "LLAMA_CLOUD_API_KEY"],
        "process_hints":  ["llama_index", "llamaindex"],
    },
    AgentFramework.OPENAI_ASSISTANTS: {
        "image_patterns": ["openai-assistants", "openai_assistant"],
        "env_keys":       ["OPENAI_ASSISTANT_ID", "OPENAI_THREAD_ID"],
        "process_hints":  ["openai_assistant"],
    },
    AgentFramework.SEMANTIC_KERNEL: {
        "image_patterns": ["semantic-kernel", "semantickernel", "microsoft/semantic"],
        "env_keys":       ["AZURE_OPENAI_KEY", "AZURE_OPENAI_ENDPOINT", "SK_SERVICE_ID"],
        "process_hints":  ["semantic_kernel"],
    },
    AgentFramework.AUTOGEN: {
        "image_patterns": ["autogen", "pyautogen", "microsoft/autogen"],
        "env_keys":       ["AUTOGEN_USE_DOCKER", "OAI_CONFIG_LIST", "AUTOGEN_CACHE_SEED"],
        "process_hints":  ["autogen"],
    },
}

# Env vars that indicate ANY AI agent regardless of framework
AI_AGENT_GENERIC_SIGNALS: List[str] = [
    "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY",
    "AZURE_OPENAI_KEY", "COHERE_API_KEY", "MISTRAL_API_KEY",
    "PINECONE_API_KEY", "WEAVIATE_URL", "QDRANT_URL",
]


# ── Abstract Scanner (Product) ─────────────────────────────────────────────────

class BaseScanner(ABC):
    """Abstract product in the Factory pattern."""

    @abstractmethod
    def scan(self) -> List[Workload]: ...

    @abstractmethod
    def get_provider(self) -> CloudProvider: ...


# ── Infrastructure Scanner (Concrete Product) ─────────────────────────────────

class InfrastructureScanner(BaseScanner):
    """
    Aggregates workload discovery from a given CloudConnector.
    Filters for likely AI-related workloads based on signals.
    """

    def __init__(self, connector: CloudConnector):
        self._connector = connector

    def get_provider(self) -> CloudProvider:
        return self._connector.provider

    def scan(self) -> List[Workload]:
        logger.info("InfrastructureScanner: starting workload discovery [provider=%s]", self._connector.provider)
        all_workloads = self._connector.list_workloads()
        logger.info("InfrastructureScanner: %d total workloads found", len(all_workloads))
        return all_workloads

    def is_likely_ai_workload(self, workload: Workload) -> bool:
        """Heuristic check: does this workload exhibit AI-agent signals?"""
        # Check image name
        image_str = (workload.image or "").lower()
        for fw, signals in FRAMEWORK_SIGNALS.items():
            for pat in signals["image_patterns"]:
                if pat in image_str:
                    return True

        # Check env vars for generic AI signals
        env_keys = set(workload.env_vars.keys())
        if env_keys & set(AI_AGENT_GENERIC_SIGNALS):
            return True

        # Check framework-specific env keys
        for fw, signals in FRAMEWORK_SIGNALS.items():
            if env_keys & set(signals["env_keys"]):
                return True

        # Check tags
        tag_values = " ".join(workload.tags.values()).lower()
        if any(kw in tag_values for kw in ["agent", "llm", "ai", "ml"]):
            return True

        return False


# ── Framework Detector ────────────────────────────────────────────────────────

class FrameworkDetector:
    """
    Identifies which AI agent framework a given Workload is running.
    Uses a priority-scored multi-signal approach.
    """

    def detect(self, workload: Workload) -> Tuple[AgentFramework, float, List[str]]:
        """
        Returns (framework, confidence_score 0-1, list_of_matched_signals).
        """
        image_str = (workload.image or "").lower()
        env_keys  = set(workload.env_vars.keys())

        scores: Dict[AgentFramework, float] = {}
        signals: Dict[AgentFramework, List[str]] = {}

        for fw, fw_signals in FRAMEWORK_SIGNALS.items():
            score = 0.0
            matched: List[str] = []

            # Image pattern match (weight: 0.5)
            for pat in fw_signals["image_patterns"]:
                if pat in image_str:
                    score += 0.5
                    matched.append(f"image:{pat}")

            # Env-var key match (weight: 0.3 per key, cap 0.5)
            env_hits = env_keys & set(fw_signals["env_keys"])
            env_weight = min(len(env_hits) * 0.25, 0.5)
            if env_hits:
                score += env_weight
                matched.extend([f"env:{k}" for k in env_hits])

            # Tag match (weight: 0.15)
            tag_text = " ".join(workload.tags.values()).lower()
            for hint in fw_signals["process_hints"]:
                if hint in tag_text:
                    score += 0.15
                    matched.append(f"tag:{hint}")

            if score > 0:
                scores[fw] = min(score, 1.0)
                signals[fw] = matched

        if not scores:
            return AgentFramework.UNKNOWN, 0.0, []

        best_fw = max(scores, key=lambda k: scores[k])
        return best_fw, round(scores[best_fw], 3), signals.get(best_fw, [])

    def extract_env_signal_keys(self, workload: Workload) -> List[str]:
        """Return env-var keys that are recognised AI signals (values redacted)."""
        all_signals = set(AI_AGENT_GENERIC_SIGNALS)
        for fw, sig in FRAMEWORK_SIGNALS.items():
            all_signals.update(sig["env_keys"])
        return [k for k in workload.env_vars if k in all_signals]


# ── Agent Builder (from Workload + Framework Detection) ───────────────────────

class AgentBuilder:
    """
    Converts a raw Workload + detected framework into a full AgentInfo model.
    """

    def __init__(self):
        self._detector = FrameworkDetector()

    def build(self, workload: Workload) -> AgentInfo:
        framework, confidence, matched_signals = self._detector.detect(workload)
        env_signals = self._detector.extract_env_signal_keys(workload)

        return AgentInfo(
            name=workload.name,
            framework=framework if confidence >= 0.2 else AgentFramework.UNKNOWN,
            provider=workload.provider,
            runtime=workload.runtime_type,
            region=workload.region,
            image=workload.image,
            env_signals=env_signals,
            tools=[],          # populated later by analyzer
            data_sources=[],   # populated later by analyzer
            tags=workload.tags,
        )


# ── Scanner Factory (Creator) ─────────────────────────────────────────────────

class ScannerFactory:
    """
    Factory that creates the correct InfrastructureScanner for a given provider.
    """

    @staticmethod
    def create(
        provider: CloudProvider,
        region: str = "us-east-1",
        gcp_project: Optional[str] = None,
        credentials: Optional[Dict[str, str]] = None,
    ) -> InfrastructureScanner:
        connector = ConnectorFactory.create(provider, region, gcp_project, credentials)
        return InfrastructureScanner(connector)

    @staticmethod
    def create_from_connector(connector: CloudConnector) -> InfrastructureScanner:
        return InfrastructureScanner(connector)


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
