from jarvis.workflows.mother_workflow import build_mother_graph


def test_mother_workflow():
    graph = build_mother_graph()

    initial_state = {
        "request": "Prepare my work for tomorrow.",
        "response": "",
    }

    result = graph.invoke(initial_state)

    assert result["request"] == "Prepare my work for tomorrow."
    assert result["response"] == (
        "Mother received: Prepare my work for tomorrow."
    )