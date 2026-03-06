"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        gallium_observer.py
DESIGN PATTERN: Observer / Rules Engine — evaluates each discovered agent against
             a rule-based risk matrix; produces severity-scored RiskFindings
             and an overall portfolio risk score.
DESCRIPTION: Risk Analysis Engine — evaluates each discovered agent against
             a rule-based risk matrix; produces severity-scored RiskFindings
             and an overall portfolio risk score.
             Group 13 (Gallium) / Group 14 (Germanium) — security layer.
=================================================================================
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from argon_models import (
    AgentInfo, DataSourceRelation, RiskFinding, RiskSeverity, ToolCategory,
)

logger = logging.getLogger(__name__)


# ── Risk Rule Data ─────────────────────────────────────────────────────────────

@dataclass
class RiskRule:
    """Declarative definition of a risk rule."""
    rule_id:     str
    category:    str
    severity:    RiskSeverity
    base_score:  float                                    # 0-100 additive contribution
    description_template: str
    remediation: str
    condition:   Callable[[AgentInfo, List[DataSourceRelation]], bool] = field(repr=False)


# ── Rule Definitions ───────────────────────────────────────────────────────────

def _has_tool_category(agent: AgentInfo, category: ToolCategory) -> bool:
    return any(t.category == category for t in agent.tools)


