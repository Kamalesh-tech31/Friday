from friday.schemas.intent import IntentLabel
from friday.schemas.plan import Plan, PlanStep, StepKind, StepType


def _is_email_reading_request(request: str) -> bool:
    """
    Detect if a request is asking to read/retrieve emails.

    Detects patterns like:
    - "read my emails", "show me emails", "display inbox"
    - "what are my recent emails?", "any new messages?"
    - Patterns containing "email" + (reading_verb OR question_about_email)
    
    Returns True if request appears to be asking for email retrieval,
    not sending or composing.
    """
    normalized = request.strip().lower()
    
    # Email reading verbs (imperatives to retrieve)
    reading_verbs = ["read", "show", "display", "get", "list", "check", "retrieve"]
    
    # Question indicators when combined with email
    question_verbs = ["what", "how", "any", "do i have", "are there"]
    
    # Email subjects
    email_subjects = ["email", "emails", "inbox", "messages", "mail"]
    
    # Check if request contains an email subject
    has_email_subject = any(subject in normalized for subject in email_subjects)
    
    if not has_email_subject:
        return False
    
    # Check for reading verb (most common case)
    has_reading_verb = any(verb in normalized for verb in reading_verbs)
    if has_reading_verb:
        return True
    
    # Check for question format (e.g., "what are my emails?")
    has_question_verb = any(verb in normalized for verb in question_verbs)
    if has_question_verb:
        return True
    
    return False


def plan_request(request: str, intent: IntentLabel) -> Plan:
    """
    Create a deterministic, transparent plan for a classified request.

    This v1 planner is intentionally simple: it creates a single-step plan for
    each supported intent category without tool execution mapping.
    
    Special handling: Detects email reading requests and routes them through
    the information/email_read path regardless of intent classification.
    """
    if not request or not request.strip():
        raise ValueError("Request cannot be empty")

    normalized_request = request.strip()

    # Special case: email reading requests should be routed as information/email_read
    # even if classified as action_request (e.g., "read my emails")
    if _is_email_reading_request(normalized_request):
        steps = [
            PlanStep(
                step_id="step_1",
                description="Retrieve and list emails from the user's inbox.",
                step_type=StepType.INFORMATION.value,
                details={"kind": StepKind.EMAIL_READ.value},
                depends_on=[],
            )
        ]
        return Plan(
            request=normalized_request,
            intent=intent,
            steps=steps,
        )

    # Standard planning for non-email requests
    if intent == "information_request":
        steps = [
            PlanStep(
                step_id="step_1",
                description="Provide the requested information clearly and directly.",
                step_type=StepType.INFORMATION.value,
                details={"kind": StepKind.INFORMATIONAL_RESPONSE.value},
                depends_on=[],
            )
        ]
    elif intent == "action_request":
        steps = [
            PlanStep(
                step_id="step_1",
                description="Prepare and execute the requested action intent.",
                step_type=StepType.ACTION.value,
                details={"kind": StepKind.ACTION_REQUEST.value},
                depends_on=[],
            )
        ]
    elif intent == "general_request":
        steps = [
            PlanStep(
                step_id="step_1",
                description="Address the request with a general response or next-step guidance.",
                step_type=StepType.GENERAL.value,
                details={"kind": StepKind.GENERAL_REQUEST.value},
                depends_on=[],
            )
        ]
    else:
        raise ValueError(f"Unsupported intent: {intent}")

    return Plan(
        request=normalized_request,
        intent=intent,
        steps=steps,
    )
