"""MiroFish LangGraph StateGraph assembly."""
from langgraph.graph import StateGraph, END
from app.services.mirofish.state import MiroFishState
from app.services.mirofish.nodes.entity_extraction import entity_extraction_node
from app.services.mirofish.nodes.agent_spawner import agent_spawner_node
from app.services.mirofish.nodes.world_simulation import world_simulation_node
from app.services.mirofish.nodes.impact_packer import impact_packer_node


def build_mirofish_graph():
    """
    Builds and compiles the MiroFish LangGraph.

    Flow:
      entity_extraction → agent_spawner → world_simulation → impact_packer → END
    """
    graph = StateGraph(MiroFishState)

    graph.add_node("entity_extraction", entity_extraction_node)
    graph.add_node("agent_spawner",     agent_spawner_node)
    graph.add_node("world_simulation",  world_simulation_node)
    graph.add_node("impact_packer",     impact_packer_node)

    graph.set_entry_point("entity_extraction")
    graph.add_edge("entity_extraction", "agent_spawner")
    graph.add_edge("agent_spawner",     "world_simulation")
    graph.add_edge("world_simulation",  "impact_packer")
    graph.add_edge("impact_packer",     END)

    return graph.compile()


# Singleton — compiled once at import
mirofish_graph = build_mirofish_graph()
