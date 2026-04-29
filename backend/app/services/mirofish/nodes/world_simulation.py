"""Node 3: World Simulation — runs econometric models and LLM KG builder."""
import json
import logging
from dataclasses import asdict
from app.services.llm import generate_structured
from app.services.mirofish.state import MiroFishState
from app.services.mirofish.prompts import KG_BUILDER_SYSTEM, KG_BUILDER_HUMAN
from app.services.econometrics import compute_full_cascade
from app.services.forecasting import get_full_forecast

logger = logging.getLogger(__name__)

# Category colours for KG nodes
CAT_COLORS = ["#ef4444", "#06b6d4", "#f59e0b", "#8b5cf6", "#10b981"]

FALLBACK_KG = {
    "nodes": [
        {"id": 0, "name": "Event\nEpicenter",    "category": 0, "symbolSize": 52},
        {"id": 1, "name": "Region Affected",     "category": 1, "symbolSize": 36},
        {"id": 2, "name": "Primary Commodity",   "category": 2, "symbolSize": 32},
        {"id": 3, "name": "Key Actor",            "category": 3, "symbolSize": 28},
        {"id": 4, "name": "Supply Disruption",   "category": 4, "symbolSize": 34},
        {"id": 5, "name": "Trade Route",         "category": 1, "symbolSize": 28},
        {"id": 6, "name": "Downstream Sector",   "category": 2, "symbolSize": 26},
        {"id": 7, "name": "Price Shock",         "category": 4, "symbolSize": 30},
        {"id": 8, "name": "GDP Impact",          "category": 4, "symbolSize": 28},
        {"id": 9, "name": "Jobs at Risk",        "category": 4, "symbolSize": 26},
    ],
    "links": [
        {"source": 0, "target": 1, "label": "occurs in"},
        {"source": 0, "target": 3, "label": "involves"},
        {"source": 1, "target": 5, "label": "disrupts"},
        {"source": 5, "target": 2, "label": "blocks"},
        {"source": 2, "target": 4, "label": "causes"},
        {"source": 4, "target": 7, "label": "triggers"},
        {"source": 4, "target": 6, "label": "affects"},
        {"source": 7, "target": 8, "label": "leads to"},
        {"source": 8, "target": 9, "label": "results in"},
        {"source": 3, "target": 0, "label": "escalates"},
    ],
}


def _enrich_kg_nodes(nodes: list[dict], entities: dict) -> list[dict]:
    """Replace generic node names with event-specific labels where possible."""
    location = entities.get("primary_location", "")
    sector = entities.get("primary_sector", "").replace("_", " ").title()
    routes = entities.get("disrupted_routes", [])
    actors = entities.get("key_entities", [])
    summary = entities.get("summary", "Event")

    label_map = {
        "Event\nEpicenter": summary[:30] + ("\nEpicenter" if len(summary) > 30 else ""),
        "Region Affected": location or "Region Affected",
        "Primary Commodity": sector or "Primary Commodity",
        "Trade Route": routes[0] if routes else "Trade Route",
        "Key Actor": actors[0] if actors else "Key Actor",
    }

    enriched = []
    for node in nodes:
        n = dict(node)
        name = n.get("name", "")
        if name in label_map:
            n["name"] = label_map[name]
        cat = n.get("category", 0)
        n.setdefault("itemStyle", {"color": CAT_COLORS[cat % len(CAT_COLORS)]})
        enriched.append(n)
    return enriched


async def world_simulation_node(state: MiroFishState) -> MiroFishState:
    entities = state.get("entities", {})
    event_text = state.get("event_text", "")
    phase_mult = state.get("phase_multiplier", 1.4)
    errors = state.get("errors", [])
    stream_events = state.get("stream_events", [])

    stream_events.append("agent:world_simulation:started")

    # -------------------------------------------------------------------------
    # 1. Knowledge Graph via LLM
    # -------------------------------------------------------------------------
    stream_events.append("agent:knowledge_graph_builder:running")
    try:
        kg_raw = await generate_structured(
            system=KG_BUILDER_SYSTEM,
            user=KG_BUILDER_HUMAN.format(
                event_text=event_text,
                entities_json=json.dumps(entities, indent=2),
            ),
        )
        kg_nodes = kg_raw.get("nodes", FALLBACK_KG["nodes"])
        kg_links = kg_raw.get("links", FALLBACK_KG["links"])
        stream_events.append(f"agent:knowledge_graph_builder:done:{len(kg_nodes)}_nodes")
    except Exception as e:
        logger.warning(f"KG builder LLM failed, using fallback: {e}")
        kg_nodes = _enrich_kg_nodes(FALLBACK_KG["nodes"], entities)
        kg_links = FALLBACK_KG["links"]
        errors.append(f"kg_builder_llm_failed: {str(e)[:80]}")
        stream_events.append("agent:knowledge_graph_builder:fallback")

    # Add colours to all nodes
    for node in kg_nodes:
        cat = node.get("category", 0)
        node.setdefault("itemStyle", {"color": CAT_COLORS[cat % len(CAT_COLORS)]})

    # -------------------------------------------------------------------------
    # 2. Economic Cascade (deterministic models)
    # -------------------------------------------------------------------------
    stream_events.append("agent:gdp_impact_estimator:running")
    cascade = compute_full_cascade(entities, phase_mult)
    stream_events.append("agent:gdp_impact_estimator:done")

    stream_events.append("agent:supply_chain_tracer:running")
    # BOM is already inside cascade
    stream_events.append("agent:supply_chain_tracer:done")

    # -------------------------------------------------------------------------
    # 3. Demand Forecast with shock
    # -------------------------------------------------------------------------
    stream_events.append("agent:demand_forecaster:running")
    shock_pct = -(entities.get("disruption_magnitude_pct", 20) * 0.6)  # rough demand shock
    forecast = get_full_forecast(
        category="it_hardware",
        shock_pct=shock_pct,
        phase_mult=phase_mult,
        horizon_weeks=12,
    )
    stream_events.append("agent:demand_forecaster:done")

    # Serialise cascade to plain dicts
    eco_cascade = {
        "industry_disruption": [asdict(d) for d in cascade.industry_disruption],
        "gdp_impact":          [asdict(d) for d in cascade.gdp_impact],
        "employment":          [asdict(d) for d in cascade.employment],
        "eco_models":          [asdict(m) for m in cascade.eco_models],
    }

    return {
        **state,
        "kg_nodes": kg_nodes,
        "kg_links": kg_links,
        "demand_adj": [asdict(d) for d in cascade.demand_adj],
        "bom_impact": [asdict(b) for b in cascade.bom_impact],
        "eco_cascade": eco_cascade,
        "forecast": forecast,
        "errors": errors,
        "stream_events": stream_events,
    }
