"""
=================================================================================
PROJECT:     Secure AI System
MODULE:      Agent Architecture Discovery Engine
FILE:        palladium_router.py
DESIGN PATTERN: Router — FastAPI router exposing all discovery endpoints;
             acts as the public API adapter for the discovery engine.
DESCRIPTION: REST API layer — FastAPI router providing endpoints for
             discovered agents, architecture graphs, tools, data sources,
             and scan triggering.
             Group 10 (Palladium) / Group 11 (Silver) — precious interface.
=================================================================================
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from argon_models import (
    AgentArchitectureReport, AgentInfo, CloudProvider, 
    DataSourceRelation, ScanConfig, ScanMetadata
)

logger = logging.getLogger(__name__)

# This will be injected by the main facade
discovery_engine = None

router = APIRouter(prefix="/agents", tags=["Discovery"])


@router.get("/discovered", response_model=List[AgentInfo])
async def get_discovered_agents():
    """Return the list of all AI agents discovered in the last scan."""
    if not discovery_engine or not discovery_engine.last_report:
        raise HTTPException(status_code=404, detail="No scan report available. Run /scan first.")
    return discovery_engine.last_report.agent_inventory


@router.get("/architecture")
async def get_architecture():
    """Return the full AI architecture graph (nodes, edges, and Mermaid)."""
    if not discovery_engine or not discovery_engine.last_report:
        raise HTTPException(status_code=404, detail="No scan report available.")
    return discovery_engine.last_report.architecture


@router.get("/tools")
async def get_tools_inventory():
    """Return an aggregated inventory of tools used by all agents."""
    if not discovery_engine or not discovery_engine.last_report:
        raise HTTPException(status_code=404, detail="No scan report available.")
    
    inventory = []
    for agent in discovery_engine.last_report.agent_inventory:
        for tool in agent.tools:
            inventory.append({
                "agent":    agent.name,
                "tool":     tool.tool_name,
                "category": tool.category.value,
                "confidence": tool.confidence
            })
    return inventory


@router.get("/data-sources", response_model=List[DataSourceRelation])
async def get_data_sources():
    """Return all discovered Agent → Tool → Data Source relationships."""
    if not discovery_engine or not discovery_engine.last_report:
        raise HTTPException(status_code=404, detail="No scan report available.")
    return discovery_engine.last_report.data_relations


@router.post("/scan")
async def trigger_scan(
    config: ScanConfig,
    background_tasks: BackgroundTasks
):
    """
    Trigger a new asynchronous cloud discovery scan.
    
    If 'DEMO' provider is selected, it completes instantly with simulated data.
    """
    if not discovery_engine:
        raise HTTPException(status_code=500, detail="Discovery engine not initialised.")
    
    # Check if a scan is already running
    if discovery_engine.is_scanning:
        return {"status": "error", "message": "A scan is already in progress."}

    # Live scans run in background
    background_tasks.add_task(discovery_engine.run_scan, config)
    return {"status": "accepted", "message": f"Discovery scan started for {config.provider.value}"}


@router.get("/report", response_model=Optional[AgentArchitectureReport])
async def get_full_report():
    """Return the complete, most recent architecture and risk report."""
    if not discovery_engine or not discovery_engine.last_report:
        return None
    return discovery_engine.last_report


@router.get("/status")
async def get_engine_status():
    """Return current discovery engine status (idle/scanning) and metadata."""
    if not discovery_engine:
        return {"status": "uninitialised"}
    
    return {
        "is_scanning": discovery_engine.is_scanning,
        "last_scan_at": discovery_engine.last_report.generated_at if discovery_engine.last_report else None,
        "mode": "production" if any([discovery_engine.aws_available, discovery_engine.gcp_available]) else "demo-only"
    }


"""
===========================
COPYRIGHT:   (c) 2026 SECURE AI All Rights Reserved.
===========================
"""
