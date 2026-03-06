"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        tin_antimony_facade.py
DESIGN PATTERN: Facade — The main orchestrator that ties all components
             together. Provides a high-level API to scan cloud environments,
             detect agents, analyse logs, and build graphs.
DESCRIPTION: Facade Pattern — The main orchestrator that ties all components
             together. Provides a high-level API to scan cloud environments,
             detect agents, analyse logs, and build graphs.
             Group 14 (Tin) / Group 51 (Antimony) — structural alloys.
=================================================================================
"""

from __future__ import annotations

import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Import local modules (new design-pattern named files)
from argon_models import (
    AgentArchitectureReport, AgentInfo, CloudProvider, DataSourceRelation,
    ScanConfig, ScanMetadata, CodeAnalysisSummary, CodeImport, CodeResourceRef
)
from phosphorus_strategy import ConnectorFactory
from chlorine_factory import ScannerFactory, AgentBuilder
from iron_chain import AnalysisPipeline
from gallium_observer import RiskAnalyzer
from copper_builder import GraphBuilder
from xenon_code_analyzer import CodeAnalyzer, CodeFetcher

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("SecureAI.Discovery")


# ── Discovery Engine Facade ───────────────────────────────────────────────────

class DiscoveryEngine:
    """
    Facade class that orchestrates the entire discovery process.
    Simplifies complex subsystem interactions into a single 'run_scan' method.
    """

    def __init__(self):
        self.last_report: Optional[AgentArchitectureReport] = None
        self.is_scanning: bool = False
        
        # Check availability
        self.aws_available = ConnectorFactory.create(CloudProvider.AWS).is_available()
        self.gcp_available = ConnectorFactory.create(CloudProvider.GCP).is_available()
        
        logger.info("Discovery Engine initialised [AWS=%s, GCP=%s]", 
                    self.aws_available, self.gcp_available)

    def run_scan(self, config: ScanConfig) -> AgentArchitectureReport:
        """
        Executes a full discovery pipeline:
        1. Connect & Discover Workloads (Factory/Strategy)
        2. Identify AI Agents (Factory)
        3. Analyse Interactions & Tools (Chain of Responsibility)
        4. Detect Security Risks
        5. Build Architecture Graph (Builder)
        6. Generate Final Report
        """
        start_time = time.time()
        self.is_scanning = True
        logger.info("Starting scan for %s...", config.provider.value)

        try:
            # 1. & 2. Discovery & Framework Detection
            credentials = {
                "aws_access_key": config.aws_access_key,
                "aws_secret_key": config.aws_secret_key,
                "aws_session_token": config.aws_session_token,
                "gcp_service_account": config.gcp_service_account
            }
            scanner = ScannerFactory.create(
                config.provider, 
                region=config.aws_region, 
                gcp_project=config.gcp_project,
                credentials=credentials
            )
            workloads = scanner.scan()
            
            # Step 1: Initial profiling for ALL candidates
            builder = AgentBuilder()
            all_candidates: List[AgentInfo] = []
            breakdown = {}
            
            for wl in workloads:
                rt_name = wl.runtime_type.value
                breakdown[rt_name] = breakdown.get(rt_name, 0) + 1
                all_candidates.append(builder.build(wl))

            # Step 2: Code Import Analysis (fetch source → parse imports)
            # We run this on ALL workloads to discover 'hidden' agents via code
            logger.info("Starting code analysis for %d workloads to identify agents...", len(all_candidates))
            fetcher = CodeFetcher(
                connector_type=config.provider.value,
                aws_client_factory=getattr(scanner._connector, '_get_client', None),
                gcp_project=config.gcp_project or "",
            )
            code_analyzer = CodeAnalyzer(fetcher)
            code_analyses_raw: Dict[str, Any] = {}

            for agent in all_candidates:
                ca_raw = code_analyzer.analyze(agent.name, agent.runtime.value)
                code_analyses_raw[agent.name] = ca_raw

                # Attach summary to AgentInfo
                agent.code_analysis = CodeAnalysisSummary(
                    workload_name=agent.name,
                    files_analysed=ca_raw.files_analysed,
                    imports_found=[
                        CodeImport(
                            library_name=f.library_name, category=f.category,
                            location=f.location, source_file=f.source_file,
                        ) for f in ca_raw.import_findings
                    ],
                    resource_refs=[
                        CodeResourceRef(
                            resource_type=r.resource_type, value=r.value,
                            is_sensitive=any(kw in r.value.lower() for kw in ["prod", "sensitive", "payroll", "pii", "nda"]),
                            source_file=r.source_file,
                        ) for r in ca_raw.resource_refs
                    ],
                    fetch_error=ca_raw.fetch_error,
                    source=ca_raw.source,
                )

            # Step 3: Strictly filter for AI Agents
            # Criteria: Metadata signals (tags/env) OR Code signals (AI imports)
            enriched_agents: List[AgentInfo] = []
            ai_agents_count = 0
            
            for agent in all_candidates:
                # Check metadata signals (already detected by AgentBuilder using FrameworkDetector)
                has_metadata_signal = agent.framework != "Unknown" or len(agent.env_signals) > 0
                
                # Check code signals: category in [ai_framework, llm, vector_db]
                has_code_signal = any(
                    imp.category in ["ai_framework", "llm", "vector_db"]
                    for imp in agent.code_analysis.imports_found
                )
                
                if has_metadata_signal or has_code_signal:
                    enriched_agents.append(agent)
                    ai_agents_count += 1
                    logger.info("  [Agent Found] %s (Metadata: %s, Code: %s)", 
                                agent.name, has_metadata_signal, has_code_signal)

            # Step 4: Tool and Interaction Analysis (only for detected agents)
            pipeline = AnalysisPipeline(scanner._connector, log_hours=config.log_hours)
            enriched_agents, relations = pipeline.analyse_all(enriched_agents)

            # Step 5: Risk Analysis
            risk_engine = RiskAnalyzer()
            findings = risk_engine.analyse_all(enriched_agents, relations)
            overall_score = risk_engine.portfolio_risk_score(enriched_agents)

            # Step 6: Graph Building
            graph = GraphBuilder.from_agents(enriched_agents, relations, code_analyses=code_analyses_raw)

            # 6. Report Generation
            metadata = ScanMetadata(
                provider=config.provider,
                workloads_scanned=len(workloads),
                agents_found=ai_agents_count,
                service_breakdown=breakdown,
                duration_ms=(time.time() - start_time) * 1000,
                mode="live"
            )
            metadata.completed_at = datetime.now(timezone.utc)

            report = AgentArchitectureReport(
                scan_metadata=metadata,
                agent_inventory=enriched_agents,
                risk_findings=findings,
                data_relations=relations,
                architecture=graph,
                overall_risk_score=overall_score,
                executive_summary=risk_engine.generate_executive_summary(enriched_agents, findings)
            )

            self.last_report = report
            logger.info("Scan completed successfully. Breakdown: %s", breakdown)
            return report

        finally:
            self.is_scanning = False


# ── Main Entrypoint ────────────────────────────────────────────────────────────

def create_app() -> FastAPI:
    """FastAPI application factory."""
    app = FastAPI(
        title="Secure AI — Agent Architecture Discovery Engine",
        description="Automated discovery and risk analysis of AI agents in cloud environments.",
        version="1.0.0"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Initialise the singleton engine
    engine = DiscoveryEngine()

    # Inject engine into router module
    import palladium_router as api
    api.discovery_engine = engine

    app.include_router(api.router)

    @app.get("/health")
    async def health_check():
        return {
            "status": "online",
            "service": "Discovery Engine",
            "version": "1.0.0",
            "uptime_secs": int(time.time() - start_uptime)
        }

    # Removed initial demo scan to ensure only original data is used.
    # @app.on_event("startup")
    # async def startup_event():
    #     logger.info("Service starting up. Running initial demo scan...")
    #     engine.run_scan(ScanConfig(provider=CloudProvider.DEMO))

    return app


start_uptime = time.time()

if __name__ == "__main__":
    # Ensure port is configurable
    port = int(os.getenv("DISCOVERY_PORT", 8090))
    app = create_app()
    print(f"Agent Discovery Engine: Starting on port {port}")
    uvicorn.run(app, host="0.0.0.0", port=port)


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
