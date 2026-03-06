"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        argon_models.py
DESIGN PATTERN: Models — Pydantic domain model layer (stable structural layer)
DESCRIPTION: Pydantic data models — AgentInfo, Workload, ToolUsage,
             DataSourceRelation, RiskFinding, ArchitectureReport.
             Group 18 (Neon) / Group 18 (Argon)  — stable, structural layer.
=================================================================================
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Enumerations ──────────────────────────────────────────────────────────────

class CloudProvider(str, Enum):
    AWS  = "AWS"
    GCP  = "GCP"
    DEMO = "DEMO"


class RuntimeType(str, Enum):
    EC2          = "EC2"
    LAMBDA       = "Lambda"
    ECS          = "ECS"
    EKS          = "EKS"
    SAGEMAKER    = "SageMaker"
    BATCH        = "Batch"
    CLOUD_RUN    = "CloudRun"
    COMPUTE_ENGINE = "ComputeEngine"
    KUBERNETES   = "Kubernetes"
    DOCKER       = "Docker"
    UNKNOWN      = "Unknown"


class AgentFramework(str, Enum):
    LANGCHAIN        = "LangChain"
    CREWAI           = "CrewAI"
    AUTOGPT          = "AutoGPT"
    LLAMAINDEX       = "LlamaIndex"
    OPENAI_ASSISTANTS = "OpenAI Assistants"
    SEMANTIC_KERNEL  = "Semantic Kernel"
    AUTOGEN          = "AutoGen"
    UNKNOWN          = "Unknown"


class ToolCategory(str, Enum):
    VECTOR_DB        = "VectorDatabase"
    RELATIONAL_DB    = "RelationalDatabase"
    OBJECT_STORAGE   = "ObjectStorage"
    CACHE            = "Cache"
    EXTERNAL_API     = "ExternalAPI"
    MESSAGING        = "Messaging"
    SEARCH           = "Search"
    LLM_API          = "LLMProvider"


class RiskSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH     = "HIGH"
    MEDIUM   = "MEDIUM"
    LOW      = "LOW"
    INFO     = "INFO"


# ── Core Domain Models ────────────────────────────────────────────────────────

class Workload(BaseModel):
    """Normalised representation of a discovered cloud workload."""
    id:           str              = Field(default_factory=lambda: str(uuid.uuid4()))
    name:         str
    provider:     CloudProvider
    runtime_type: RuntimeType
    region:       Optional[str]    = None
    image:        Optional[str]    = None
    tags:         Dict[str, str]   = Field(default_factory=dict)
    env_vars:     Dict[str, str]   = Field(default_factory=dict)
    labels:       List[str]        = Field(default_factory=list)
    raw_metadata: Dict[str, Any]   = Field(default_factory=dict)
    discovered_at: datetime        = Field(default_factory=datetime.utcnow)


class ToolUsage(BaseModel):
    """A tool identified as being used by a particular agent."""
    tool_name:    str
    category:     ToolCategory
    endpoint:     Optional[str]  = None
    access_count: int            = 0
    last_seen:    Optional[datetime] = None
    confidence:   float          = Field(ge=0.0, le=1.0, default=0.5)


class DataSourceRelation(BaseModel):
    """Agent → Tool → DataSource relationship triple."""
    agent_id:        str
    agent_name:      str
    tool_name:       str
    data_source:     str
    access_type:     str   = "read"  # read | write | readwrite
    is_sensitive:    bool  = False
    record_count:    Optional[int] = None


class RiskFinding(BaseModel):
    """A single security risk finding associated with an agent."""
    finding_id:  str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_id:    str
    agent_name:  str
    severity:    RiskSeverity
    category:    str
    description: str
    remediation: str
    risk_score:  float = Field(ge=0.0, le=100.0)


