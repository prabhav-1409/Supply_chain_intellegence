"""Module 2 & 3: World Simulator — main SSE simulation endpoint."""
import asyncio
import json
import logging
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session, SimulationORM
from app.services.module_payloads import build_module_payloads
from app.services.mirofish.graph import mirofish_graph
from app.services.mirofish.state import MiroFishState

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/simulate", tags=["simulate"])


class SimulateRequest(BaseModel):
    event_text: str
    event_start: str = "2026-04-24"
    event_end: str | None = None
    phase: str = "acute"
    phase_multiplier: float = 1.4
    duration_days: int = 30
    scenario: str | None = None


@router.post("/run")
async def run_simulation(
    req: SimulateRequest,
    db: AsyncSession = Depends(get_session),
):
    """
    Runs MiroFish multi-agent graph and returns full simulation result.
    Use /run/stream for SSE streaming version.
    """
    initial_state = MiroFishState(
        event_text=req.event_text,
        event_start=req.event_start,
        event_end=req.event_end,
        phase=req.phase,
        phase_multiplier=req.phase_multiplier,
        duration_days=req.duration_days,
        scenario=req.scenario,
        errors=[],
        stream_events=[],
    )

    result = await mirofish_graph.ainvoke(initial_state)
    module_payloads = build_module_payloads(
        entities=result.get("entities"),
        demand_adj=result.get("demand_adj"),
        bom_impact=result.get("bom_impact"),
        pva_rows=result.get("pva_rows"),
        phase_multiplier=req.phase_multiplier,
        duration_days=req.duration_days,
    )
    result.update(module_payloads)

    # Persist to database
    sim = SimulationORM(
        event_text=req.event_text,
        event_start=req.event_start,
        event_end=req.event_end,
        phase=req.phase,
        phase_multiplier=req.phase_multiplier,
        duration_days=req.duration_days,
        scenario=req.scenario,
        kg_nodes=result.get("kg_nodes"),
        kg_links=result.get("kg_links"),
        demand_adj=result.get("demand_adj"),
        bom_impact=result.get("bom_impact"),
        eco_cascade=result.get("eco_cascade"),
        entities=result.get("entities"),
        agents=result.get("agents"),
        forecast=result.get("forecast"),
        impact_summary=result.get("impact_summary"),
        pva_rows=result.get("pva_rows"),
        module4_payload=result.get("module4"),
        module5_payload=result.get("module5"),
        module6_payload=result.get("module6"),
    )
    db.add(sim)
    await db.commit()
    await db.refresh(sim)

    return {
        "simulation_id": sim.id,
        "entities": result.get("entities"),
        "agents": result.get("agents"),
        "kg_nodes": result.get("kg_nodes"),
        "kg_links": result.get("kg_links"),
        "demand_adj": result.get("demand_adj"),
        "bom_impact": result.get("bom_impact"),
        "eco_cascade": result.get("eco_cascade"),
        "forecast": result.get("forecast"),
        "impact_summary": result.get("impact_summary"),
        "pva_rows": result.get("pva_rows"),
        "module4": result.get("module4"),
        "module5": result.get("module5"),
        "module6": result.get("module6"),
        "stream_events": result.get("stream_events"),
        "errors": result.get("errors"),
    }


