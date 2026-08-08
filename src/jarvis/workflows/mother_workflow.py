from langgraph.graph import END, START, StateGraph

from jarvis.agents.mother import mother_node
from jarvis.state.graph_state import JarvisState


def build_mother_graph():
    """
    Build the minimal Jarvis orchestration graph.
    """

    graph = StateGraph(JarvisState)

    graph.add_node("mother", mother_node)

    graph.add_edge(START, "mother")
    graph.add_edge("mother", END)

    return graph.compile()