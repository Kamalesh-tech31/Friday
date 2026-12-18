from friday.services.intent_classifier import classify_intent


def test_classify_intent_information_requests():
    assert classify_intent("What is recursion?") == "information_request"
    assert classify_intent("Explain binary search") == "information_request"


def test_classify_intent_action_requests():
    assert classify_intent("Send an email to John") == "action_request"
    assert classify_intent("Create a calendar event tomorrow") == "action_request"


def test_classify_intent_general_request_fallback():
    assert classify_intent("Can you help me with something?") == "general_request"
    assert classify_intent("") == "general_request"
