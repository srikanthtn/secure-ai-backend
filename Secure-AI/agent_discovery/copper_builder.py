"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        copper_builder.py
DESIGN PATTERN: Builder — GraphBuilder constructs a NetworkX directed graph of
             agents → tools → data sources, with Mermaid diagram export
             and JSON serialisation for dashboard consumption.
DESCRIPTION: Builder Pattern — GraphBuilder constructs a NetworkX directed
             graph of agents → tools → data sources, with Mermaid diagram
             export and JSON serialisation for dashboard consumption.
             Group 11 (Copper) / Group 12 (Zinc) — topology layer.
=================================================================================
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

from argon_models import (
    AgentInfo, ArchitectureGraph, DataSourceRelation, ToolCategory,
)

logger = logging.getLogger(__name__)

try:
    import networkx as nx
    _NX_AVAILABLE = True
except ImportError:
    _NX_AVAILABLE = False
    logger.warning("networkx not installed — graph features will be limited")


# ── Node Type Constants ────────────────────────────────────────────────────────

NODE_AGENT       = "agent"
NODE_TOOL        = "tool"
NODE_DATA_SOURCE = "data_source"
NODE_EXTERNAL    = "external_api"

EDGE_USES        = "uses"
EDGE_ACCESSES    = "accesses"
EDGE_CALLS       = "calls"

# Category → Node colour mapping for dashboard rendering
CATEGORY_COLOURS: Dict[str, str] = {
    NODE_AGENT:       "#6C63FF",   # Indigo
    NODE_TOOL:        "#00B4D8",   # Cyan (vector/cache)
    NODE_DATA_SOURCE: "#43D399",   # Green (storage)
    NODE_EXTERNAL:    "#FF6B6B",   # Red  (external APIs)
}

TOOL_CATEGORY_TO_NODE_TYPE: Dict[str, str] = {
    "VectorDatabase":    NODE_TOOL,
    "RelationalDatabase":NODE_DATA_SOURCE,
    "ObjectStorage":     NODE_DATA_SOURCE,
    "Cache":             NODE_TOOL,
    "LLMProvider":       NODE_EXTERNAL,
    "ExternalAPI":       NODE_EXTERNAL,
    "Messaging":         NODE_EXTERNAL,
    "Search":            NODE_EXTERNAL,
}


# ── Graph Builder (Builder Pattern) ───────────────────────────────────────────

