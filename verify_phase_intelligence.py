from pathlib import Path
from jarvis.config.settings import get_settings
from jarvis.workflows.mother_workflow import build_mother_graph

settings = get_settings()
print('GMAIL_ENABLED=' + str(settings.gmail_enabled))
print('CREDENTIAL_FILE=' + str(Path(settings.gmail_credentials_path).expanduser().exists()))
print('CLIENT_FILE=' + str(Path(settings.gmail_oauth_client_config).expanduser().exists()))

graph = build_mother_graph()
print('NODES=' + str(list(graph.nodes.keys())))
print('EDGES=' + str(list(graph.edges)))

state = {
    'request': 'Prepare my work for tomorrow.',
    'intent': '',
    'response': '',
    'status': 'idle',
    'errors': [],
    'plan': None,
    'planning_status': 'pending',
    'planning_errors': [],
    'execution_status': 'pending',
    'current_step_id': None,
    'route': None,
    'tool_result': None,
    'execution_errors': [],
}
res = graph.invoke(state)
print('GENERAL_INTENT=' + str(res.get('intent')))
print('GENERAL_PLAN=' + str(res.get('plan').steps[0].step_type if res.get('plan') else None))
print('GENERAL_ROUTE=' + str(res.get('route').target if res.get('route') else None))
print('GENERAL_TOOL=' + str(res.get('tool_result').tool_name if res.get('tool_result') else None))
print('GENERAL_STATUS=' + str(res.get('status')))

state2 = {
    'request': 'Show me my emails.',
    'intent': '',
    'response': '',
    'status': 'idle',
    'errors': [],
    'plan': None,
    'planning_status': 'pending',
    'planning_errors': [],
    'execution_status': 'pending',
    'current_step_id': None,
    'route': None,
    'tool_result': None,
    'execution_errors': [],
}
res2 = graph.invoke(state2)
print('EMAIL_INTENT=' + str(res2.get('intent')))
print('EMAIL_PLAN=' + str(res2.get('plan').steps[0].details.get('kind') if res2.get('plan') else None))
print('EMAIL_ROUTE=' + str(res2.get('route').target if res2.get('route') else None))
print('EMAIL_TOOL=' + str(res2.get('tool_result').tool_name if res2.get('tool_result') else None))
print('EMAIL_STATUS=' + str(res2.get('status')))
print('EMAIL_EXEC=' + str(res2.get('execution_status')))
print('EMAIL_MESSAGE=' + str(res2.get('tool_result').message if res2.get('tool_result') else ''))