class AgentInfo(BaseModel):
    """Complete profile of a discovered AI agent."""
    agent_id:    str = Field(default_factory=lambda: str(uuid.uuid4()))
    name:        str
    framework:   AgentFramework
    provider:    CloudProvider
    runtime:     RuntimeType
    region:      Optional[str]   = None
    image:       Optional[str]   = None
    tools:       List[ToolUsage] = Field(default_factory=list)
    data_sources: List[str]      = Field(default_factory=list)
    env_signals:  List[str]      = Field(default_factory=list)   # detected env-var keys
    risk_score:  float           = Field(ge=0.0, le=100.0, default=0.0)
    risk_level:  RiskSeverity    = RiskSeverity.INFO
    tags:        Dict[str, str]  = Field(default_factory=dict)
    discovered_at: datetime      = Field(default_factory=datetime.utcnow)
    code_analysis: Optional['CodeAnalysisSummary'] = None   # populated by code analyzer


class CodeImport(BaseModel):
    """A single import/library dependency found in an agent's source code."""
    library_name:  str
    category:      str        # ai_framework | llm | vector_db | storage | database | cache | queue | external_api
    location:      str        # internal_cloud | external
    source_file:   str = ""
    confidence:    float = Field(ge=0.0, le=1.0, default=1.0)


class CodeResourceRef(BaseModel):
    """A concrete cloud resource reference extracted from source code."""
    resource_type: str        # s3_bucket | db_host | redis_host | api_host | dynamodb_table | gcs_bucket
    value:         str        # e.g. "sensitive-docs-prod" or "prod-db.internal"
    is_sensitive:  bool = False
    source_file:   str = ""


class CodeAnalysisSummary(BaseModel):
    """Per-workload code analysis summary attached to AgentInfo."""
    workload_name:   str
    files_analysed:  int = 0
    imports_found:   List[CodeImport]      = Field(default_factory=list)
    resource_refs:   List[CodeResourceRef] = Field(default_factory=list)
    fetch_error:     Optional[str]         = None
    source:          str = "unavailable"   # live | demo | unavailable


class ArchitectureGraph(BaseModel):
    """Serialisable graph representation of the full AI architecture."""
    nodes:       List[Dict[str, Any]]  = Field(default_factory=list)
    edges:       List[Dict[str, Any]]  = Field(default_factory=list)
    code_nodes:  List[Dict[str, Any]]  = Field(default_factory=list)   # import/library nodes
    code_edges:  List[Dict[str, Any]]  = Field(default_factory=list)   # agent→import edges
    mermaid:     str                   = ""
    mermaid_code: str                  = ""   # separate Mermaid for code import graph
    summary:     Dict[str, int]        = Field(default_factory=dict)


class ScanMetadata(BaseModel):
    scan_id:      str       = Field(default_factory=lambda: str(uuid.uuid4()))
    provider:     CloudProvider
    started_at:   datetime  = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    workloads_scanned: int  = 0
    agents_found: int       = 0
    service_breakdown: Dict[str, int] = Field(default_factory=dict)
    duration_ms:  Optional[float] = None
    mode:         str       = "live"   # live | demo | cached


class AgentArchitectureReport(BaseModel):
    """Top-level report produced by a full discovery scan."""
    report_id:        str              = Field(default_factory=lambda: str(uuid.uuid4()))
    generated_at:     datetime         = Field(default_factory=datetime.utcnow)
    scan_metadata:    ScanMetadata
    agent_inventory:  List[AgentInfo]  = Field(default_factory=list)
    risk_findings:    List[RiskFinding] = Field(default_factory=list)
    data_relations:   List[DataSourceRelation] = Field(default_factory=list)
    architecture:     ArchitectureGraph
    overall_risk_score: float          = Field(ge=0.0, le=100.0, default=0.0)
    executive_summary: str             = ""


class ScanConfig(BaseModel):
    """Configuration for a discovery scan request."""
    provider:          CloudProvider  = CloudProvider.DEMO
    aws_region:        str            = "us-east-1"
    aws_access_key:    Optional[str]  = None
    aws_secret_key:    Optional[str]  = None
    aws_session_token: Optional[str]  = None
    gcp_project:       Optional[str]  = None
    gcp_service_account: Optional[str] = None # JSON string
    log_hours:         int            = Field(ge=1, le=168, default=24)
    include_log_analysis: bool        = True
    include_risk_analysis: bool       = True
    cache_ttl_seconds: int            = 300


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
