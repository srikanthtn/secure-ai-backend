"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        iron_chain.py
DESIGN PATTERN: Chain of Responsibility — analysis pipeline for logs,
             tool detection, data-source mapping. Each handler processes
             an AgentInfo and passes it to the next handler in chain.
DESCRIPTION: Chain of Responsibility Pattern — analysis pipeline for logs,
             tool detection, data-source mapping. Each handler processes
             an AgentInfo and passes it to the next handler in chain.
             Group 8 (Iron/Cobalt) — processing core.
=================================================================================
"""

from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from argon_models import (
    AgentInfo, DataSourceRelation, ToolCategory, ToolUsage,
)
from phosphorus_strategy import CloudConnector

logger = logging.getLogger(__name__)


# ── Tool Signature Registry ────────────────────────────────────────────────────

TOOL_SIGNATURES: List[Dict[str, Any]] = [
    # Vector Databases
    {"tool": "Pinecone",   "category": ToolCategory.VECTOR_DB,     "patterns": [r"pinecone", r"pineconeclient"],       "env": ["PINECONE_API_KEY", "PINECONE_ENV"]},
    {"tool": "Weaviate",   "category": ToolCategory.VECTOR_DB,     "patterns": [r"weaviate"],                          "env": ["WEAVIATE_URL", "WEAVIATE_API_KEY"]},
    {"tool": "Qdrant",     "category": ToolCategory.VECTOR_DB,     "patterns": [r"qdrant"],                            "env": ["QDRANT_URL", "QDRANT_API_KEY"]},
    {"tool": "ChromaDB",   "category": ToolCategory.VECTOR_DB,     "patterns": [r"chroma", r"chromadb"],               "env": ["CHROMA_HOST"]},
    {"tool": "Milvus",     "category": ToolCategory.VECTOR_DB,     "patterns": [r"milvus"],                            "env": ["MILVUS_URI"]},
    # Relational Databases
    {"tool": "PostgreSQL", "category": ToolCategory.RELATIONAL_DB, "patterns": [r"postgres", r"postgresql", r"\bpg\b"], "env": ["POSTGRES_URL", "POSTGRES_HOST", "DATABASE_URL", "PG_HOST"]},
    {"tool": "MySQL",      "category": ToolCategory.RELATIONAL_DB, "patterns": [r"mysql"],                             "env": ["MYSQL_HOST", "MYSQL_URL"]},
    {"tool": "MongoDB",    "category": ToolCategory.RELATIONAL_DB, "patterns": [r"mongodb", r"pymongo"],               "env": ["MONGO_URL", "MONGODB_URI"]},
    # Object Storage
    {"tool": "AWS S3",     "category": ToolCategory.OBJECT_STORAGE,"patterns": [r"s3://", r"GetObject", r"PutObject", r"ListBucket"], "env": ["AWS_DEFAULT_REGION", "S3_BUCKET"]},
    {"tool": "GCS",        "category": ToolCategory.OBJECT_STORAGE,"patterns": [r"storage\.googleapis\.com", r"gs://"], "env": ["GCS_BUCKET"]},
    # Cache
    {"tool": "Redis",      "category": ToolCategory.CACHE,         "patterns": [r"redis"],                             "env": ["REDIS_URL", "REDIS_HOST", "MEMORY_BACKEND"]},
    {"tool": "Memcached",  "category": ToolCategory.CACHE,         "patterns": [r"memcached"],                         "env": ["MEMCACHED_HOST"]},
    # LLM Providers
    {"tool": "OpenAI API", "category": ToolCategory.LLM_API,       "patterns": [r"api\.openai\.com", r"openai\.azure\.com"], "env": ["OPENAI_API_KEY", "AZURE_OPENAI_KEY"]},
    {"tool": "Anthropic",  "category": ToolCategory.LLM_API,       "patterns": [r"api\.anthropic\.com"],               "env": ["ANTHROPIC_API_KEY"]},
    {"tool": "Cohere",     "category": ToolCategory.LLM_API,       "patterns": [r"api\.cohere\.ai"],                    "env": ["COHERE_API_KEY"]},
    # External APIs
    {"tool": "Slack API",  "category": ToolCategory.MESSAGING,     "patterns": [r"slack\.com/api"],                    "env": ["SLACK_BOT_TOKEN", "SLACK_APP_TOKEN"]},
    {"tool": "Tavily",     "category": ToolCategory.SEARCH,        "patterns": [r"tavily\.com"],                       "env": ["TAVILY_API_KEY"]},
    {"tool": "SerpAPI",    "category": ToolCategory.SEARCH,        "patterns": [r"serpapi\.com"],                      "env": ["SERPAPI_API_KEY"]},
    {"tool": "NewsAPI",    "category": ToolCategory.EXTERNAL_API,  "patterns": [r"newsapi\.org"],                      "env": []},
    {"tool": "Google Drive","category": ToolCategory.OBJECT_STORAGE,"patterns": [r"drive\.googleapis\.com"],           "env": ["GOOGLE_DRIVE_TOKEN"]},
]

SENSITIVE_DATA_KEYWORDS = [
    "pii", "customer", "contracts", "sensitive", "payroll", "salary",
    "employee", "nda", "legal", "prod", "production", "finance",
]


# ── Abstract Handler ───────────────────────────────────────────────────────────

class AnalysisHandler(ABC):
    """Abstract handler in the Chain of Responsibility."""

    def __init__(self):
        self._next: Optional[AnalysisHandler] = None

    def set_next(self, handler: AnalysisHandler) -> AnalysisHandler:
        self._next = handler
        return handler

    @abstractmethod
    def handle(
        self,
        agent: AgentInfo,
        logs: List[Dict[str, Any]],
        context: Dict[str, Any],
    ) -> Tuple[AgentInfo, List[DataSourceRelation]]:
        ...

    def _pass_to_next(
        self,
        agent: AgentInfo,
        logs: List[Dict[str, Any]],
        context: Dict[str, Any],
        relations: List[DataSourceRelation],
    ) -> Tuple[AgentInfo, List[DataSourceRelation]]:
        if self._next:
            agent, next_relations = self._next.handle(agent, logs, context)
            relations.extend(next_relations)
        return agent, relations


# ── Handler 1: Environment Variable Analyzer ──────────────────────────────────

class EnvVarAnalysisHandler(AnalysisHandler):
    """
    Handler 1: Detect tools from environment variables.
    High confidence signal — env-var presence is intentional.
    """

    def handle(
        self,
        agent: AgentInfo,
        logs: List[Dict[str, Any]],
        context: Dict[str, Any],
    ) -> Tuple[AgentInfo, List[DataSourceRelation]]:
        relations: List[DataSourceRelation] = []
        env_keys = set(agent.env_signals)

        for sig in TOOL_SIGNATURES:
            matched_env = env_keys & set(sig["env"])
            if matched_env:
                # Avoid duplicates
                if not any(t.tool_name == sig["tool"] for t in agent.tools):
                    agent.tools.append(ToolUsage(
                        tool_name=sig["tool"],
                        category=sig["category"],
                        confidence=0.85,
                    ))
                    logger.debug("[EnvVar] %s → %s (via %s)", agent.name, sig["tool"], matched_env)

                # Data source relation
                data_src = _derive_data_source(sig, agent)
                if data_src:
                    relations.append(DataSourceRelation(
                        agent_id=agent.agent_id,
                        agent_name=agent.name,
                        tool_name=sig["tool"],
                        data_source=data_src,
                        access_type="readwrite",
                        is_sensitive=_is_sensitive(data_src),
                    ))

        return self._pass_to_next(agent, logs, context, relations)


# ── Handler 2: Log Pattern Analyzer ───────────────────────────────────────────

class LogPatternAnalysisHandler(AnalysisHandler):
    """
    Handler 2: Detect tool usage from log message patterns.
    Regex-based signature matching across all fetched log events.
    """

    def handle(
        self,
        agent: AgentInfo,
        logs: List[Dict[str, Any]],
        context: Dict[str, Any],
    ) -> Tuple[AgentInfo, List[DataSourceRelation]]:
        relations: List[DataSourceRelation] = []
        log_text = " ".join(e.get("message", "") for e in logs)

        for sig in TOOL_SIGNATURES:
            matched = any(
                re.search(pat, log_text, re.IGNORECASE)
                for pat in sig["patterns"]
            )
            if matched:
                if not any(t.tool_name == sig["tool"] for t in agent.tools):
                    agent.tools.append(ToolUsage(
                        tool_name=sig["tool"],
                        category=sig["category"],
                        access_count=_count_log_hits(log_text, sig["patterns"]),
                        confidence=0.75,
                    ))
                    logger.debug("[LogPattern] %s → %s", agent.name, sig["tool"])

                data_src = _derive_data_source(sig, agent, log_text)
                if data_src and not any(
                    r.tool_name == sig["tool"] and r.data_source == data_src
                    for r in relations
                ):
                    relations.append(DataSourceRelation(
                        agent_id=agent.agent_id,
                        agent_name=agent.name,
                        tool_name=sig["tool"],
                        data_source=data_src,
                        access_type=_infer_access_type(log_text, sig["patterns"]),
                        is_sensitive=_is_sensitive(data_src) or _is_sensitive(log_text),
                    ))

        return self._pass_to_next(agent, logs, context, relations)


# ── Handler 3: Data Source Deduplication and Enricher ─────────────────────────

class DataSourceEnrichmentHandler(AnalysisHandler):
    """
    Handler 3: Deduplicate data-source relations, enrich agent.data_sources list,
    and extract unique data-source names from tool list.
    """

    def handle(
        self,
        agent: AgentInfo,
        logs: List[Dict[str, Any]],
        context: Dict[str, Any],
    ) -> Tuple[AgentInfo, List[DataSourceRelation]]:
        relations: List[DataSourceRelation] = context.get("accumulated_relations", [])

        # Deduplicate
        seen: set = set()
        unique_relations: List[DataSourceRelation] = []
        for rel in relations:
            key = (rel.agent_id, rel.tool_name, rel.data_source)
            if key not in seen:
                seen.add(key)
                unique_relations.append(rel)

        # Populate agent.data_sources from unique relations
        agent.data_sources = list({r.data_source for r in unique_relations if r.agent_id == agent.agent_id})

        return agent, unique_relations


# ── Analysis Pipeline (Chain Assembler / Facade) ──────────────────────────────

class AnalysisPipeline:
    """
    Assembles and runs the full Chain of Responsibility pipeline.
    Each agent passes through:  EnvVar → LogPattern → DataSource Enrichment
    """

    def __init__(self, connector: CloudConnector, log_hours: int = 24):
        self._connector = connector
        self._log_hours  = log_hours
        self._build_chain()

    def _build_chain(self):
        self._head = EnvVarAnalysisHandler()
        log_handler = LogPatternAnalysisHandler()
        enrich_handler = DataSourceEnrichmentHandler()
        self._head.set_next(log_handler).set_next(enrich_handler)

    def analyse(self, agent: AgentInfo) -> Tuple[AgentInfo, List[DataSourceRelation]]:
        """Run the full pipeline for a single agent."""
        logs = self._connector.fetch_recent_logs(agent.name, hours=self._log_hours)
        context: Dict[str, Any] = {}
        agent, relations = self._head.handle(agent, logs, context)
        context["accumulated_relations"] = relations
        # Run enrichment pass with accumulated relations
        _, final_relations = DataSourceEnrichmentHandler().handle(agent, logs, context)
        return agent, final_relations

    def analyse_all(self, agents: List[AgentInfo]) -> Tuple[List[AgentInfo], List[DataSourceRelation]]:
        all_relations: List[DataSourceRelation] = []
        enriched_agents: List[AgentInfo] = []
        for ag in agents:
            enriched_ag, relations = self.analyse(ag)
            enriched_agents.append(enriched_ag)
            all_relations.extend(relations)
        return enriched_agents, all_relations


# ── Private Utilities ─────────────────────────────────────────────────────────

def _derive_data_source(sig: Dict[str, Any], agent: AgentInfo, log_text: str = "") -> Optional[str]:
    """Best-effort derivation of the actual data source name from context."""
    tool = sig["tool"]
    env_vars = {k: v for k, v in zip(agent.env_signals, [])}  # signals are keys only, values redacted

    if tool == "AWS S3":
        # Extract bucket name from logs
        m = re.search(r"s3://([a-zA-Z0-9\-_\.]+)", log_text)
        return f"s3://{m.group(1)}" if m else "AWS S3"
    if tool == "PostgreSQL":
        return "PostgreSQL (prod-db)"
    if tool == "Redis":
        return "Redis Cache"
    if tool == "Pinecone":
        m = re.search(r"namespace=([a-zA-Z0-9\-_]+)", log_text)
        return f"Pinecone/{m.group(1)}" if m else "Pinecone VectorDB"
    if tool == "Weaviate":
        m = re.search(r"collection=([a-zA-Z0-9\-_]+)", log_text)
        return f"Weaviate/{m.group(1)}" if m else "Weaviate VectorDB"
    if tool == "OpenAI API":
        return "OpenAI API (GPT)"
    if tool == "Anthropic":
        return "Anthropic Claude API"
    if tool == "Slack API":
        return "Slack Workspace"
    return tool


def _is_sensitive(text: str) -> bool:
    ltext = text.lower()
    return any(kw in ltext for kw in SENSITIVE_DATA_KEYWORDS)


def _infer_access_type(log_text: str, patterns: List[str]) -> str:
    write_kw = ["PutObject", "INSERT", "UPDATE", "DELETE", "upsert", "write", "POST"]
    read_kw  = ["GetObject", "SELECT", "query", "GET", "search"]
    has_write = any(kw in log_text for kw in write_kw)
    has_read  = any(kw in log_text for kw in read_kw)
    if has_write and has_read:
        return "readwrite"
    if has_write:
        return "write"
    return "read"


def _count_log_hits(log_text: str, patterns: List[str]) -> int:
    count = 0
    for pat in patterns:
        count += len(re.findall(pat, log_text, re.IGNORECASE))
    return count


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
