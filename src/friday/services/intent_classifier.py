from friday.schemas.intent import IntentLabel


def classify_intent(request: str) -> IntentLabel:
    """
    Classify a user request into a small, deterministic intent category.

    Rules are intentionally simple and explicit for v1.
    """
    if not request or not request.strip():
        return "general_request"

    normalized = request.strip().lower()

    action_markers = [
        "send",
        "create",
        "schedule",
        "book",
        "make",
        "email",
        "call",
        "write",
        "post",
        "add",
        "remind",
        "set",
        "launch",
        "start",
        "open",
    ]

    information_markers = [
        "what",
        "why",
        "how",
        "explain",
        "define",
        "summarize",
        "show",
        "tell",
        "describe",
        "list",
        "who",
        "when",
        "where",
    ]

    if any(marker in normalized for marker in action_markers):
        return "action_request"

    if any(marker in normalized for marker in information_markers):
        return "information_request"

    return "general_request"
