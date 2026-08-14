from jarvis.schemas.plan import Plan
from jarvis.workflows.mother_workflow import build_mother_graph


def test_mother_workflow():
    graph = build_mother_graph()

    initial_state = {
        "request": "Prepare my work for tomorrow.",
        "intent": "",
        "response": "",
        "status": "idle",
        "errors": [],
        "plan": None,
        "planning_status": "pending",
        "planning_errors": [],
    }

    result = graph.invoke(initial_state)

    assert result["request"] == "Prepare my work for tomorrow."
    assert result["intent"] == "general_request"
    assert isinstance(result["plan"], Plan)
    assert result["plan"].intent == "general_request"
    assert result["planning_status"] == "generated"
    assert result["planning_errors"] == []
    assert result["response"] == (
        "Mother received: Prepare my work for tomorrow."
    )
    assert result["status"] == "completed"
    assert result["errors"] == []


def test_mother_workflow_empty_request():
    graph = build_mother_graph()

    initial_state = {
        "request": "",
        "intent": "general_request",
        "response": "",
        "status": "idle",
        "errors": [],
        "plan": None,
        "planning_status": "pending",
        "planning_errors": [],
    }

    result = graph.invoke(initial_state)

    assert result["request"] == ""
    assert result["intent"] == "general_request"
    assert result["plan"] is None
    assert result["planning_status"] == "failed"
    assert result["planning_errors"] == ["Request is empty."]
    assert result["response"] == ""
    assert result["status"] == "failed"
    assert result["errors"] == ["Request is empty."]