@router.post("/run/stream")
async def run_simulation_stream(req: SimulateRequest):
    """SSE streaming version — emits progress events then final payload."""

    async def event_generator() -> AsyncGenerator[dict, None]:
        yield {"event": "status", "data": json.dumps({"msg": "MiroFish simulation starting…"})}
        await asyncio.sleep(0.05)

        initial_state = MiroFishState(
            event_text=req.event_text,
            event_start=req.event_start,
            event_end=req.event_end,
            phase=req.phase,
            phase_multiplier=req.phase_multiplier,
            duration_days=req.duration_days,
            scenario=req.scenario,
            errors=[],
            stream_events=[],
        )

        # Stream node-level updates by running graph in a task and polling stream_events
        result_holder: list[MiroFishState] = []
        error_holder: list[Exception] = []

        async def run_graph():
            try:
                r = await mirofish_graph.ainvoke(initial_state)
                result_holder.append(r)
            except Exception as ex:
                error_holder.append(ex)

        task = asyncio.create_task(run_graph())

        PHASE_MESSAGES = [
            (0.5, "entity_extraction", "Extracting event entities…"),
            (1.5, "agent_spawner",     "Spawning simulation agents…"),
            (3.0, "world_simulation",  "Running econometric models…"),
            (5.0, "impact_packer",     "Packing impact summary…"),
        ]

        for delay, node, msg in PHASE_MESSAGES:
            await asyncio.sleep(delay)
            yield {"event": "node_progress", "data": json.dumps({"node": node, "msg": msg})}

        await task

        if error_holder:
            yield {"event": "error", "data": json.dumps({"error": str(error_holder[0])})}
            return

        result = result_holder[0]
        module_payloads = build_module_payloads(
            entities=result.get("entities"),
            demand_adj=result.get("demand_adj"),
            bom_impact=result.get("bom_impact"),
            pva_rows=result.get("pva_rows"),
            phase_multiplier=req.phase_multiplier,
            duration_days=req.duration_days,
        )
        result.update(module_payloads)

        # Stream individual agent completions
        for ev in result.get("stream_events", []):
            yield {"event": "agent_event", "data": json.dumps({"event": ev})}
            await asyncio.sleep(0.02)

        # Final payload
        payload = {
            "entities":       result.get("entities"),
            "agents":         result.get("agents"),
            "kg_nodes":       result.get("kg_nodes"),
            "kg_links":       result.get("kg_links"),
            "demand_adj":     result.get("demand_adj"),
            "bom_impact":     result.get("bom_impact"),
            "eco_cascade":    result.get("eco_cascade"),
            "forecast":       result.get("forecast"),
            "impact_summary": result.get("impact_summary"),
            "pva_rows":       result.get("pva_rows"),
            "module4":        result.get("module4"),
            "module5":        result.get("module5"),
            "module6":        result.get("module6"),
            "errors":         result.get("errors"),
        }
        yield {"event": "result", "data": json.dumps(payload)}
        yield {"event": "done",   "data": json.dumps({"msg": "Simulation complete"})}

    return EventSourceResponse(event_generator())


@router.get("/history")
async def get_simulation_history(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(SimulationORM).order_by(desc(SimulationORM.created_at)).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": r.id,
            "event_text": r.event_text[:80],
            "phase": r.phase,
            "duration_days": r.duration_days,
            "has_module_artifacts": bool(r.module4_payload and r.module5_payload and r.module6_payload),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/{simulation_id}")
async def get_simulation_artifacts(
    simulation_id: int,
    db: AsyncSession = Depends(get_session),
):
    stmt = select(SimulationORM).where(SimulationORM.id == simulation_id)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        return {"error": "simulation_not_found", "simulation_id": simulation_id}

    return {
        "simulation_id": row.id,
        "event_text": row.event_text,
        "event_start": row.event_start,
        "event_end": row.event_end,
        "phase": row.phase,
        "phase_multiplier": row.phase_multiplier,
        "duration_days": row.duration_days,
        "scenario": row.scenario,
        "entities": row.entities,
        "agents": row.agents,
        "kg_nodes": row.kg_nodes,
        "kg_links": row.kg_links,
        "demand_adj": row.demand_adj,
        "bom_impact": row.bom_impact,
        "eco_cascade": row.eco_cascade,
        "forecast": row.forecast,
        "impact_summary": row.impact_summary,
        "pva_rows": row.pva_rows,
        "module4": row.module4_payload,
        "module5": row.module5_payload,
        "module6": row.module6_payload,
        "created_at": row.created_at.isoformat(),
    }