class GraphBuilder:
    """
    Fluent builder that constructs an architecture graph from agent data.

    Usage:
        graph = (
            GraphBuilder()
            .add_agent(agent_info)
            .add_tool(agent_id, tool_usage)
            .add_relation(data_source_relation)
            .build()
        )
    """

    def __init__(self):
        self._graph = nx.DiGraph() if _NX_AVAILABLE else None
        self._agents:       Dict[str, Dict[str, Any]] = {}
        self._tools:        Dict[str, Dict[str, Any]] = {}
        self._sources:      Dict[str, Dict[str, Any]] = {}
        self._edges:        List[Dict[str, Any]]       = []
        # Code-level graph (import analysis)
        self._code_nodes:   List[Dict[str, Any]]       = []
        self._code_edges:   List[Dict[str, Any]]       = []
        self._code_node_ids: set                        = set()

    # ── Fluent Builder Methods ────────────────────────────────────────────

    def add_agent(self, agent: AgentInfo) -> GraphBuilder:
        node_id = f"agent:{agent.agent_id[:8]}"
        data = {
            "id":        node_id,
            "label":     agent.name,
            "type":      NODE_AGENT,
            "framework": agent.framework.value,
            "runtime":   agent.runtime.value,
            "provider":  agent.provider.value,
            "risk_score": agent.risk_score,
            "color":     CATEGORY_COLOURS[NODE_AGENT],
        }
        self._agents[agent.agent_id] = {"node_id": node_id, "data": data}
        if self._graph is not None:
            self._graph.add_node(node_id, **data)
        return self

    def add_tool(self, agent_id: str, tool_name: str, category: ToolCategory) -> GraphBuilder:
        node_id   = f"tool:{tool_name.lower().replace(' ', '_')}"
        node_type = TOOL_CATEGORY_TO_NODE_TYPE.get(category.value, NODE_TOOL)
        data = {
            "id":       node_id,
            "label":    tool_name,
            "type":     node_type,
            "category": category.value,
            "color":    CATEGORY_COLOURS.get(node_type, "#999"),
        }
        self._tools[tool_name] = {"node_id": node_id, "data": data}
        if self._graph is not None and not self._graph.has_node(node_id):
            self._graph.add_node(node_id, **data)

        # Edge: agent → tool
        agent_node = self._agents.get(agent_id, {}).get("node_id")
        if agent_node:
            edge_type = EDGE_CALLS if node_type == NODE_EXTERNAL else EDGE_USES
            edge = {"source": agent_node, "target": node_id, "relation": edge_type}
            self._edges.append(edge)
            if self._graph is not None:
                self._graph.add_edge(agent_node, node_id, relation=edge_type)
        return self

    def add_relation(self, rel: DataSourceRelation) -> GraphBuilder:
        src_node_id = f"ds:{rel.data_source.lower().replace(' ', '_').replace('/', '_')[:32]}"
        data = {
            "id":          src_node_id,
            "label":       rel.data_source,
            "type":        NODE_DATA_SOURCE,
            "is_sensitive": rel.is_sensitive,
            "color":        "#FF9F43" if rel.is_sensitive else CATEGORY_COLOURS[NODE_DATA_SOURCE],
        }
        if src_node_id not in self._sources:
            self._sources[src_node_id] = {"node_id": src_node_id, "data": data}
            if self._graph is not None:
                self._graph.add_node(src_node_id, **data)

        if rel.is_sensitive and self._graph is not None:
            self._graph.nodes[src_node_id]["color"] = "#FF9F43"

        # Edge: tool → data source
        tool_node = self._tools.get(rel.tool_name, {}).get("node_id")
        if tool_node:
            edge = {"source": tool_node, "target": src_node_id, "relation": EDGE_ACCESSES, "access_type": rel.access_type}
            if edge not in self._edges:
                self._edges.append(edge)
                if self._graph is not None:
                    self._graph.add_edge(tool_node, src_node_id, relation=EDGE_ACCESSES, access_type=rel.access_type)
        return self

    def add_code_analysis(self, agent_id: str, code_graph: Dict[str, Any]) -> GraphBuilder:
        """
        Ingest the output of xenon_code_analyzer.code_analysis_to_graph_nodes()
        and merge it into the code-level graph layer.
        """
        agent_node_id = self._agents.get(agent_id, {}).get("node_id", f"agent:{agent_id[:8]}")

        for node in code_graph.get("nodes", []):
            nid = node["id"]
            if nid not in self._code_node_ids:
                self._code_node_ids.add(nid)
                self._code_nodes.append(node)

        for edge in code_graph.get("edges", []):
            # Replace placeholder agent_node_id with actual
            e = dict(edge)
            if e["source"] == agent_node_id or True:   # always correct source
                e["source"] = agent_node_id
            self._code_edges.append(e)

        for node in code_graph.get("resource_nodes", []):
            nid = node["id"]
            if nid not in self._code_node_ids:
                self._code_node_ids.add(nid)
                self._code_nodes.append(node)

        for edge in code_graph.get("resource_edges", []):
            e = dict(edge)
            e["source"] = agent_node_id
            self._code_edges.append(e)

        return self

    def build(self) -> ArchitectureGraph:
        """Materialise the graph and produce the final ArchitectureGraph model."""
        nodes = (
            [d["data"] for d in self._agents.values()] +
            [d["data"] for d in self._tools.values()] +
            [d["data"] for d in self._sources.values()]
        )
        return ArchitectureGraph(
            nodes=nodes,
            edges=self._edges,
            code_nodes=self._code_nodes,
            code_edges=self._code_edges,
            mermaid=self._build_mermaid(),
            mermaid_code=self._build_mermaid_code(),
            summary={
                "agents":        len(self._agents),
                "tools":         len(self._tools),
                "data_sources":  len(self._sources),
                "edges":         len(self._edges),
                "code_nodes":    len(self._code_nodes),
                "code_edges":    len(self._code_edges),
            },
        )

    # ── Mermaid Diagram Export ─────────────────────────────────────────────

    def _build_mermaid(self) -> str:
        lines = ["graph LR"]
        lines.append("    %% AI Agent Architecture — SecureAI Discovery Engine")

        # Style classes
        lines.append("    classDef agent fill:#6C63FF,color:#fff,stroke:#4a42d4")
        lines.append("    classDef tool fill:#00B4D8,color:#fff,stroke:#0090b0")
        lines.append("    classDef storage fill:#43D399,color:#fff,stroke:#2aa870")
        lines.append("    classDef external fill:#FF6B6B,color:#fff,stroke:#cc4444")
        lines.append("    classDef sensitive fill:#FF9F43,color:#fff,stroke:#cc7a2a")

        # Nodes
        for item in self._agents.values():
            d = item["data"]
            safe_id = _safe_id(d["id"])
            lines.append(f'    {safe_id}(["{d["label"]}\\n{d["framework"]}"]):::agent')

        for item in self._tools.values():
            d = item["data"]
            safe_id = _safe_id(d["id"])
            cls = "external" if d["type"] == NODE_EXTERNAL else "tool"
            lines.append(f'    {safe_id}["{d["label"]}"]:::{cls}')

        for item in self._sources.values():
            d = item["data"]
            safe_id = _safe_id(d["id"])
            cls = "sensitive" if d.get("is_sensitive") else "storage"
            lines.append(f'    {safe_id}[("{d["label"]}")]:::{cls}')

        # Edges
        for edge in self._edges:
            src = _safe_id(edge["source"])
            tgt = _safe_id(edge["target"])
            rel = edge.get("relation", "→")
            lines.append(f'    {src} -->|"{rel}"| {tgt}')

        return "\n".join(lines)

    def _build_mermaid_code(self) -> str:
        """Generate a Mermaid diagram for the CODE IMPORT graph layer."""
        if not self._code_nodes:
            return ""

        lines = ["graph LR"]
        lines.append("    %% AI Agent Code Import Graph — SecureAI")
        lines.append("    classDef agent fill:#6C63FF,color:#fff,stroke:#4a42d4")
        lines.append("    classDef ai_framework fill:#8b5cf6,color:#fff,stroke:#6d28d9")
        lines.append("    classDef llm fill:#06b6d4,color:#fff,stroke:#0e7490")
        lines.append("    classDef vector_db fill:#10b981,color:#fff,stroke:#059669")
        lines.append("    classDef storage fill:#f59e0b,color:#fff,stroke:#b45309")
        lines.append("    classDef database fill:#3b82f6,color:#fff,stroke:#1d4ed8")
        lines.append("    classDef cache fill:#ec4899,color:#fff,stroke:#be185d")
        lines.append("    classDef queue fill:#84cc16,color:#fff,stroke:#4d7c0f")
        lines.append("    classDef external_api fill:#ef4444,color:#fff,stroke:#b91c1c")
        lines.append("    classDef observability fill:#a78bfa,color:#fff,stroke:#7c3aed")
        lines.append("    classDef code_resource fill:#FF9F43,color:#fff,stroke:#cc7a2a")

        # Agent nodes
        for item in self._agents.values():
            d = item["data"]
            safe_id = _safe_id(d["id"])
            lines.append(f'    {safe_id}(["{d["label"]}"]):::agent')

        # Code/library nodes
        for node in self._code_nodes:
            nid = _safe_id(node["id"])
            label = node["label"]
            location_icon = "☁" if node.get("location") == "internal_cloud" else "🌐"
            ntype = node.get("type", "external_api").replace("code_", "")
            shape_open, shape_close = "[", "]"  # default
            if ntype in ("ai_framework", "llm"):
                shape_open, shape_close = "[[", "]]"   # subroutine
            elif ntype in ("vector_db", "database"):
                shape_open, shape_close = "[(", ")]"   # cylinder
            elif ntype == "code_resource":
                shape_open, shape_close = "[(", ")]"   # cylinder
            lines.append(f'    {nid}{shape_open}"{location_icon} {label}"{shape_close}:::{ntype}')

        # Edges
        for edge in self._code_edges:
            src = _safe_id(edge["source"])
            tgt = _safe_id(edge["target"])
            rel = edge.get("relation", "uses")
            lines.append(f'    {src} -.->|"{rel}"| {tgt}')

        return "\n".join(lines)

    # ── Static Factory ─────────────────────────────────────────────────────

    @classmethod
    def from_agents(
        cls,
        agents: List[AgentInfo],
        relations: List[DataSourceRelation],
        code_analyses: Optional[Dict[str, Any]] = None,
    ) -> ArchitectureGraph:
        """
        Convenience static factory: build graph from agent list + relation list
        + optional code analysis results.
        """
        from xenon_code_analyzer import code_analysis_to_graph_nodes

        builder = cls()
        for agent in agents:
            builder.add_agent(agent)
            for tool in agent.tools:
                builder.add_tool(agent.agent_id, tool.tool_name, tool.category)

            # Inject code import graph layer if available
            if code_analyses and agent.name in code_analyses:
                ca = code_analyses[agent.name]
                agent_node_id = f"agent:{agent.agent_id[:8]}"
                code_graph = code_analysis_to_graph_nodes(ca, agent_node_id)
                builder.add_code_analysis(agent.agent_id, code_graph)

        for rel in relations:
            builder.add_relation(rel)

        return builder.build()


