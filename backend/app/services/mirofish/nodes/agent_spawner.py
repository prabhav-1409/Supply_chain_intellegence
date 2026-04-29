"""Node 2: Agent Spawner — decides which sub-agents to activate."""
import json
import logging
from app.services.llm import generate_structured
from app.services.mirofish.state import MiroFishState
from app.services.mirofish.prompts import AGENT_SPAWNER_SYSTEM, AGENT_SPAWNER_HUMAN

logger = logging.getLogger(__name__)

DEFAULT_AGENTS = [
    {"name": "demand_forecaster",      "role": "Demand impact projection", "weight": 1.0, "priority": 1},
    {"name": "supply_chain_tracer",    "role": "BOM and component analysis", "weight": 0.9, "priority": 2},
    {"name": "gdp_impact_estimator",   "role": "GDP and employment cascade", "weight": 0.85, "priority": 3},
    {"name": "knowledge_graph_builder","role": "Entity relationship graph", "weight": 0.8, "priority": 4},
    {"name": "scenario_modeller",      "role": "Multi-scenario branching", "weight": 0.7, "priority": 5},
]


async def agent_spawner_node(state: MiroFishState) -> MiroFishState:
    entities = state.get("entities", {})
    phase = state.get("phase", "acute")
    phase_mult = state.get("phase_multiplier", 1.4)
    duration = state.get("duration_days", 30)
    errors = state.get("errors", [])
    stream_events = state.get("stream_events", [])

    stream_events.append("agent:spawner:started")

    try:
        result = await generate_structured(
            system=AGENT_SPAWNER_SYSTEM,
            user=AGENT_SPAWNER_HUMAN.format(
                entities_json=json.dumps(entities, indent=2),
                phase=phase,
                phase_multiplier=phase_mult,
                duration_days=duration,
            ),
        )
        agents = result.get("agents", DEFAULT_AGENTS)
        stream_events.append(f"agent:spawner:done:{len(agents)}_agents")
    except Exception as e:
        logger.warning(f"Agent spawner LLM failed, using defaults: {e}")
        agents = DEFAULT_AGENTS
        errors.append(f"agent_spawner_llm_failed: {str(e)[:80]}")
        stream_events.append("agent:spawner:fallback")

    return {
        **state,
        "agents": agents,
        "errors": errors,
        "stream_events": stream_events,
    }