def _has_sensitive_relation(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    agent_rels = [r for r in relations if r.agent_id == agent.agent_id]
    return any(r.is_sensitive for r in agent_rels)


def _accesses_object_storage(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    agent_rels = [r for r in relations if r.agent_id == agent.agent_id]
    return any("s3://" in r.data_source.lower() or "gcs" in r.data_source.lower() for r in agent_rels)


def _accesses_production_db(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    PROD_KEYWORDS = ["prod", "production", "live", "master"]
    agent_rels = [r for r in relations if r.agent_id == agent.agent_id]
    for rel in agent_rels:
        if rel.data_source and any(kw in rel.data_source.lower() for kw in PROD_KEYWORDS):
            return True
    return False


def _calls_external_api(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    return _has_tool_category(agent, ToolCategory.EXTERNAL_API) or \
           _has_tool_category(agent, ToolCategory.LLM_API)


def _has_unknown_framework(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    from argon_models import AgentFramework
    return agent.framework == AgentFramework.UNKNOWN


def _has_write_access_to_storage(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    agent_rels = [r for r in relations if r.agent_id == agent.agent_id]
    return any(
        r.access_type in ("write", "readwrite") and
        r.data_source  # non-empty
        for r in agent_rels
    )


def _excessive_tool_count(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    return len(agent.tools) >= 6


def _no_data_sources(agent: AgentInfo, relations: List[DataSourceRelation]) -> bool:
    return len(agent.data_sources) == 0 and len(agent.tools) > 0


RISK_RULES: List[RiskRule] = [
    RiskRule(
        rule_id="R001",
        category="Sensitive Data Exposure",
        severity=RiskSeverity.CRITICAL,
        base_score=35.0,
        description_template="{name} accesses one or more sensitive data sources containing PII, contracts, or financial records.",
        remediation="Apply least-privilege IAM policies. Audit S3 bucket ACLs and database row-level security. Enable CloudTrail data events.",
        condition=_has_sensitive_relation,
    ),
    RiskRule(
        rule_id="R002",
        category="Production Database Access",
        severity=RiskSeverity.HIGH,
        base_score=25.0,
        description_template="{name} has direct access to a production-labelled database, increasing risk of accidental data modification or exfiltration.",
        remediation="Route all agent database access through a read-only replica. Enforce connection pooling with query timeouts.",
        condition=_accesses_production_db,
    ),
    RiskRule(
        rule_id="R003",
        category="External API Egress",
        severity=RiskSeverity.HIGH,
        base_score=20.0,
        description_template="{name} calls external APIs (LLM providers, search services), creating a data egress channel.",
        remediation="Implement an egress proxy with content inspection. Validate that no PII is transmitted in API payloads. Enable VPC NAT gateway logging.",
        condition=_calls_external_api,
    ),
    RiskRule(
        rule_id="R004",
        category="Object Storage Access",
        severity=RiskSeverity.MEDIUM,
        base_score=15.0,
        description_template="{name} accesses object storage (S3/GCS). Unconstrained bucket access may expose unintended data.",
        remediation="Apply S3 bucket policies restricting access to specific key prefixes. Enable S3 Access Analyzer.",
        condition=_accesses_object_storage,
    ),
    RiskRule(
        rule_id="R005",
        category="Write Access to Data Store",
        severity=RiskSeverity.MEDIUM,
        base_score=15.0,
        description_template="{name} has write or read-write access to a data store, enabling potential data poisoning or exfiltration.",
        remediation="Enforce read-only agent IAM roles where write is not required. Log all write operations via CloudTrail or database audit logs.",
        condition=_has_write_access_to_storage,
    ),
    RiskRule(
        rule_id="R006",
        category="Unknown Framework",
        severity=RiskSeverity.MEDIUM,
        base_score=12.0,
        description_template="{name} is running an unrecognised AI framework. Its behaviour, safety guardrails, and update cadence are unknown.",
        remediation="Identify and catalogue the AI framework. Subject it to a security review before allowing production access.",
        condition=_has_unknown_framework,
    ),
    RiskRule(
        rule_id="R007",
        category="High Tool Surface Area",
        severity=RiskSeverity.LOW,
        base_score=8.0,
        description_template="{name} uses 6 or more distinct tools, significantly increasing the attack surface.",
        remediation="Review each tool integration. Remove unused tools. Apply principle of least privilege for each tool connection.",
        condition=_excessive_tool_count,
    ),
    RiskRule(
        rule_id="R008",
        category="Opaque Data Access",
        severity=RiskSeverity.LOW,
        base_score=5.0,
        description_template="{name} uses tools but no concrete data sources were mapped, indicating opaque or unlogged data access.",
        remediation="Enable detailed logging for all tool calls. Ensure CloudTrail data events are active for all S3 and DynamoDB operations.",
        condition=_no_data_sources,
    ),
]


# ── Risk Analyser ──────────────────────────────────────────────────────────────

class RiskAnalyzer:
    """
    Evaluates each AgentInfo against the RISK_RULES registry and produces:
    - A list of RiskFinding objects
    - An overall risk_score (0–100) per agent
    - A portfolio-level overall_risk_score
    """

    def analyse_agent(
        self,
        agent: AgentInfo,
        relations: List[DataSourceRelation],
    ) -> List[RiskFinding]:
        findings: List[RiskFinding] = []
        accumulated_score = 0.0

        for rule in RISK_RULES:
            try:
                if rule.condition(agent, relations):
                    findings.append(RiskFinding(
                        agent_id=agent.agent_id,
                        agent_name=agent.name,
                        severity=rule.severity,
                        category=rule.category,
                        description=rule.description_template.format(name=agent.name),
                        remediation=rule.remediation,
                        risk_score=rule.base_score,
                    ))
                    accumulated_score += rule.base_score
            except Exception as exc:
                logger.warning("Risk rule %s evaluation error: %s", rule.rule_id, exc)

        agent.risk_score = min(round(accumulated_score, 1), 100.0)
        agent.risk_level = _score_to_severity(agent.risk_score)
        logger.debug("[Risk] %s → score=%.1f level=%s findings=%d",
                     agent.name, agent.risk_score, agent.risk_level.value, len(findings))
        return findings

    def analyse_all(
        self,
        agents: List[AgentInfo],
        relations: List[DataSourceRelation],
    ) -> List[RiskFinding]:
        all_findings: List[RiskFinding] = []
        for agent in agents:
            all_findings.extend(self.analyse_agent(agent, relations))
        return all_findings

    @staticmethod
    def portfolio_risk_score(agents: List[AgentInfo]) -> float:
        if not agents:
            return 0.0
        return round(sum(a.risk_score for a in agents) / len(agents), 1)

    @staticmethod
    def generate_executive_summary(
        agents: List[AgentInfo],
        findings: List[RiskFinding],
    ) -> str:
        critical = sum(1 for f in findings if f.severity == RiskSeverity.CRITICAL)
        high     = sum(1 for f in findings if f.severity == RiskSeverity.HIGH)
        medium   = sum(1 for f in findings if f.severity == RiskSeverity.MEDIUM)
        low_info = sum(1 for f in findings if f.severity in (RiskSeverity.LOW, RiskSeverity.INFO))
        avg_score = RiskAnalyzer.portfolio_risk_score(agents)

        lines = [
            f"SecureAI Agent Architecture Discovery — Executive Risk Summary",
            f"{'=' * 62}",
            f"Agents Discovered   : {len(agents)}",
            f"Total Findings      : {len(findings)}",
            f"  Critical          : {critical}",
            f"  High              : {high}",
            f"  Medium            : {medium}",
            f"  Low / Info        : {low_info}",
            f"Portfolio Risk Score: {avg_score:.1f} / 100",
        ]

        if critical > 0:
            lines.append("\n⚠ IMMEDIATE ACTION REQUIRED: Critical findings detected.")
            lines.append("  Agents with sensitive data access must be reviewed immediately.")
        elif high > 0:
            lines.append("\n⚠ HIGH PRIORITY: Agents expose production data and external APIs.")
            lines.append("  Apply least-privilege policies and egress controls.")
        else:
            lines.append("\n✔ No critical findings. Continue monitoring and apply Low/Medium remediations.")

        return "\n".join(lines)


# ── Utilities ─────────────────────────────────────────────────────────────────

def _score_to_severity(score: float) -> RiskSeverity:
    if score >= 60:
        return RiskSeverity.CRITICAL
    if score >= 40:
        return RiskSeverity.HIGH
    if score >= 20:
        return RiskSeverity.MEDIUM
    if score > 0:
        return RiskSeverity.LOW
    return RiskSeverity.INFO


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