# ── NetworkX Graph Utilities ──────────────────────────────────────────────────

def graph_to_adjacency_dict(graph: ArchitectureGraph) -> Dict[str, List[str]]:
    """Return a simple adjacency dict for lightweight JSON consumption."""
    adj: Dict[str, List[str]] = {}
    for edge in graph.edges:
        src_label = edge["source"]
        tgt_label = edge["target"]
        adj.setdefault(src_label, []).append(tgt_label)
    return adj


def compute_graph_metrics(agents: List[AgentInfo], relations: List[DataSourceRelation]) -> Dict[str, Any]:
    """Compute basic graph metrics: degree centrality, reachability."""
    if not _NX_AVAILABLE:
        return {}
    G = nx.DiGraph()
    for agent in agents:
        G.add_node(agent.name, type=NODE_AGENT)
        for tool in agent.tools:
            G.add_node(tool.tool_name, type=NODE_TOOL)
            G.add_edge(agent.name, tool.tool_name)
    for rel in relations:
        G.add_node(rel.data_source, type=NODE_DATA_SOURCE)
        G.add_edge(rel.tool_name, rel.data_source)

    centrality = nx.degree_centrality(G)
    return {
        "node_count":        G.number_of_nodes(),
        "edge_count":        G.number_of_edges(),
        "is_dag":            nx.is_directed_acyclic_graph(G),
        "top_central_nodes": sorted(centrality, key=centrality.get, reverse=True)[:5],
        "average_degree":    round(sum(dict(G.degree()).values()) / max(G.number_of_nodes(), 1), 2),
    }


# ── Utilities ─────────────────────────────────────────────────────────────────

def _safe_id(node_id: str) -> str:
    """Convert node IDs to Mermaid-safe alphanumeric identifiers."""
    return re.sub(r"[^a-zA-Z0-9_]", "_", node_id)


import re  # noqa: E402 (needed by _safe_id above)


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
