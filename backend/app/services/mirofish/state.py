"""MiroFish LangGraph state definition."""
from __future__ import annotations
from typing import Any, TypedDict


class MiroFishState(TypedDict, total=False):
    # Input
    event_text: str
    event_start: str
    event_end: str | None
    phase: str
    phase_multiplier: float
    duration_days: int
    scenario: str | None

    # Node 1 output: entity extraction
    entities: dict[str, Any]          # LLM-extracted structured entities
    entity_confidence: float

    # Node 2 output: spawned sub-agents manifest
    agents: list[dict[str, Any]]      # [{name, role, weight}]

    # Node 3 output: simulation results
    kg_nodes: list[dict[str, Any]]
    kg_links: list[dict[str, Any]]
    demand_adj: list[dict[str, Any]]
    bom_impact: list[dict[str, Any]]
    eco_cascade: dict[str, Any]
    forecast: dict[str, Any]

    # Node 4 output: packed impact summary
    impact_summary: dict[str, Any]
    pva_rows: list[dict[str, Any]]

    # Derived module payloads for frontend tabs 4/5/6
    module4: dict[str, Any]
    module5: dict[str, Any]
    module6: dict[str, Any]

    # Control
    errors: list[str]
    stream_events: list[str]         # SSE event log for frontend
