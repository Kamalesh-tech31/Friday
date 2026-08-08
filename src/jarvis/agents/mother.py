from jarvis.state.graph_state import JarvisState


def mother_node(state: JarvisState) -> JarvisState:
    """
    First minimal Mother Agent node.

    For now, the Mother simply acknowledges the request.
    Reasoning and delegation will be added later.
    """

    request = state["request"]

    return {
        **state,
        "response": f"Mother received: {request}",
    }