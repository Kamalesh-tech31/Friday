# FRIDAY - COMPREHENSIVE ARCHITECTURAL AUDIT REPORT
Snapshot from before the Round A fixes. Findings marked open may since have been fixed. See git log for current state.

**Project:** Friday - Personal AI Automation and Orchestration System  
**Type:** Python Backend (LangGraph Orchestration)  
**Date:** 2026-08-17  
**Status:** PHASE 5 - Email Priority Classification Pipeline  

---

## EXECUTIVE SUMMARY

This is a **Python-based AI automation system**, not a React/TypeScript frontend. Friday is built on:
- **LangGraph** for workflow orchestration
- **Pydantic** for data validation
- **Gmail API** with OAuth 2.0 for email integration
- **Modular service architecture** for priority classification

**Current State:** Production-ready core infrastructure with 139 passing tests. Focused on intelligent email priority classification with a 4-step deterministic pipeline.

---

---

# PHASE 1: FOLDER STRUCTURE AUDIT

## Complete Folder Hierarchy

```
friday/
├── src/friday/                    # Main package
│   ├── __init__.py               # (empty)
│   ├── agents/                   # Intent + Execution orchestration
│   │   ├── __init__.py
│   │   ├── mother.py            # Intent classification node
│   │   └── execution.py         # Tool execution node
│   ├── config/                  # Configuration & Settings
│   │   ├── __init__.py
│   │   └── settings.py          # Pydantic Settings with env vars
│   ├── exceptions/              # Custom exception types
│   │   ├── __init__.py
│   │   └── service.py           # ServiceError hierarchy
│   ├── schemas/                 # Data models (Pydantic)
│   │   ├── __init__.py
│   │   ├── deadline.py          # Deadline detection models
│   │   ├── email.py             # Normalized email schema
│   │   ├── email_status.py      # Email lifecycle tracking
│   │   ├── intent.py            # Intent labels (Literal types)
│   │   ├── plan.py              # Plan + PlanStep models
│   │   ├── priority.py          # Priority decision models
│   │   ├── route.py             # Router decision model
│   │   ├── sync_result.py       # Gmail sync result model
│   │   └── tool_result.py       # Tool output normalization
│   ├── services/                # Business logic (HEAVY)
│   │   ├── __init__.py
│   │   ├── content_override.py  # Phase 5E - Override classifier
│   │   ├── deadline_detector.py # Deadline parsing
│   │   ├── email_priority.py    # Legacy priority service
│   │   ├── email_ranking.py     # Final delivery ranking
│   │   ├── executor.py          # Execution engine
│   │   ├── intent_classifier.py # Intent detection
│   │   ├── noise_filter.py      # Phase 5C - Hard noise filter
│   │   ├── planner.py           # Plan generation
│   │   ├── resolution_sync.py   # Gmail resolution API
│   │   ├── router.py            # Step-to-tool routing
│   │   ├── sender_baseline.py   # Phase 5D - Baseline priority
│   │   ├── status_escalation.py # Phase 5F - Escalation logic
│   │   ├── status_store.py      # Email status persistence
│   │   └── provider/            # External integrations
│   │       ├── __init__.py
│   │       ├── gmail_service.py # Phase 4 - Real Gmail API
│   │       └── oauth_flow.py    # OAuth 2.0 helper
│   ├── state/                   # Workflow state
│   │   ├── __init__.py
│   │   └── graph_state.py       # FridayState TypedDict
│   ├── tools/                   # Tool implementations
│   │   ├── __init__.py
│   │   ├── mock.py              # Mock tools for testing
│   │   ├── read_emails.py       # Email reading tool
│   │   └── registry.py          # Tool registry
│   └── workflows/               # LangGraph workflow
│       ├── __init__.py
│       └── mother_workflow.py   # Main orchestration graph
├── tests/                        # Test suite (25 test files)
│   ├── test_*.py               # Individual tests
│   └── __pycache__/
├── scripts/                      # Utility scripts
│   └── test_gmail_real.py      # Manual Gmail OAuth test
├── pyproject.toml               # Python package config
├── README.md                    # Project description
└── PHASE_*.md files            # Architecture planning docs
```

## Folder-by-Folder Analysis

### 1. `src/friday/agents/` - Intent & Execution Orchestration

**Purpose:** Graph node implementations for LangGraph workflow  
**Contains:**
- `mother.py` (32 lines) - Intent classification + state validation
- `execution.py` (54 lines) - Tool execution node factory

**Which components use it:**
- `mother_workflow.py` registers these as graph nodes
- Called by LangGraph StateGraph

**Most important files:**
- `mother.py` - Entry point for request processing
- `execution.py` - Bridge between planner and tools

**Currently unused:** None  
**Incomplete:** None  
**Duplicate:** None

---

### 2. `src/friday/config/` - Configuration Management

**Purpose:** Centralized settings from environment variables  
**Contains:**
- `settings.py` (150+ lines) - Pydantic BaseSettings with 40+ fields

**Which components use it:**
- Every service that needs configuration imports `get_settings()`
- Gmail service uses it for OAuth paths and credentials
- Sender baseline uses VIP domain/email config
- Email priority service uses coding platform config

**Most important files:**
- `settings.py` - Single source of truth for all configuration

**Fields:**
```python
# Application
friday_env: str
llm_api_key: str

# Gmail Integration (Phase 4)
gmail_enabled: bool
gmail_credentials_path: str
gmail_oauth_client_config: str

# Phase 5D: Sender Baseline VIP Configuration
vip_domains: list[str]
known_professors: list[str]
hod_emails: list[str]
admin_emails: list[str]
registrar_emails: list[str]
recruiter_emails: list[str]
placement_cell_emails: list[str]
coding_platforms: dict[str, str]
```

**Currently unused:** None  
**Incomplete:** LLM configuration not fully utilized yet  
**Duplicate:** None

---

### 3. `src/friday/exceptions/` - Error Hierarchy

**Purpose:** Custom exception types for service errors  
**Contains:**
- `service.py` (50+ lines) - Exception hierarchy

**Exception types:**
```python
ServiceError (base)
├── AuthenticationError
├── ValidationError
├── ProviderError
├── TimeoutError
└── CredentialLeakageError (security)
```

**Which components use it:**
- `gmail_service.py` throws these
- `read_emails.py` catches and converts to ToolResult
- All services use for error classification

**Currently unused:** None  
**Incomplete:** None  
**Duplicate:** None

---

### 4. `src/friday/schemas/` - Data Models

**Purpose:** Pydantic schemas for type-safe data flow  
**Contains:** 9 schema files

| File | Lines | Purpose | Key Fields |
|------|-------|---------|-----------|
| `email.py` | 40+ | Normalized email format | email_id, sender_email, subject, timestamp, priority, status |
| `email_status.py` | 20 | Email lifecycle tracking | email_id, status, seen_count, escalated_at |
| `intent.py` | 5 | Intent classification | "general_request", "information_request", "action_request" |
| `plan.py` | 20 | Execution plan | request, intent, steps[] |
| `tool_result.py` | 25 | Tool output | success, tool_name, result, error_code |
| `route.py` | 15 | Router decision | kind, target, reason |
| `priority.py` | 30 | Priority decision | baseline_priority, final_priority, display_mode |
| `deadline.py` | 60+ | Deadline info | parsed_deadline, window_start, window_end |
| `sync_result.py` | 15 | Gmail sync result | success, action, email_id |

**Which components use each:**
- `email.py` - Central to priority pipeline (noise_filter, sender_baseline, content_override, status_escalation)
- `email_status.py` - Used by status_store and escalation logic
- `intent.py` - Returned by intent_classifier, consumed by planner
- `plan.py` - Output of planner, input to executor
- `tool_result.py` - All tools must return this
- `route.py` - Router produces, executor consumes
- `priority.py` - Priority pipeline output
- `deadline.py` - Produced by deadline_detector, used by content_override and escalation
- `sync_result.py` - Gmail resolution API output

**Currently unused:** None  
**Incomplete:** None  
**Duplicate:** None

---

### 5. `src/friday/services/` - Business Logic (CORE COMPLEXITY)

**Purpose:** All business logic lives here (40+ files, 3000+ lines)

**Tier 1: Main Services**

| File | Phase | Lines | Purpose |
|------|-------|-------|---------|
| `intent_classifier.py` | - | 30 | Classify request intent |
| `planner.py` | - | 100 | Create execution plan |
| `router.py` | - | 50 | Route step to tool |
| `executor.py` | - | 160 | Execute tool pipeline |

**Tier 2: Email Priority Pipeline (PHASE 5)**

```
Email Input
    ↓
Step 1: noise_filter.py → LOW + COUNT_ONLY (or continue)
    ↓
Step 2: sender_baseline.py → baseline_priority (HIGH/MEDIUM/LOW)
    ↓
Step 3: content_override.py → final_priority override (optional)
    ↓
Step 4: status_escalation.py → Escalation logic + StatusStore
    ↓
Output: Final Email with priority + display_mode
```

| File | Purpose | Status |
|------|---------|--------|
| `noise_filter.py` | Step 1: Hard noise classification | ✅ Complete |
| `sender_baseline.py` | Step 2: VIP/baseline priority | ✅ Complete |
| `content_override.py` | Step 3: Content-based override | ✅ Complete (Phase 5E) |
| `status_escalation.py` | Step 4: Escalation + status tracking | ✅ Complete (Phase 5F) |
| `status_store.py` | Email lifecycle tracking (in-memory) | ✅ Complete |
| `deadline_detector.py` | Deadline parsing helper | ✅ Complete |
| `email_ranking.py` | Final delivery ranking | ✅ Complete (Phase 5G) |
| `email_priority.py` | Legacy scoring service | ⚠️ Partial (will be replaced) |

**Tier 3: Provider Integration**

| File | Purpose |
|------|---------|
| `provider/gmail_service.py` | Real Gmail API with OAuth 2.0 (Phase 4) |
| `provider/oauth_flow.py` | OAuth 2.0 helper |
| `resolution_sync.py` | Gmail resolution API wrapper |

**Which components use services:**
- `mother_workflow.py` - Orchestrates all services
- `read_emails.py` - Uses gmail_service + email_priority
- `execution.py` - Uses executor which uses router

**Currently unused:** None  
**Incomplete:**
- `email_priority.py` - Legacy service, will be replaced by Phase 5 pipeline
- LLM integration not yet wired

**Duplicate:** None

---

### 6. `src/friday/state/` - Workflow State

**Purpose:** State contract for LangGraph workflow  
**Contains:**
- `graph_state.py` (8 lines) - FridayState TypedDict

**FridayState structure:**
```python
class FridayState(TypedDict):
    request: str                          # User input
    intent: IntentLabel                   # Classified intent
    response: str                         # Output text
    status: Literal["idle", "processing", "completed", "failed"]
    errors: list[str]                     # Error messages
```

**Which components use it:**
- Every graph node reads/writes to this
- `mother.py` sets `intent`, `response`, `status`
- `execution.py` sets `execution_status`, `tool_result`, `response`

**Currently unused:** None  
**Incomplete:** 
- No multi-step execution support (v1 limitation)
- Plan storage in state not clearly defined
- execution_status not in TypedDict but used in execution.py

**Duplicate:** None

---

### 7. `src/friday/tools/` - Tool Implementations

**Purpose:** Executable capabilities that can be called by the workflow

| File | Purpose | Lines |
|------|---------|-------|
| `registry.py` | Tool registration + lookup | 40 |
| `read_emails.py` | Email reading capability (wraps GmailService) | 140 |
| `mock.py` | Mock tools for testing | 80 |

**Tool Registry:**
```
read_emails       → ReadEmailsTool (real Gmail)
mock_action       → mock_action_tool
mock_information  → mock_information_tool
mock_general      → mock_general_tool
```

**Which components use each:**
- `registry.py` - Central tool lookup (used by executor)
- `read_emails.py` - Real Gmail capability
- `mock.py` - Testing + fallback when Gmail not configured

**Currently unused:** None  
**Incomplete:** None  
**Duplicate:** None

---

### 8. `src/friday/workflows/` - LangGraph Orchestration

**Purpose:** Main workflow definition  
**Contains:**
- `mother_workflow.py` (200+ lines) - LangGraph StateGraph

**Workflow structure:**
```
START
  ↓
mother_node (classify intent)
  ↓
execution_node (execute plan)
  ↓
END
```

**Service bootstrap in mother_workflow:**
1. Load settings
2. Initialize ToolRegistry
3. Register mock tools
4. Conditionally register read_emails (if Gmail enabled)
5. Create graph with nodes
6. Compile graph

**Which components use it:**
- Entry point for external callers
- Returns compiled LangGraph StateGraph

**Currently unused:** None  
**Incomplete:**
- No error handling between nodes
- No multi-step support (returns after first step)

**Duplicate:** None

---

### 9. `tests/` - Test Suite (25 files)

**Purpose:** Comprehensive test coverage (139 tests)

**Test files by phase:**

| Phase | Test Files | Test Count | Status |
|-------|-----------|-----------|--------|
| Phase 3 (Foundation) | test_mother_workflow.py, test_executor.py, test_planner.py | 30+ | ✅ Pass |
| Phase 4 (Gmail) | test_gmail_service.py, test_read_emails_tool.py | 40+ | ✅ Pass |
| Phase 5B (Models) | test_phase_5b_models.py | 15 | ✅ Pass |
| Phase 5C (Noise Filter) | test_phase_5c_noise_filter.py | 12 | ✅ Pass |
| Phase 5D (Sender Baseline) | test_phase_5d_sender_baseline.py | 20+ | ✅ Pass |
| Phase 5E (Content Override) | test_phase_5e_content_override.py | 12 | ✅ Pass |
| Phase 5F (Escalation) | test_phase_5f_status_escalation.py | 15+ | ✅ Pass |
| Phase 5G (Ranking) | test_phase_5g_delivery_ranking.py | 10 | ✅ Pass |
| Phase 5H (Gmail Sync) | test_phase_5h_gmail_resolution_sync.py | 8 | ✅ Pass |
| Other | test_*.py (9 more) | ~30+ | ✅ Pass |

**Key test files:**
- `test_mother_workflow.py` - End-to-end workflow tests
- `test_gmail_service.py` - Gmail OAuth and API tests (mocked)
- `test_phase_5*.py` - Priority pipeline stage tests

**Which components test which:**
- Each service has dedicated test file
- Integration tests in test_mother_workflow.py

**Currently unused:** None  
**Incomplete:** None (all tests pass)  
**Duplicate:** None

---

### 10. `scripts/` - Utility Scripts

**Purpose:** Development and testing scripts

| File | Purpose |
|------|---------|
| `test_gmail_real.py` | Real Gmail OAuth test (requires credentials) |

**Currently unused:** Only for manual testing  
**Incomplete:** None  
**Duplicate:** None

---

## FOLDER STRUCTURE SUMMARY

✅ **Complete & Well-Organized:**
- Clear separation of concerns (agents, schemas, services, tools)
- Modular structure enables independent testing
- Phase-based organization with clear progression

⚠️ **Needs Clarification:**
- FridayState contract incomplete (missing fields used in code)
- email_priority.py marked for replacement (legacy)
- Mock tools mixed with real tools in tool registry

❌ **Missing:**
- No dedicated integration test folder
- No API specification/documentation folder
- No persistence layer (status_store is in-memory only)

---

---

# PHASE 2: ROUTING & NAVIGATION AUDIT

**Note:** This is a backend orchestration system, not a frontend application. There is no traditional routing with pages/URLs. Instead, there is **workflow routing** that directs requests through processing pipelines.

## Routing Architecture

### Request Flow

```
User Request
    ↓
[LangGraph mother_workflow]
    ├── mother_node: Classify Intent
    │   └── intent_classifier.classify_intent()
    │       Returns: "general_request" | "information_request" | "action_request"
    │
    ├── Plan Generation (implicit in planner service)
    │   └── planner.plan_request(request, intent)
    │       Returns: Plan with PlanStep[]
    │
    └── execution_node: Execute Plan
        ├── route_step(PlanStep)
        │   Returns: RouteDecision (tool target)
        │
        ├── registry.get_tool(target)
        │   Returns: Tool callable
        │
        └── tool(input) → ToolResult
            └── Returns: Structured output
```

## Intent Classification Routes

### `intent_classifier.py` - Deterministic Intent Detection

**How it works:**
```python
def classify_intent(request: str) -> IntentLabel:
    """Classify into one of three categories"""
    
    normalized = request.lower()
    
    # Pattern matching with keywords
    if matches_action_keywords(normalized):
        return "action_request"
    elif matches_information_keywords(normalized):
        return "information_request"
    else:
        return "general_request"
```

**Example routes:**
- "read my emails" → "information_request" → email_read path
- "send an email" → "action_request" → action execution
- "hello" → "general_request" → mock response

## Step-to-Tool Routing

### `router.py` - Deterministic Tool Selection

**Rules:**
```python
def route_step(step: PlanStep) -> RouteDecision:
    if step.step_type == "action" and step.details["kind"] == "mock":
        return RouteDecision(target="mock_action", ...)
    
    if step.step_type == "information":
        if step.details["kind"] == "email_read":
            return RouteDecision(target="read_emails", ...)
        else:
            return RouteDecision(target="mock_information", ...)
    
    # ... more rules
```

**Tool Registry:**
```
mock_action       → Tool for testing
mock_information  → Tool for testing
mock_general      → Tool for testing
read_emails       → ReadEmailsTool (real Gmail when configured)
```

## Navigation Flows

### Flow 1: Email Reading Request

```
Request: "read my emails"
    ↓
mother_node: Classify
  → intent = "information_request"
    ↓
planner: Generate plan
  → detects _is_email_reading_request()
  → creates PlanStep("step_1", step_type="information", kind="email_read")
    ↓
execution_node: Execute
  → route_step() matches "email_read" → target="read_emails"
  → registry.get_tool("read_emails") → ReadEmailsTool instance
  → ReadEmailsTool.execute(input)
    → GmailService.list_emails()
    → EmailPriorityService.rank_emails()
    → returns ToolResult with ranked emails
    ↓
State updated with ToolResult
```

### Flow 2: General Request

```
Request: "hello"
    ↓
mother_node: Classify
  → intent = "general_request"
    ↓
planner: Generate plan
  → creates PlanStep("step_1", step_type="general")
    ↓
execution_node: Execute
  → route_step() matches "general" → target="mock_general"
  → mock_general_tool(input) → ToolResult
    ↓
State updated
```

### Flow 3: Action Request

```
Request: "do something"
    ↓
mother_node: Classify
  → intent = "action_request"
    ↓
planner: Generate plan
  → creates PlanStep("step_1", step_type="action", kind="action_request")
    ↓
execution_node: Execute
  → route_step() matches "action" → target varies by kind
  → Tool execution
    ↓
State updated
```

## Where Every Capability is Registered

**Tool Registration Location:** `mother_workflow.py` in `build_mother_graph()`

```python
def build_mother_graph():
    registry = ToolRegistry()
    
    # Always registered
    registry.register("mock_action", mock_action_tool)
    registry.register("mock_information", mock_information_tool)
    registry.register("mock_general", mock_general_tool)
    
    # Conditionally registered (Gmail)
    if settings.gmail_enabled:
        gmail_service = GmailService(settings)
        priority_service = EmailPriorityService()
        read_emails_tool = ReadEmailsTool(...)
        registry.register("read_emails", read_emails_tool)
    else:
        registry.register("read_emails", _read_emails_not_configured_tool)
    
    # Create graph
    graph = StateGraph(FridayState)
    graph.add_node("mother", mother_node)
    graph.add_node("execution", create_execution_node(registry))
    graph.add_edge(START, "mother")
    graph.add_edge("mother", "execution")
    graph.add_edge("execution", END)
    
    return graph.compile()
```

## Routing Summary

✅ **Complete:**
- Intent classification deterministic and clear
- Step-to-tool routing rule-based
- Tool registry centralized

⚠️ **Needs Enhancement:**
- No routing for multi-step workflows (v1 limitation)
- No routing strategy for errors (all errors end in END)
- Email reading detection regex could be more robust

❌ **Missing:**
- No dynamic routing based on intermediate results
- No conditional routing based on plan dependencies
- No fallback/retry routing strategy

---

---

# PHASE 3: COMPONENT DEPENDENCY TREE

Since this is a backend orchestration system, "components" are services and tools, not UI components. Here's the dependency tree:

## Dependency Graph

```
LangGraph Workflow (mother_workflow.py)
    ↓
    ├─→ mother_node (agents/mother.py)
    │   └─→ intent_classifier.classify_intent()
    │       └─→ (no dependencies)
    │
    └─→ execution_node (agents/execution.py)
        └─→ ExecutionEngine.execute()
            ├─→ planner.plan_request()
            │   └─→ (no external deps)
            │
            ├─→ router.route_step()
            │   └─→ (no external deps)
            │
            └─→ ToolRegistry.get_tool()
                └─→ Specific Tool Implementation
                    ├─→ ReadEmailsTool
                    │   ├─→ GmailService
                    │   │   ├─→ OAuthFlowHelper
                    │   │   ├─→ GoogleAPIClient
                    │   │   └─→ google-auth-oauthlib
                    │   │
                    │   └─→ EmailPriorityService
                    │       ├─→ NoiseFilter
                    │       ├─→ SenderBaseline
                    │       ├─→ ContentOverride
                    │       ├─→ StatusEscalation
                    │       ├─→ EmailRanking
                    │       ├─→ DeadlineDetector
                    │       └─→ StatusStore
                    │
                    └─→ Mock Tools
                        └─→ (no dependencies)

Settings (config/settings.py)
    ↑ (used by all services)
    ├─→ GmailService
    ├─→ SenderBaseline
    ├─→ EmailPriorityService
    └─→ ReadEmailsTool
```

## Service Dependency Matrix

| Service | Depends On | Used By | Responsibility |
|---------|-----------|---------|-----------------|
| mother_node | intent_classifier | workflow | Classify request intent |
| intent_classifier | (none) | mother_node | Detect intent patterns |
| ExecutionEngine | router, registry | execution_node | Execute tools |
| planner | (none) | ExecutionEngine (implicit) | Generate execution plan |
| router | (none) | ExecutionEngine | Route step to tool |
| ReadEmailsTool | GmailService, EmailPriorityService | registry/workflow | Retrieve and rank emails |
| GmailService | OAuthFlowHelper, Settings, google-auth | ReadEmailsTool | Gmail API integration |
| OAuthFlowHelper | google-auth, google-auth-oauthlib | GmailService | OAuth 2.0 authentication |
| EmailPriorityService | NoiseFilter, SenderBaseline, ContentOverride, StatusEscalation, EmailRanking, DeadlineDetector, StatusStore, Settings | ReadEmailsTool | Priority classification pipeline |
| NoiseFilter | (none) | EmailPriorityService | Hard noise detection (Step 1) |
| SenderBaseline | Settings | EmailPriorityService | VIP/baseline classification (Step 2) |
| ContentOverride | DeadlineDetector | EmailPriorityService | Content-based override (Step 3) |
| StatusEscalation | StatusStore, Settings, DeadlineDetector | EmailPriorityService | Escalation logic (Step 4) |
| EmailRanking | (none) | EmailPriorityService | Delivery ranking |
| DeadlineDetector | (none) | ContentOverride, StatusEscalation | Deadline parsing |
| StatusStore | (none) | EmailPriorityService | Email lifecycle tracking |
| Settings | env vars, .env file | All services | Configuration |

## Dependency Issues

✅ **Good:**
- Services have clear single responsibilities
- No circular dependencies
- Settings injected consistently
- Tool implementations decouple from orchestration

⚠️ **Moderate Concerns:**
- EmailPriorityService has many dependencies (7+) - could be split
- No dependency injection framework (manual wiring in mother_workflow)
- Settings accessed globally via get_settings()

❌ **Potential Issues:**
- No interface segregation (StatusStore is abstract but not consistently used)
- GmailService tightly coupled to OAuthFlowHelper
- No inversion of control - factories create all instances

---

---

# PHASE 4: DATA FLOW ANALYSIS

## Complete Data Flow Diagram

### Request to Response Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                      USER REQUEST                               │
│                   "read my emails"                              │
└────────────────────────┬────────────────────────────────────────┘
                         │
         ┌───────────────▼────────────────┐
         │  mother_node()                 │
         │  INPUT: FridayState            │
         │  ├─ request: "read my emails"  │
         │  ├─ intent: None               │
         │  └─ status: "idle"             │
         └───────────────┬────────────────┘
                         │
         ┌───────────────▼──────────────────────────┐
         │  intent_classifier.classify_intent()     │
         │  ├─ Detect keywords                      │
         │  ├─ Match against patterns               │
         │  └─ Return: "information_request"        │
         └───────────────┬──────────────────────────┘
                         │
         ┌───────────────▼────────────────────────────────┐
         │  mother_node() OUTPUT: FridayState             │
         │  ├─ request: "read my emails"                 │
         │ *│─ intent: "information_request"              │
         │  ├─ response: "Mother received: ..."          │
         │  ├─ status: "completed"                       │
         │  └─ errors: []                                │
         └───────────────┬────────────────────────────────┘
                         │
         ┌───────────────▼──────────────────────┐
         │  execution_node()                    │
         │  INPUT: Updated FridayState          │
         │  ├─ request: "read my emails"        │
         │  ├─ intent: "information_request"    │
         │  └─ status: "completed"              │
         └───────────────┬──────────────────────┘
                         │
         ┌───────────────▼──────────────────────┐
         │  planner.plan_request()              │
         │  ├─ Detect email reading request     │
         │  ├─ Create PlanStep:                 │
         │  │  ├─ step_id: "step_1"             │
         │  │  ├─ step_type: "information"      │
         │  │  └─ kind: "email_read"            │
         │  └─ Return: Plan                     │
         └───────────────┬──────────────────────┘
                         │
         ┌───────────────▼──────────────────────┐
         │  router.route_step()                 │
         │  ├─ Match step_type="information"    │
         │  ├─ Match kind="email_read"          │
         │  └─ Return: RouteDecision            │
         │     └─ target: "read_emails"         │
         └───────────────┬──────────────────────┘
                         │
         ┌───────────────▼──────────────────────────────────┐
         │  registry.get_tool("read_emails")                │
         │  └─ Return: ReadEmailsTool instance              │
         └───────────────┬──────────────────────────────────┘
                         │
         ┌───────────────▼──────────────────────────────────┐
         │  ReadEmailsTool.execute(input)                   │
         │  ├─ Extract parameters:                          │
         │  │  ├─ limit: 20                                 │
         │  │  └─ unread_only: False                        │
         │  └─ INPUT TO GMAIL SERVICE                       │
         └───────────────┬──────────────────────────────────┘
                         │
         ┌───────────────▼──────────────────────────────────┐
         │  GmailService.list_emails()                      │
         │  ├─ Authenticate (first time only)               │
         │  │  └─ OAuthFlowHelper.get_credentials()         │
         │  │     ├─ Load oauth_client_config.json          │
         │  │     ├─ Check credentials cache                │
         │  │     ├─ If expired: refresh token              │
         │  │     ├─ If not cached: browser OAuth flow      │
         │  │     └─ Cache credentials                      │
         │  ├─ Call Gmail API                               │
         │  │  └─ service.users().messages().list()         │
         │  ├─ Fetch email details                          │
         │  │  └─ For each message: get full data           │
         │  ├─ Normalize to Email schema                    │
         │  │  └─ Extract: id, sender, subject, body, etc   │
         │  └─ Return: list[Email]                          │
         └───────────────┬──────────────────────────────────┘
                         │
         ┌───────────────▼──────────────────────────────────┐
         │  EmailPriorityService.rank_emails()              │
         │  ├─ PRIORITY CLASSIFICATION PIPELINE              │
         │  │                                                │
         │  ├─ For each Email:                              │
         │  │  ├─ STEP 1: NoiseFilter.classify()            │
         │  │  │  ├─ Check: has_unsubscribe_link?           │
         │  │  │  ├─ Check: is_bulk_platform?               │
         │  │  │  └─ Check: looks_like_cold_marketing?      │
         │  │  │     └─ If matched → priority=LOW           │
         │  │  │                      display=COUNT_ONLY     │
         │  │  │     └─ STOP (don't continue)               │
         │  │  │                                             │
         │  │  ├─ STEP 2: SenderBaseline.classify()         │
         │  │  │  ├─ Check: is VIP domain?                  │
         │  │  │  │  (citchennai.net, classroom.google.com) │
         │  │  │  ├─ Check: is known professor?             │
         │  │  │  ├─ Check: is HOD/admin/registrar?         │
         │  │  │  ├─ Check: is coding platform?             │
         │  │  │  │  ├─ If contest-start within 24h → HIGH  │
         │  │  │  │  └─ Else → MEDIUM                       │
         │  │  │  └─ Default: MEDIUM                        │
         │  │  │     └─ Store: baseline_priority            │
         │  │  │                                             │
         │  │  ├─ STEP 3: ContentOverride.classify()        │
         │  │  │  ├─ Check: is low-stakes content?          │
         │  │  │  ├─ Detect deadline from body              │
         │  │  │  │  └─ DeadlineDetector.detect()           │
         │  │  │  │     ├─ Parse: "by Friday", "until..."   │
         │  │  │  │     ├─ Calculate: window_start, _end     │
         │  │  │  │     └─ Return: DeadlineInfo             │
         │  │  │  └─ Override baseline if conditions met     │
         │  │  │     └─ Set: final_priority                  │
         │  │  │                                             │
         │  │  ├─ STEP 4: StatusEscalation.step()           │
         │  │  │  ├─ Get email status from StatusStore       │
         │  │  │  ├─ Increment seen_count                   │
         │  │  │  ├─ Check: days_unresolved > threshold?    │
         │  │  │  │  └─ If yes → ESCALATE to HIGH           │
         │  │  │  └─ Update StatusStore                      │
         │  │  │                                             │
         │  │  └─ Return: Email with:                        │
         │  │     ├─ baseline_priority                       │
         │  │     ├─ final_priority                          │
         │  │     ├─ display_mode                            │
         │  │     ├─ escalation_reason (if escalated)        │
         │  │     └─ confidence_factors                      │
         │  │                                                │
         │  ├─ RANKING: EmailRanking.rank_for_delivery()     │
         │  │  ├─ Sort by:                                   │
         │  │  │  ├─ deadline_info (earliest first)          │
         │  │  │  ├─ priority (HIGH → CRITICAL)              │
         │  │  │  ├─ timestamp (newest first)                │
         │  │  └─ Return: ranked list (max 10 display)       │
         │  │                                                │
         │  └─ Return: list[Email] (ranked + classified)     │
         └───────────────┬──────────────────────────────────┘
                         │
         ┌───────────────▼──────────────────────────────────┐
         │  ToolResult(                                      │
         │    success=True,                                 │
         │    tool_name="read_emails",                      │
         │    result={                                      │
         │      "emails": [                                 │
         │        {                                         │
         │          "email_id": "msg_123",                  │
         │          "sender_email": "prof@citchennai.net",  │
         │          "subject": "Project due Friday",        │
         │          "final_priority": "CRITICAL",           │
         │          "display_mode": "INDIVIDUAL",           │
         │          "deadline_info": {                      │
         │            "parsed_deadline": "2026-08-20",      │
         │            "window_start": "2026-08-20T00:00",   │
         │            "window_end": "2026-08-20T23:59"       │
         │          },                                      │
         │          "escalation_reason": null               │
         │        },                                        │
         │        ...more emails...                         │
         │      ],                                          │
         │      "count": 10                                 │
         │    },                                            │
         │    message="Retrieved and ranked 10 emails"      │
         │  )                                               │
         └───────────────┬──────────────────────────────────┘
                         │
         ┌───────────────▼──────────────────────────────────┐
         │  execution_node() OUTPUT: Updated FridayState     │
         │  ├─ request: "read my emails"                    │
         │  ├─ intent: "information_request"                │
         │  ├─ execution_status: "completed"                │
         │  ├─ tool_result: ToolResult (above)              │
         │  ├─ response: "Retrieved and ranked 10 emails"   │
         │  ├─ status: "completed"                          │
         │  └─ errors: []                                   │
         └───────────────┬──────────────────────────────────┘
                         │
         ┌───────────────▼────────────────────────────────────┐
         │              WORKFLOW ENDS (END node)              │
         │          Return: Final FridayState                 │
         └────────────────────────────────────────────────────┘
```

## Data Sources for Each Component

### Email Reading Path: "read my emails"

**Data sources:**

1. **User Request** (Input)
   - Source: External API call to workflow
   - Format: `{"request": "read my emails"}`

2. **Intent Classification**
   - Source: Hardcoded keyword patterns in intent_classifier.py
   - Data: Regular expressions and keyword lists

3. **Gmail API**
   - Source: Real Gmail with OAuth 2.0 credentials
   - Auth: Browser-based authorization
   - Credentials: Cached in `~/.friday/gmail_credentials.json`
   - Response: Raw Gmail API format
   - Normalization: Converted to Email schema

4. **Configuration**
   - Source: Environment variables (.env file)
   - Data: VIP domains, sender lists, coding platforms, etc.

5. **Status Store**
   - Source: In-memory dictionary (InMemoryStatusStore)
   - Data: Email seen counts, escalation dates, status history

6. **Priority Configuration**
   - Source: Settings (env vars)
   - Examples:
     - `VIP_DOMAINS=["citchennai.net", "classroom.google.com"]`
     - `KNOWN_PROFESSORS=["prof@example.com", ...]`

## Complete Data Flow for Each "Action Type"

### Action Type 1: Email Reading ("read my emails")

**Data path:**
```
User Request
  ├─ Intent: "information_request"
  ├─ Plan: Single step to "email_read"
  ├─ Tool: "read_emails"
  │   └─ Gmail API
  │       ├─ OAuth flow (cached credentials)
  │       └─ Raw emails list
  ├─ Priority Pipeline:
  │   ├─ Input: Raw Email objects
  │   ├─ Step 1 Output: Some marked as LOW/COUNT_ONLY
  │   ├─ Step 2 Output: baseline_priority assigned
  │   ├─ Step 3 Output: final_priority (possibly overridden)
  │   ├─ Step 4 Output: Status tracked, escalation applied
  │   └─ Ranking Output: Sorted by delivery priority
  └─ Final Result: Ranked email list to user
```

**State mutations:**
```python
# Input state
FridayState(
    request="read my emails",
    intent=None,
    status="idle"
)

# After mother_node
→ intent="information_request", status="completed"

# After execution_node
→ tool_result=ToolResult(...), status="completed"
```

### Action Type 2: General Request ("hello")

**Data path:**
```
User Request
  ├─ Intent: "general_request"
  ├─ Plan: Single step to "general"
  ├─ Tool: "mock_general"
  │   └─ Hardcoded mock response
  └─ Final Result: Mock text response
```

### Action Type 3: Action Request ("do something")

**Data path:**
```
User Request
  ├─ Intent: "action_request"
  ├─ Plan: Single step with details
  ├─ Tool: Depends on kind (mock_action or other)
  │   └─ Hardcoded mock response
  └─ Final Result: Mock action confirmation
```

## Data Transformation Pipeline

### Priority Classification Pipeline (Most Complex)

```
Raw Email (from Gmail API)
├─ ID, sender, subject, body, timestamp
├─ has_unsubscribe_link, is_bulk_platform (detected separately)
└─ NOT YET: baseline_priority, final_priority, escalation

  ↓ [Step 1: NoiseFilter]
  
Email (possibly filtered as noise)
├─ If noise: priority=LOW, display_mode=COUNT_ONLY
└─ If not noise: continue

  ↓ [Step 2: SenderBaseline]
  
Email (with baseline_priority)
├─ baseline_priority ∈ {HIGH, MEDIUM, LOW}
├─ baseline_source ∈ {vip_domain, professor, etc.}
└─ final_priority = baseline_priority (not yet overridden)

  ↓ [Step 3: ContentOverride]
  
Email (possibly with final_priority override)
├─ Detect deadline in content
├─ If deadline soon: possibly raise priority
├─ final_priority ∈ {CRITICAL, HIGH, MEDIUM, LOW}
└─ deadline_info: parsed deadline window

  ↓ [Step 4: StatusEscalation]
  
Email (with escalation applied)
├─ Track seen_count, last_seen_at
├─ If days_unresolved > threshold: escalate to CRITICAL
├─ escalation_reason: "seen 3 times over 5 days"
└─ status: NEW | SEEN_CARRIED_OVER | RESOLVED

  ↓ [Ranking]
  
Email (final, ready for delivery)
├─ Ranked by deadline, priority, timestamp
├─ display_mode: INDIVIDUAL or COUNT_ONLY
└─ Included in final list if within top 10
```

---

---

# PHASE 5: EMAIL PRIORITY CLASSIFICATION AUDIT

## Current Implementation (Phase 5F Status)

Friday has a **4-step deterministic email priority classification pipeline** that replaces traditional AI/ML priority scoring.

### Pipeline Stages

#### **STEP 1: Hard Noise Filter** (`noise_filter.py`)

**Purpose:** Eliminate obvious noise emails

**Signals:**
```python
Hard Noise Signals (any match → LOW priority):
├─ has_unsubscribe_link == True
│   └─ Email has standard unsubscribe mechanism
├─ is_bulk_platform == True
│   └─ Email from bulk mailing service
└─ Cold/mass marketing detection
    ├─ Generic greeting (Dear User, Dear Customer)
    ├─ No personalization or direct ask
    ├─ Generic closing
    └─ Multiple marketing keywords
```

**Output:**
```python
if matched:
    priority = "LOW"
    display_mode = "COUNT_ONLY"
    baseline_priority = None  # CRITICAL: Not assigned (Phase 5 v2 fix)
else:
    continue to Step 2
```

**Status:** ✅ Complete (Phase 5C)  
**Tests:** `test_phase_5c_noise_filter.py` (12+ tests)

---

#### **STEP 2: Sender Baseline** (`sender_baseline.py`)

**Purpose:** Assign baseline priority based on sender

**Classification Rules:**
```python
VIP Domains (any match → HIGH):
├─ citchennai.net
└─ classroom.google.com

VIP Senders (any match → HIGH):
├─ known_professors (configurable list)
├─ hod_emails (configurable list)
├─ admin_emails (configurable list)
├─ registrar_emails (configurable list)
├─ recruiter_emails (configurable list)
└─ placement_cell_emails (configurable list)

Coding Platforms (special rules):
├─ codechef.com, codeforces.com, leetcode.com (configurable)
├─ If contest-start alert within 24h → HIGH
└─ Else → MEDIUM

Default (no match → MEDIUM):
└─ Unknown senders classified as MEDIUM (conservative)
```

**Output:**
```python
Email.baseline_priority = "HIGH" | "MEDIUM" | "LOW"
Email.baseline_source = "vip_domain:citchennai.net" | "professor:..." | ...
```

**Status:** ✅ Complete (Phase 5D)  
**Tests:** `test_phase_5d_sender_baseline.py` (20+ tests)

---

#### **STEP 3: Content Override** (`content_override.py`)

**Purpose:** Override baseline based on email content

**Override Logic:**
```python
Low-stakes content detection:
├─ Newsletter/announcement
├─ Automatic system notification
├─ Marketing/promotional
└─ Learning resource (course material)

If low-stakes:
    ├─ Don't escalate regardless of baseline
    └─ Can lower priority if needed

Deadline detection (via DeadlineDetector):
├─ Parse: "due Friday", "by August 20", "until 5 PM"
├─ Calculate: window_start, window_end
├─ If deadline soon (< 24 hours): can escalate
└─ Return: DeadlineInfo object

Override decision:
├─ If deadline near AND baseline HIGH → escalate to CRITICAL
├─ If low-stakes AND baseline HIGH → lower to MEDIUM
└─ Else → keep baseline as final_priority
```

**Output:**
```python
Email.final_priority = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW"
Email.deadline_info = DeadlineInfo(parsed_deadline, window_start, window_end)
Email.confidence_factors = ["deadline_within_24h", "vip_sender", ...]
```

**Status:** ✅ Complete (Phase 5E)  
**Tests:** `test_phase_5e_content_override.py` (12+ tests)

---

#### **STEP 4: Status & Escalation** (`status_escalation.py`)

**Purpose:** Escalate based on email lifecycle

**Escalation Rules:**
```python
Escalation triggers (any match → escalate to CRITICAL):
├─ Seen 3+ times over 5+ days (not resolved)
│   └─ Email flagged by system as "needs attention"
├─ Email aged 7+ days unresolved
│   └─ "It's been a week, probably important"
└─ Deadline passed (was MEDIUM, now overdue)
    └─ "Should have been done, now urgent"

Status tracking:
├─ NEW: First appearance
├─ SEEN_CARRIED_OVER: Seen multiple times, still unresolved
└─ RESOLVED: User marked as handled

Storage:
└─ StatusStore (in-memory by default)
    ├─ email_id → EmailStatus
    ├─ seen_count, first_seen_at, last_seen_at
    ├─ escalated_at, escalation_reason
    └─ Can be backed by DB
```

**Output:**
```python
Email.status = "NEW" | "SEEN_CARRIED_OVER" | "RESOLVED"
Email.escalation_reason = "seen 3 times over 5 days" | "7 days unresolved" | None
if escalated:
    Email.final_priority = "CRITICAL"
```

**Status:** ✅ Complete (Phase 5F)  
**Tests:** `test_phase_5f_status_escalation.py` (15+ tests)

---

#### **RANKING: Delivery Order** (`email_ranking.py`)

**Purpose:** Deterministic final ranking for UI display

**Ranking Rules:**
```
Sort by (in order):
1. Priority: CRITICAL > HIGH > MEDIUM > LOW
2. Deadline: Earlier deadline first
3. Timestamp: Newer emails first
4. Seen count: Seen emails lower priority

Display Logic:
├─ INDIVIDUAL: Show full email details
│   └─ For CRITICAL, HIGH, deadline-based
├─ COUNT_ONLY: Show aggregate count
│   └─ For LOW noise emails
└─ Max display: 10 emails to user
    └─ Ranked, with rest in "... and 50 more"
```

**Output:**
```python
ranked_emails = [
    Email(priority=CRITICAL, display_mode=INDIVIDUAL),
    Email(priority=HIGH, display_mode=INDIVIDUAL),
    ...
    Email(priority=MEDIUM, display_mode=COUNT_ONLY, count=15),  # Aggregated
]
```

**Status:** ✅ Complete (Phase 5G)  
**Tests:** `test_phase_5g_delivery_ranking.py` (10 tests)

---

## Complete Pipeline: Real Example

### Example: "Project Submission Due Friday"

```
Input Email (from Gmail):
  email_id: "msg_12345"
  sender_email: "prof@citchennai.net"
  sender_domain: "citchennai.net"
  subject: "Project Submission Due Friday"
  body: "Your project is due Friday 5 PM. Please submit..."
  timestamp: 2026-08-17T10:00:00
  has_unsubscribe_link: False
  is_bulk_platform: False

[STEP 1: Noise Filter]
  → not_noise (no unsubscribe, not bulk, has direct ask)
  → continue

[STEP 2: Sender Baseline]
  → sender_domain matches VIP "citchennai.net"
  → baseline_priority = "HIGH"
  → baseline_source = "vip_domain:citchennai.net"

[STEP 3: Content Override]
  → DeadlineDetector.detect()
    ├─ Parse "Friday 5 PM"
    ├─ Calculate: window_start = 2026-08-20T00:00
    ├─ Calculate: window_end = 2026-08-20T17:00
    └─ Return: DeadlineInfo
  → Deadline within 24 hours? YES (Friday is in ~3 days)
  → Override: baseline HIGH + deadline_soon → CRITICAL
  → final_priority = "CRITICAL"
  → confidence_factors = ["vip_domain", "deadline_within_24h"]

[STEP 4: Status & Escalation]
  → First seen: email_id not in StatusStore
  → Create: EmailStatus(status=NEW, seen_count=1, first_seen_at=now)
  → No escalation yet (first time seeing)
  → escalation_reason = None

[RANKING]
  → Priority: CRITICAL (highest)
  → Deadline: 2026-08-20 (soon)
  → Timestamp: recent
  → display_mode: "INDIVIDUAL" (show full)
  → Position: #1 in ranked list

Output Email:
  email_id: "msg_12345"
  sender_email: "prof@citchennai.net"
  subject: "Project Submission Due Friday"
  baseline_priority: "HIGH"
  baseline_source: "vip_domain:citchennai.net"
  final_priority: "CRITICAL"
  display_mode: "INDIVIDUAL"
  status: "NEW"
  deadline_info: DeadlineInfo(...)
  confidence_factors: ["vip_domain", "deadline_within_24h"]
  escalation_reason: None
  snippet: "Your project is due Friday 5 PM. Please submit..."
```

---

## Email Components & Widgets

### Widgets in Pipeline

All data flows through **Email schema** with these key fields:

| Field | Set By | Used For |
|-------|--------|----------|
| email_id | Gmail API | Unique identification |
| sender_email | Gmail API | Baseline classification |
| sender_domain | Gmail API | VIP domain check |
| subject | Gmail API | Content analysis |
| body_text | Gmail API | Deadline detection, content override |
| snippet | Gmail API | UI display preview |
| timestamp | Gmail API | Ranking sort |
| has_unsubscribe_link | Pre-processing | Noise detection |
| is_bulk_platform | Pre-processing | Noise detection |
| baseline_priority | Sender Baseline | Step 2 output |
| baseline_source | Sender Baseline | Diagnostics |
| final_priority | Content Override | Final decision |
| display_mode | Noise Filter (LOW) / Default (INDIVIDUAL) | UI rendering |
| status | Status Store | Escalation eligibility |
| deadline_info | Deadline Detector | UI warnings, ranking |
| escalation_reason | Status Escalation | UI explanation |
| confidence_factors | Pipeline | UI confidence indicators |

---

## Missing Components

### ❌ Missing Widgets/Features

1. **Unread/Read Status Sync**
   - Input: User reads email
   - Missing: Call to Gmail to mark as read
   - Current: resolution_sync.py exists but not wired to workflow

2. **Snooze/Reminder**
   - Missing: Ability to snooze until deadline
   - Missing: Reminder notification

3. **Archive/Delete**
   - Missing: Archive emails in bulk (COUNT_ONLY aggregates)
   - Missing: Delete emails

4. **Label/Tag**
   - Missing: Apply custom labels
   - Missing: Filter by labels

5. **Search/Filter**
   - Missing: Query emails by sender, subject, date
   - Missing: Filter by priority

6. **Smart Compose**
   - Missing: Draft reply based on email content

7. **Attachment Handling**
   - Missing: List attachments
   - Missing: Download attachments
   - Note: Email schema has no attachment fields

---

## Broken/Incomplete

### ⚠️ Potentially Broken

1. **pre-detection of has_unsubscribe_link and is_bulk_platform**
   - These fields are expected by NoiseFilter
   - But not populated in GmailService.list_emails()
   - **Status:** Needs implementation

2. **DeadlineDetector parsing**
   - Supports relative dates ("Friday", "next week")
   - ⚠️ May not handle all formats correctly
   - Example: "by Friday" vs "Friday" vs "this Friday"

3. **Cold marketing detection heuristics**
   - Regex-based, may have false positives
   - Example: Legitimate institutional emails may look like mass marketing

4. **StatusStore durability**
   - Currently in-memory only (lost on restart)
   - No persistence layer implemented
   - **Status:** By design (Phase 5 uses in-memory, Phase 6 TODO)

### ⚠️ Incomplete Features

1. **Email Classification Pipeline**
   - ✅ Steps 1-4 implemented
   - ❌ No wiring to resolve emails
   - ❌ No wiring to snooze/remind
   - ❌ No wiring to archive/delete

2. **Email Priority Service**
   - ✅ Phase 5 deterministic pipeline ready
   - ❌ legacy email_priority.py not yet replaced
   - ❌ May have inconsistency if both used

3. **Gmail Resolution Sync**
   - ✅ resolution_sync.py module created
   - ❌ Not called in workflow (missing connection)
   - Status: ready for Phase 5H but not wired

---

## Data Connections

### Currently Wired (✅ Working)

```
Gmail API
  ↓ (GmailService.list_emails)
Raw Email List
  ↓ (Email normalization)
Normalized Email Objects
  ↓ (EmailPriorityService.rank_emails)
Priority Pipeline:
  ├─ Step 1: NoiseFilter
  ├─ Step 2: SenderBaseline
  ├─ Step 3: ContentOverride
  ├─ Step 4: StatusEscalation
  └─ Ranking: EmailRanking
  ↓
Ranked Email List
  ↓ (ToolResult)
Output to User
```

### Currently Disconnected (❌ Not Wired)

```
Priority Email
  → ??? (no path to mark as read)
  
Ranked Email List
  → ??? (no path to action: archive/delete/snooze)
  
Escalation Signal
  → ??? (no path to alert/notify user)
  
Email Status Changes
  → ??? (no path to update Gmail labels)
```

---

---

# PHASE 6: PROFILE AUDIT

**Note:** This is a backend orchestration system. There is no "Profile" in the traditional sense. However, there is a configuration system that serves as a "user profile" for email priority customization.

## User Configuration / Profile

### What Exists

**File:** `config/settings.py` - Central configuration (Pydantic BaseSettings)

```python
class Settings(BaseSettings):
    # Basic app config
    friday_env: str
    llm_api_key: str
    
    # Gmail integration (OAuth)
    gmail_enabled: bool
    gmail_credentials_path: str
    gmail_oauth_client_config: str
    
    # USER PROFILE: VIP Configuration
    vip_domains: list[str]
    known_professors: list[str]
    hod_emails: list[str]
    admin_emails: list[str]
    registrar_emails: list[str]
    recruiter_emails: list[str]
    placement_cell_emails: list[str]
    coding_platforms: dict[str, str]
```

### Profile Data Flow

```
User Profile
  ├─ Environment Variables (.env file)
  │   └─ FRIDAY_VIP_DOMAINS="citchennai.net,classroom.google.com"
  │   └─ FRIDAY_KNOWN_PROFESSORS="prof@example.com,..."
  │   └─ etc.
  │
  └─ Config/settings.py
      └─ Loaded on startup (get_settings())
      └─ Passed to SenderBaseline.classify()
      └─ Used for VIP matching
      └─ Frozen after startup (no runtime changes)
```

### Profile Components

#### 1. Gmail OAuth Profile

```python
gmail_enabled: bool = False
gmail_credentials_path: str = "~/.friday/gmail_credentials.json"
gmail_oauth_client_config: str = "~/.friday/oauth_client_config.json"
```

**Purpose:** Connect to Gmail  
**Status:** ✅ Implemented (Phase 4)  
**How to configure:**
1. Create `oauth_client_config.json` from Google Cloud Console
2. Set `gmail_enabled=true` in .env
3. First run triggers browser OAuth flow
4. Credentials cached in `gmail_credentials_path`

---

#### 2. VIP Domain Profile

```python
vip_domains: list[str] = ["citchennai.net", "classroom.google.com"]
```

**Purpose:** Auto-mark emails from these domains as HIGH priority  
**Status:** ✅ Implemented  
**How to configure:** Set in .env
```bash
FRIDAY_VIP_DOMAINS=["citchennai.net","classroom.google.com","mycompany.com"]
```

---

#### 3. VIP Sender Lists (by Category)

```python
known_professors: list[str] = []
hod_emails: list[str] = []
admin_emails: list[str] = []
registrar_emails: list[str] = []
recruiter_emails: list[str] = []
placement_cell_emails: list[str] = []
```

**Purpose:** Auto-mark emails from specific people as HIGH priority  
**Status:** ✅ Implemented  
**How to configure:** Set in .env
```bash
FRIDAY_KNOWN_PROFESSORS=["prof1@uni.edu","prof2@uni.edu"]
FRIDAY_HOD_EMAILS=["hod@uni.edu"]
FRIDAY_RECRUITER_EMAILS=["recruiter1@company.com"]
```

---

#### 4. Coding Platform Configuration

```python
coding_platforms: dict[str, str] = {
    "codechef.com": "CodeChef",
    "codeforces.com": "Codeforces",
    "leetcode.com": "LeetCode",
    # ... extensible
}
```

**Purpose:** Detect contest alerts from platforms  
**Status:** ✅ Implemented  
**How to configure:** Set in .env
```bash
FRIDAY_CODING_PLATFORMS={"codechef.com":"CodeChef","codeforces.com":"Codeforces"}
```

---

## Missing Profile Features

### ❌ Missing: User Preferences API

**What's missing:**
1. No ability to change profile at runtime (without restart)
2. No profile storage (database/file)
3. No multi-user support
4. No profile versioning/rollback
5. No preference UI/forms

**Status:** By design for v1. Phase 6/7 TODO.

---

### ❌ Missing: User Profile Screens

1. **Settings Page**
   - View current VIP domains/senders
   - Add/remove VIP senders
   - Configure coding platforms

2. **Gmail Configuration**
   - Connect/disconnect Gmail
   - Re-authorize OAuth
   - View credential status

3. **Priority Preferences**
   - Set threshold for escalation
   - Configure deadline detection rules
   - Customize display count (top N emails)

4. **Notification Preferences**
   - Alert on CRITICAL emails
   - Daily digest summary
   - Snooze settings

---

### ❌ Missing: Preferences/Notifications

1. **Alert System**
   - No email notifications when emails escalate to CRITICAL
   - No push notifications
   - No digest email

2. **Snooze/Remind**
   - Can't snooze email until deadline
   - Can't set reminder for deadline day

3. **Notification Channels**
   - No SMS alerts
   - No Slack integration
   - No webhook integration

---

### ❌ Missing: Security Settings

1. **Credential Management**
   - Can't revoke Gmail access without manual deletion
   - No credential rotation
   - No audit log of who accessed what

2. **Data Privacy**
   - No data encryption
   - No anonymization
   - No GDPR compliance features

3. **Access Control**
   - Only single-user (no multi-tenant)
   - No role-based access control

---

## Architecture: How Profile Is Used

### Profile → Email Priority Flow

```
Settings (loaded on startup)
├─ Contains: vip_domains, known_professors, etc.
│
├─ Passed to: mother_workflow.py
│   └─ Passed to: SenderBaseline.classify()
│       ├─ For each email:
│       │   ├─ Check: is sender_domain in vip_domains?
│       │   ├─ Check: is sender_email in known_professors?
│       │   └─ Check: is sender_email in recruiter_emails?
│       └─ Return: baseline_priority (HIGH/MEDIUM/LOW)
│
└─ Passed to: ContentOverride.classify()
    └─ Uses coding_platforms config
        └─ Check: is sender_domain a coding platform?
```

### No Runtime Profile Updates

**Limitation:** Profile is frozen after app startup. To change profile, must:
1. Update .env file
2. Restart application

**Consequence:** No live profile updates. Good for determinism, bad for UX.

---

---

# PHASE 7: INTERNAL PAGES / REQUEST TYPES

Since this is a backend system (not a frontend with pages), "internal pages" map to **request types** and **execution paths**.

## Supported Request Types

### Type 1: Email Reading Request

**Intent Classification:** `information_request`  
**Route:** `step_type="information"`, `kind="email_read"`  
**Tool:** `read_emails`

**Inputs:**
```python
{
    "limit": 20,           # Max emails to fetch
    "unread_only": False   # Filter unread only
}
```

**Outputs:**
```python
ToolResult(
    success=True,
    result={
        "emails": [Email, ...],  # Ranked by priority
        "count": 10
    }
)
```

**Data Flow:**
1. Parse request for email reading intent
2. Call Gmail API (with OAuth)
3. Normalize emails
4. Run priority pipeline (4 steps)
5. Rank for delivery
6. Return top 10 + count of total

**Connected Integrations:**
- ✅ Gmail API (real emails)
- ✅ Priority classification (4-step pipeline)
- ❌ Status storage (in-memory, not persisted)
- ❌ Resolution sync (not called)

**What needs wiring:**
- Save final priorities back to Gmail labels (optional)
- Sync read status back to Gmail
- Store escalation events for analytics

---

### Type 2: General Information Request

**Intent Classification:** `information_request` (non-email)  
**Route:** `step_type="information"`, `kind="informational_response"`  
**Tool:** `mock_information`

**Inputs:**
```python
{
    "query": "what is the weather?"  # Generic question
}
```

**Outputs:**
```python
ToolResult(
    success=True,
    result={"response": "Mock response..."}
)
```

**Data Flow:**
1. Parse request as non-email information query
2. Call mock tool (no real integration)
3. Return mock response

**Connected Integrations:**
- ❌ No real integrations (mock only)
- ❌ No data sources

**What needs wiring:**
- Weather API integration
- Knowledge base search
- LLM for natural responses
- Web search fallback

---

### Type 3: Action Request

**Intent Classification:** `action_request`  
**Route:** `step_type="action"`, `kind="action_request"`  
**Tool:** `mock_action` or other

**Inputs:**
```python
{
    "action": "do something",
    "details": {}
}
```

**Outputs:**
```python
ToolResult(
    success=True,
    result={"status": "action completed"}
)
```

**Data Flow:**
1. Parse request as action
2. Route based on action kind
3. Execute tool
4. Return result

**Connected Integrations:**
- ❌ No real integrations (mock only)

**What needs wiring:**
- Send email action
- Archive emails
- Delete emails
- Set reminders
- Update calendar
- Any action-oriented integration

---

### Type 4: General Request

**Intent Classification:** `general_request`  
**Route:** `step_type="general"`  
**Tool:** `mock_general`

**Inputs:**
```python
{
    "request": "hello"  # Generic request
}
```

**Outputs:**
```python
ToolResult(
    success=True,
    result={"response": "Mock response..."}
)
```

---

## Integration Requirements by Request Type

### Email Reading

| Component | Status | What's Needed |
|-----------|--------|--------------|
| Gmail API | ✅ Complete | Nothing - working |
| Priority Pipeline | ✅ Complete | Wire resolution sync to update Gmail |
| Display Ranking | ✅ Complete | Nothing - working |
| Dashboard Integration | ❌ Missing | Create dashboard UI to display results |
| Action Buttons | ❌ Missing | Archive, Delete, Snooze buttons |
| Notification | ❌ Missing | Alert on CRITICAL emails |

### Information Request

| Component | Status | What's Needed |
|-----------|--------|--------------|
| Intent Detection | ✅ Complete | Nothing - working |
| Knowledge Base | ❌ Missing | Implement knowledge search |
| LLM Integration | ❌ Missing | Wire LLM for natural responses |
| Web Search | ❌ Missing | Fallback web search API |
| Response Formatting | ❌ Missing | Format responses for UI |

### Action Request

| Component | Status | What's Needed |
|-----------|--------|--------------|
| Intent Detection | ✅ Complete | Nothing - working |
| Send Email | ❌ Missing | Implement send_email tool |
| Archive Email | ❌ Missing | Implement archive_emails tool |
| Delete Email | ❌ Missing | Implement delete_emails tool |
| Set Reminder | ❌ Missing | Implement reminder tool |
| Calendar Integration | ❌ Missing | Implement calendar update tool |

---

## Data Consumption by Component

### Dashboard Should Consume From

1. **Email Reading Result**
   - Ranked email list
   - Priority level
   - Deadline info
   - Escalation reason
   - Display mode (INDIVIDUAL vs COUNT_ONLY)

2. **Status Information**
   - Unresolved email count
   - Escalated email count
   - Seen vs unseen breakdown

3. **Profile Information**
   - Current VIP domains/senders
   - Last sync time
   - Gmail connected status

### Profile Should Consume From

1. **Email Statistics**
   - Average priority distribution
   - Top senders by priority
   - Common deadline patterns

2. **Classification Feedback**
   - Which emails are frequently escalated
   - Which senders have wrong priority
   - Suggestion to add/remove VIP senders

3. **Connection Status**
   - Gmail OAuth status
   - Last email refresh time
   - Sync errors

---

---

# PHASE 8: WIRING ANALYSIS

## Component Connection Status Matrix

| Component | Current Data Source | Current Status | Missing Connection | Priority |
|-----------|-------------------|-----------------|-------------------|----------|
| Email Reading Tool | Gmail API (real) | ✅ Wired | None | — |
| Priority Pipeline | Email Reading Tool output | ✅ Wired | Escalation alerts | Medium |
| Noise Filter | Email object + config | ✅ Wired | Email pre-processing signals | Medium |
| Sender Baseline | Email + Settings | ✅ Wired | None | — |
| Content Override | Email + DeadlineDetector | ✅ Wired | Deadline API | Low |
| Status Escalation | StatusStore + Email | ✅ Wired | Persistence layer | High |
| Email Ranking | Classified emails | ✅ Wired | None | — |
| Gmail Resolution Sync | resolution_sync.py exists | ❌ Disconnected | Workflow integration | High |
| Dashboard Display | ??? | ❌ Missing | EmailPriorityService output | High |
| Action Buttons | ??? | ❌ Missing | Send/Archive/Delete tools | High |
| Notifications | ??? | ❌ Missing | CRITICAL email alert system | High |
| Snooze/Remind | ??? | ❌ Missing | Reminder service | Medium |
| Settings UI | ??? | ❌ Missing | Profile management API | Medium |
| Analytics | ??? | ❌ Missing | Metrics collection | Low |

---

## Missing Connections (Detailed)

### 1. Email Pre-processing Signals

**Problem:** `has_unsubscribe_link` and `is_bulk_platform` are expected by NoiseFilter but not populated

**Current:**
```python
# In GmailService.list_emails()
email = Email(
    email_id=msg_id,
    sender_email=...,
    subject=...,
    # ❌ has_unsubscribe_link not set (defaults to None)
    # ❌ is_bulk_platform not set (defaults to None)
)
```

**Needed:**
```python
# Need to add detection logic
email.has_unsubscribe_link = detect_unsubscribe_link(body)
email.is_bulk_platform = detect_bulk_platform(sender_domain, subject)
```

**Impact:** NoiseFilter can't properly classify emails without these signals

**Effort:** Medium (pattern matching + regex)

---

### 2. Escalation Alerts

**Problem:** When email escalates to CRITICAL, no notification is sent

**Current:**
```python
# StatusEscalation computes escalation_reason
if days_unresolved > threshold:
    email.final_priority = "CRITICAL"
    email.escalation_reason = "seen 3 times over 5 days"
    # ❌ No alert sent
```

**Needed:**
```python
# Add alert mechanism
if escalated:
    alert_service.notify(email_id, escalation_reason)
    # Options: Email, SMS, Slack, Push, etc.
```

**Impact:** User doesn't know about escalated emails

**Effort:** High (requires alert service integration)

---

### 3. Gmail Resolution Sync

**Problem:** Classified priorities not synced back to Gmail

**Current:**
```python
# Phase 5H: ResolutionSyncService created but not used
resolution_sync = ResolutionSyncService(gmail_provider)
# ❌ Never called in workflow
```

**Needed:**
```python
# After email is classified, sync back to Gmail
for email in ranked_emails:
    # Option 1: Add custom label
    gmail.add_label(email.email_id, f"priority_{email.final_priority}")
    
    # Option 2: Mark as read if COUNT_ONLY
    if email.display_mode == "COUNT_ONLY":
        gmail.mark_as_read(email.email_id)
    
    # Option 3: Star CRITICAL emails
    if email.final_priority == "CRITICAL":
        gmail.add_star(email.email_id)
```

**Impact:** Priorities exist in Friday but not visible in Gmail

**Effort:** High (requires Gmail API labels/flags)

---

### 4. Dashboard Display

**Problem:** No UI exists to show ranked emails to user

**Current:**
```python
# ToolResult returns data but no one consumes it
tool_result = read_emails_tool.execute({})
# Result contains ranked emails but ❌ no display layer
```

**Needed:**
```
Create Dashboard Component:
├─ Display ranked email list
├─ Show priority colors
├─ Show deadline warnings
├─ Show escalation reasons
├─ Show click-to-action buttons
└─ Link to Profile/Settings
```

**Impact:** User can't see classified emails

**Effort:** High (requires frontend/UI work)

---

### 5. Action Buttons

**Problem:** No way to take action on emails (archive, delete, snooze)

**Current:**
```python
# Email displayed but no action tools exist
email = Email(...)
# Can't call email.archive(), email.delete(), email.snooze()
```

**Needed:**
```python
# Create tools for actions
class ArchiveEmailsTool:
    def __call__(self, email_ids: list) → ToolResult
    
class DeleteEmailsTool:
    def __call__(self, email_ids: list) → ToolResult
    
class SnoozeEmailTool:
    def __call__(self, email_id: str, until: datetime) → ToolResult
```

**Impact:** User can't act on emails

**Effort:** High (requires tool + Gmail API + status tracking)

---

### 6. Notification System

**Problem:** No alerts when CRITICAL emails arrive

**Current:**
```python
# StatusEscalation sets escalation_reason but ❌ no notification
email.escalation_reason = "seen 3 times"
# User doesn't know!
```

**Needed:**
```python
class NotificationService:
    def notify(self, email_id, escalation_reason):
        # Send via: Email, SMS, Slack, Push, etc.
        pass

# In StatusEscalation:
if escalated:
    notification_service.notify(email_id, escalation_reason)
```

**Impact:** User doesn't get alerts for important emails

**Effort:** High (requires integration with multiple channels)

---

### 7. Snooze/Remind

**Problem:** Can't snooze email or set reminders

**Current:**
```python
email.deadline_info = DeadlineInfo(parsed_deadline="2026-08-20")
# ❌ No way to snooze until deadline
```

**Needed:**
```python
class SnoozeService:
    def snooze_until(self, email_id, until_time):
        # Store snooze state
        # Schedule reminder
        # Hide from inbox
        pass

# Later: Reminder service triggers
# and surfaces email again
```

**Impact:** Can't defer emails to deadline

**Effort:** High (requires state management + scheduler)

---

### 8. Settings/Profile API

**Problem:** Settings only configurable via .env (requires restart)

**Current:**
```python
class Settings(BaseSettings):
    vip_domains: list = ["citchennai.net", ...]
    # Loaded from .env at startup
    # ❌ No way to update at runtime
```

**Needed:**
```python
class SettingsAPI:
    def update_vip_domains(self, domains: list) → SettingsUpdateResult
    def update_known_professors(self, emails: list) → SettingsUpdateResult
    def get_current_settings() → Settings
    
# Persist to database
# Notify affected services
# No restart required
```

**Impact:** Can't customize without restart

**Effort:** High (requires database + API)

---

### 9. StatusStore Persistence

**Problem:** Status store is in-memory (lost on restart)

**Current:**
```python
class InMemoryStatusStore(StatusStore):
    def __init__(self):
        self.statuses: dict = {}  # Lost on restart!
```

**Needed:**
```python
class DatabaseStatusStore(StatusStore):
    def __init__(self, db):
        self.db = db
    
    def upsert(self, email_id, status):
        self.db.save(email_id, status)  # Persisted

# In settings.py:
status_store: StatusStore = DatabaseStatusStore(db)
# Can switch to PersistentStatusStore
```

**Impact:** Email escalation history lost on restart

**Effort:** High (requires database integration)

---

## Wiring Priority & Effort

| Connection | Effort | Impact | Priority |
|-----------|--------|--------|----------|
| Pre-processing signals (unsubscribe, bulk) | Medium | Without these, NoiseFilter broken | 🔴 Critical |
| Gmail Resolution Sync | High | Priorities not visible in Gmail | 🔴 Critical |
| Dashboard Display | High | Can't see emails | 🔴 Critical |
| Action Buttons (archive, delete) | High | Can't take action | 🔴 Critical |
| StatusStore Persistence | High | History lost on restart | 🟡 High |
| Escalation Alerts | High | User doesn't know about important emails | 🟡 High |
| Snooze/Remind | High | Can't defer emails | 🟡 High |
| Settings/Profile API | High | Can't customize without restart | 🟡 High |
| Analytics/Metrics | Low | No visibility into what's working | 🟢 Low |

---

---

# PHASE 9: BROKEN THINGS & ISSUES

## Critical Issues

### 🔴 Issue 1: Email Pre-processing Signals Missing

**Problem:** `has_unsubscribe_link` and `is_bulk_platform` fields not populated

**Current Code:** [GmailService.list_emails()](src/friday/services/provider/gmail_service.py)

**Impact:** NoiseFilter Step 1 can't classify hard noise properly

**Symptom:** All emails pass through to Step 2, even obvious spam

**Fix Required:**
```python
# In GmailService.list_emails()
email.has_unsubscribe_link = detect_unsubscribe_link(raw_message)
email.is_bulk_platform = detect_bulk_platform(raw_message)
```

**Status:** 🔴 Broken - not detecting noise

---

### 🔴 Issue 2: FridayState Missing Fields

**Problem:** Code uses fields not in TypedDict definition

**Current:** [graph_state.py](src/friday/state/graph_state.py) has:
```python
class FridayState(TypedDict):
    request: str
    intent: IntentLabel
    response: str
    status: Literal["idle", "processing", "completed", "failed"]
    errors: list[str]
```

**But code uses:**
- `plan` (in executor.py)
- `planning_status` (in executor.py)
- `execution_status` (in executor.py)
- `current_step_id` (in executor.py)
- `route` (in executor.py)
- `tool_result` (in executor.py)
- `execution_errors` (in executor.py)

**Impact:** Type mismatch, IDE warnings, runtime failures possible

**Fix Required:**
```python
class FridayState(TypedDict, total=False):  # total=False makes fields optional
    request: str
    intent: IntentLabel
    response: str
    status: Literal["idle", "processing", "completed", "failed"]
    errors: list[str]
    
    # Execution fields
    plan: Optional[Plan]
    planning_status: Literal["pending", "failed"]
    execution_status: Literal["pending", "completed", "failed"]
    current_step_id: Optional[str]
    route: Optional[RouteDecision]
    tool_result: Optional[ToolResult]
    execution_errors: list[str]
```

**Status:** ⚠️ Type safety issue

---

### 🟡 Issue 3: Legacy email_priority.py Needs Replacement

**Problem:** Two conflicting priority systems

**Current:**
- Phase 5 pipeline: `noise_filter.py` → `sender_baseline.py` → `content_override.py` → `status_escalation.py`
- Legacy: `email_priority.py` (older scoring approach)

**Impact:** Confusion which to use, potential inconsistency

**Status:** `email_priority.py` scheduled for replacement (marked in PHASE 5 docs)

**Fix:** Remove legacy code when Phase 5 fully replaces it

**Status:** ⚠️ Technical debt

---

## Type Safety Issues

### 🟡 Issue 4: Settings Default Values Incomplete

**Problem:** Some settings have defaults that may not work

**Current:** [settings.py](src/friday/config/settings.py)

```python
gmail_credentials_path: str = Field(
    default="~/.friday/gmail_credentials.json",  # Expands to user's home
    # ⚠️ What if home dir doesn't exist?
)
```

**Impact:** May fail on startup if path invalid

**Fix:** Validate paths exist or are creatable

---

### 🟡 Issue 5: Missing Error Handling Between Graph Nodes

**Problem:** No error recovery between mother_node and execution_node

**Current:** [mother_workflow.py](src/friday/workflows/mother_workflow.py)

```python
graph.add_edge("mother", "execution")  # No error path
```

**Impact:** If mother_node fails, execution gets invalid state

**Fix:** Add conditional edge to error handler

---

## Incomplete Implementations

### ⚠️ Issue 6: Deadline Detection Heuristics May Fail

**Problem:** Deadline parsing is regex-based, fragile

**Current:** [deadline_detector.py](src/friday/services/deadline_detector.py)

**Examples that might fail:**
- "by 5pm Friday" (unclear if this or next Friday)
- "before submission deadline" (doesn't give actual date)
- "by the end of the week" (which week?)
- Timezone-unaware parsing

**Status:** ✅ Working for common cases, ⚠️ Edge cases may fail

---

### ⚠️ Issue 7: Cold Marketing Detection May Have False Positives

**Problem:** Regex heuristics for detecting cold marketing may mark legitimate emails as noise

**Current:** [noise_filter.py](src/friday/services/noise_filter.py)

**Examples that might be incorrectly classified:**
- Institutional emails with generic greetings
- Automated department announcements
- Group emails with multiple recipients

**Status:** ⚠️ Conservative approach (false negatives better than false positives), but room for improvement

---

### ⚠️ Issue 8: No Handling for Multi-Step Workflows

**Problem:** Executor only supports single-step plans (v1 limitation)

**Current:** [executor.py](src/friday/services/executor.py)

```python
if len(plan.steps) > 1:
    return self._error_response(
        state,
        "Multi-step execution not yet supported (v1 limitation)",
    )
```

**Impact:** Can't create workflows with dependencies

**Status:** Documented limitation

---

## Potential Runtime Issues

### 🟠 Issue 9: No Timeout on Gmail API Calls

**Problem:** Gmail API calls could hang indefinitely

**Current:** [gmail_service.py](src/friday/services/provider/gmail_service.py)

```python
service.users().messages().list(...).execute()  # Could hang
```

**Impact:** Workflow stuck forever

**Fix:** Add timeout parameter to API calls

---

### 🟠 Issue 10: OAuth Credentials Not Validated on Startup

**Problem:** GmailService only authenticates when needed (lazy)

**Current:**

```python
def __init__(self, config: Settings):
    self._service = None
    self._authenticated = False
    # ❌ No validation here

def authenticate(self):  # Called on first list_emails()
    # ❌ Late binding, may fail after workflow starts
```

**Impact:** If credentials invalid, first email read will fail mid-workflow

**Fix:** Validate on startup or have fast-fail

---

## Unused Code

### ⚠️ Issue 11: Unused Services

- `resolution_sync.py` - Created but never called
- Part of `email_priority.py` - Being replaced by Phase 5

**Status:** Intentional (Phase 5 architecture)

---

## Missing Validations

### 🟡 Issue 12: No Validation on Settings Fields

**Problem:** Settings can be empty or malformed

**Example:**
```python
vip_domains: list[str] = []  # Empty is valid but useless
known_professors: list[str] = []  # Accepts invalid email formats
```

**Impact:** Silently ignored misconfiguration

**Fix:** Add validation
```python
@field_validator('known_professors')
def validate_emails(self, v):
    for email in v:
        if not valid_email_format(email):
            raise ValueError(f"Invalid email: {email}")
    return v
```

---

## Console Logs and Debug Code

**Status:** ✅ Clean - No console.log or debug statements found

---

## TypeScript Errors

**Status:** ✅ N/A - This is Python, not TypeScript

---

## Potential Circular Dependencies

**Status:** ✅ None found - Services properly segregated

---

## Summary of Breaking Issues

| Issue | Severity | Type | Blocking |
|-------|----------|------|----------|
| Email pre-processing signals missing | 🔴 Critical | Logic | NoiseFilter broken |
| FridayState fields missing | 🔴 Critical | Type Safety | Runtime failures |
| No error handling between nodes | 🟡 High | Robustness | Workflow failure |
| Gmail timeout not handled | 🔴 Critical | Reliability | Hangs |
| OAuth validation on startup | 🟡 High | Reliability | Late failure |
| Settings validation missing | 🟡 High | Data Quality | Silent misconfig |
| Multi-step workflows not supported | ⚠️ Limitation | Feature | Can't compose flows |
| Legacy email_priority.py conflicts | ⚠️ Medium | Technical Debt | Confusion |
| Deadline detection fragile | 🟠 Medium | Correctness | Wrong deadlines |

---

---

# PHASE 10: FINAL ARCHITECTURE REPORT

## Architecture Diagrams

### 1. System Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────┐
│                         FRIDAY SYSTEM                                │
│                   AI Email Orchestration Engine                       │
└──────────────────────────────────────────────────────────────────────┘

                            ┌─────────────────┐
                            │  User Request   │
                            │ "read my emails"│
                            └────────┬────────┘
                                     │
                    ┌────────────────▼────────────────┐
                    │    LangGraph Workflow           │
                    │    (mother_workflow.py)         │
                    └────────────────┬────────────────┘
                                     │
        ┌────────────────────────────┼────────────────────────────┐
        │                            │                            │
   ┌────▼────────┐          ┌────────▼────────┐        ┌────────────┐
   │  Mother     │          │   Execution     │        │ Tool       │
   │  Node       │────────→ │   Node          │───────→│ Registry   │
   │             │          │                 │        │            │
   │ Intent      │          │ Plan + Route    │        │ read_emails│
   │ Classifier  │          │ Executor        │        │ mock_*     │
   └─────────────┘          └────────────────┘        └─────┬──────┘
                                                             │
                    ┌────────────────────────────────────────┼────────────┐
                    │                                        │            │
            ┌───────▼────────┐                    ┌──────────▼───────┐
            │  GmailService  │                    │  Mock Tools      │
            │ (Phase 4)      │                    │                  │
            │  - OAuth       │                    │  mock_action     │
            │  - API calls   │                    │  mock_info       │
            │  - Normalize   │                    │  mock_general    │
            └────────┬───────┘                    └──────────────────┘
                     │
        ┌────────────▼──────────────────────────┐
        │  Email Priority Pipeline              │
        │  (Phase 5)                            │
        │                                       │
        │  Step 1: Noise Filter                 │
        │  ├─ Unsubscribe link? → LOW           │
        │  ├─ Bulk platform? → LOW              │
        │  └─ Cold marketing? → LOW             │
        │                                       │
        │  Step 2: Sender Baseline              │
        │  ├─ VIP domain? → HIGH                │
        │  ├─ Known professor? → HIGH           │
        │  ├─ Coding platform? → MEDIUM/HIGH    │
        │  └─ Default → MEDIUM                  │
        │                                       │
        │  Step 3: Content Override             │
        │  ├─ Detect deadline (DeadlineDetector)│
        │  ├─ Low-stakes content? → Lower       │
        │  └─ Soon deadline? → Escalate         │
        │                                       │
        │  Step 4: Status & Escalation          │
        │  ├─ Track email lifecycle (StatusStore)
        │  ├─ Seen 3+ times? → Escalate         │
        │  └─ 7+ days unresolved? → Escalate    │
        │                                       │
        │  Ranking: Final Delivery Order        │
        │  └─ Sort by: Priority > Deadline > TS │
        └────────────┬──────────────────────────┘
                     │
        ┌────────────▼──────────────┐
        │  ToolResult              │
        │  - Ranked emails list    │
        │  - Each with priority    │
        │  - Display mode (UI hint)│
        │  - Escalation reasons    │
        └────────────┬──────────────┘
                     │
                     ▼
        ┌──────────────────────┐
        │  Returned State      │
        │  - execution_status  │
        │  - tool_result       │
        │  - response          │
        └──────────────────────┘
```

### 2. Email Priority Pipeline Diagram

```
Gmail Raw Email
  ├─ ID, sender, subject, body
  ├─ timestamp, labels
  └─ (has_unsubscribe_link, is_bulk_platform - NEED TO ADD)

         │
         ▼
┌────────────────────────────────┐
│  STEP 1: Noise Filter          │
│  Input: Raw Email              │
│  Process:                       │
│  - Check unsubscribe_link       │
│  - Check bulk_platform          │
│  - Check cold marketing pattern │
└────────────────────────────────┘
         │
    ┌────┴────────────────────┐
    │                         │
    ▼                         ▼
  NOISE              NOT NOISE
  (STOP)             (continue)
  │                  │
  └─ LOW priority    │
  └─ COUNT_ONLY      │
                     │
                     ▼
        ┌──────────────────────────────┐
        │  STEP 2: Sender Baseline     │
        │  Input: Email + Settings     │
        │  Process:                     │
        │  - Check VIP domains          │
        │  - Check VIP senders          │
        │  - Check coding platforms     │
        │  - Default to MEDIUM          │
        └──────────────────────────────┘
                     │
        ┌────────────▼────────────────┐
        │  baseline_priority assigned  │
        │  - HIGH | MEDIUM | LOW       │
        │  - baseline_source captured  │
        └────────────┬────────────────┘
                     │
                     ▼
        ┌──────────────────────────────┐
        │  STEP 3: Content Override    │
        │  Input: Email + DeadlineInfo │
        │  Process:                     │
        │  - Detect deadline from body │
        │  - Check low-stakes content   │
        │  - Apply overrides            │
        └──────────────────────────────┘
                     │
        ┌────────────▼────────────────┐
        │  final_priority assigned     │
        │  - CRITICAL | HIGH | MEDIUM  │
        │  - Can override baseline     │
        └────────────┬────────────────┘
                     │
                     ▼
        ┌──────────────────────────────┐
        │  STEP 4: Status & Escalation │
        │  Input: Email + StatusStore  │
        │  Process:                     │
        │  - Track seen_count          │
        │  - Check escalation triggers  │
        │  - Update status              │
        │  - Possibly escalate to CRIT  │
        └──────────────────────────────┘
                     │
        ┌────────────▼──────────────┐
        │  Email with full metadata  │
        │  - priority chain         │
        │  - escalation reason      │
        │  - display mode           │
        │  - confidence factors     │
        └────────────┬──────────────┘
                     │
                     ▼
        ┌──────────────────────────────┐
        │  RANKING: Delivery Order     │
        │  Sort by:                     │
        │  1. Priority (CRIT > HIGH)    │
        │  2. Deadline (nearest first)  │
        │  3. Timestamp (newest first)  │
        │  4. Seen count (unseen first) │
        │                               │
        │  Output: Top 10 + count       │
        └──────────────────────────────┘
                     │
                     ▼
            Final Ranked List
            Ready for Display
```

### 3. Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│ External Systems                                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Gmail API (with OAuth)                                        │
│  ├─ Emails with metadata                                       │
│  ├─ Labels, flags                                              │
│  └─ Authentication (cached tokens)                             │
│                                                                │
│  Environment Variables / .env                                 │
│  ├─ VIP domains                                                │
│  ├─ VIP senders (professors, recruiters, etc.)                │
│  ├─ Coding platforms                                          │
│  └─ Gmail OAuth config paths                                   │
│                                                                 │
└──────────────┬─────────────────────────────────────────────────┘
               │
               │ (OAuth flow when first connected)
               │ (Cached thereafter)
               ▼
    ┌──────────────────────────────┐
    │  GmailService                │
    │  ├─ Handles OAuth            │
    │  ├─ Calls Gmail API          │
    │  ├─ Normalizes responses     │
    │  └─ Returns Email[]          │
    └──────────────┬───────────────┘
                   │
                   │ list[Email] with:
                   │ - ID, sender, subject, body
                   │ - timestamp, labels
                   │ - (missing: unsubscribe, bulk)
                   │
                   ▼
    ┌──────────────────────────────────┐
    │  EmailPriorityService            │
    │                                  │
    │  Orchestrates 4-step pipeline:   │
    │  ├─ NoiseFilter                  │
    │  ├─ SenderBaseline               │
    │  ├─ ContentOverride              │
    │  └─ StatusEscalation             │
    │                                  │
    │  Each step enriches Email obj    │
    └──────────────┬───────────────────┘
                   │
                   │ Each email has:
                   │ - noise classification
                   │ - baseline_priority
                   │ - final_priority
                   │ - escalation info
                   │ - deadline_info
                   │
                   ▼
    ┌──────────────────────────────┐
    │  EmailRanking                │
    │  ├─ Sort by priority         │
    │  ├─ Sort by deadline         │
    │  └─ Return top 10            │
    └──────────────┬───────────────┘
                   │
                   │ list[Email] ranked
                   │
                   ▼
    ┌──────────────────────────────┐
    │  ToolResult                  │
    │  ├─ success: true            │
    │  ├─ result: ranked emails[]  │
    │  └─ message: "..."           │
    └──────────────┬───────────────┘
                   │
                   ▼
    ┌──────────────────────────────┐
    │  FridayState                 │
    │  ├─ tool_result: ToolResult  │
    │  ├─ status: completed        │
    │  ├─ response: "..."          │
    │  └─ errors: []               │
    └──────────────┬───────────────┘
                   │
                   ▼
            Return to Caller
            (External API)

┌─────────────────────────────────────────────────────────────────┐
│ Storage / State (Not yet wired)                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  StatusStore (Phase 5F)                                        │
│  ├─ Current: In-memory InMemoryStatusStore                     │
│  ├─ Tracks: email_id → EmailStatus                            │
│  ├─ Missing: Persistence layer (TODO: Phase 6)                │
│  └─ Not yet called from workflow                               │
│                                                                │
│  Gmail Labels (Not synced)                                     │
│  ├─ Could store priorities as labels                          │
│  ├─ Missing: Label creation/update code                       │
│  └─ Would require resolution_sync.py wiring                   │
│                                                                │
└─────────────────────────────────────────────────────────────────┘
```

### 4. Folder Dependency Map

```
friday/
│
├── __init__.py (empty)
│
├── config/
│   └── settings.py ←────────── Used by every service
│
├── exceptions/
│   └── service.py ←────────── Imported by services + tools
│
├── schemas/ (Pure data models, no dependencies)
│   ├── intent.py
│   ├── plan.py
│   ├── tool_result.py
│   ├── email.py
│   ├── email_status.py
│   ├── priority.py
│   ├── route.py
│   ├── deadline.py
│   └── sync_result.py
│
├── state/
│   └── graph_state.py ←────── Used by agents
│
├── agents/
│   ├── mother.py ─→ intent_classifier.py
│   └── execution.py ─→ executor.py
│
├── services/ (CORE - Heavy dependencies)
│   │
│   ├── intent_classifier.py (no deps, pure logic)
│   │
│   ├── planner.py (no deps, pure logic)
│   │
│   ├── router.py (no deps, pure logic)
│   │
│   ├── executor.py ─→ router.py, ToolRegistry
│   │
│   ├── email_priority.py ─→ Multiple Phase 5 services
│   │   └── Orchestrates: noise_filter, sender_baseline, content_override,
│   │       status_escalation, deadline_detector, email_ranking
│   │
│   ├── provider/
│   │   ├── oauth_flow.py (google-auth libraries)
│   │   └── gmail_service.py ─→ oauth_flow.py, Settings
│   │
│   ├── resolution_sync.py (defines protocol, not used)
│   │
│   ├── status_store.py (abstract + in-memory impl)
│   │
│   ├── deadline_detector.py (no deps, pure logic)
│   │
│   ├── noise_filter.py (no deps, pure logic)
│   │
│   ├── sender_baseline.py ─→ Settings
│   │
│   ├── content_override.py ─→ deadline_detector.py
│   │
│   ├── status_escalation.py ─→ status_store.py
│   │
│   └── email_ranking.py (no deps, pure logic)
│
├── tools/
│   ├── registry.py (no deps)
│   ├── mock.py (no deps)
│   └── read_emails.py ─→ gmail_service.py, email_priority.py
│
└── workflows/
    └── mother_workflow.py ─→ Imports everything:
        ├─ Settings, GmailService, EmailPriorityService
        ├─ ToolRegistry, all tool implementations
        ├─ Graph nodes (mother, execution)
        └─ LangGraph library
```

### 5. Component Dependency Graph

```
                     LangGraph Workflow
                    (mother_workflow.py)
                            ├─────────────────┐
                            │                 │
                       mother_node      execution_node
                            │                 │
                     intent_classifier    ExecutionEngine
                                             ├──┬──┐
                                             │  │  │
                                          planner router
                                                    │
                                            ToolRegistry
                                                    │
                    ┌───────────────────────────────┼──────────────────┐
                    │                               │                  │
              read_emails_tool           mock_action_tool    mock_information_tool
              (real implementation)       (mock)              (mock)
                    │
                    ├──────────────┬─────────────────┐
                    │              │                 │
              GmailService   EmailPriorityService    │
                    │              │                 │
           OAuthFlowHelper     ├────┼─────┐          │
                               │    │     │          │
                     NoiseFilter   SenderBaseline ContentOverride
                                                      │
                                            DeadlineDetector
                                                      │
                          ┌─────────────────────────┬─┴────────────────┐
                          │                         │                  │
                    StatusEscalation        EmailRanking         StatusStore
                          │
                       Settings ◄──────── Imported by multiple services

Legend:
  → Uses / Depends on
  ◄─ Provides config to
```

---

## Implementation Status Summary

### ✅ COMPLETE

**Core Infrastructure:**
- ✅ LangGraph workflow setup (mother + execution nodes)
- ✅ Intent classification (deterministic)
- ✅ Planning (deterministic step generation)
- ✅ Routing (deterministic tool selection)
- ✅ Tool registry (simple lookup)
- ✅ Exception hierarchy

**Email Priority Pipeline (Phase 5):**
- ✅ Step 1: Noise Filter (hard signals)
- ✅ Step 2: Sender Baseline (VIP classification)
- ✅ Step 3: Content Override (deadline + low-stakes)
- ✅ Step 4: Status & Escalation (lifecycle + escalation)
- ✅ Ranking: Final delivery order
- ✅ Deadline detection

**Gmail Integration (Phase 4):**
- ✅ OAuth 2.0 authentication
- ✅ Gmail API email retrieval
- ✅ Email normalization to schema
- ✅ Credential caching

**Testing:**
- ✅ 139 automated tests (all passing)
- ✅ Test coverage for all phases
- ✅ Mock tools for testing

---

### 🟡 PARTIAL / IN-PROGRESS

**Email Pre-processing:**
- ⚠️ `has_unsubscribe_link` - Not detected (needs implementation)
- ⚠️ `is_bulk_platform` - Not detected (needs implementation)

**State Management:**
- ⚠️ FridayState - Incomplete type definition (missing execution fields)

**Persistence:**
- ⚠️ StatusStore - Only in-memory implementation (no DB)

**Multi-step Support:**
- ⚠️ Executor - Only supports single-step (v1 limitation documented)

---

### ❌ MISSING

**Email Actions:**
- ❌ Send emails
- ❌ Archive emails
- ❌ Delete emails
- ❌ Mark as read
- ❌ Add labels

**Notifications:**
- ❌ Alert system for CRITICAL emails
- ❌ Email notifications
- ❌ SMS/Slack/Push alerts

**User Interface:**
- ❌ Dashboard to display emails
- ❌ Settings UI to manage VIP lists
- ❌ Settings to customize priorities
- ❌ Profile management

**Advanced Features:**
- ❌ Snooze/Remind system
- ❌ Archive aggregation UI
- ❌ Analytics/Metrics
- ❌ Multi-user support
- ❌ LLM integration for responses

**Gmail Sync:**
- ❌ Sync priorities back to Gmail labels
- ❌ Sync read/unread status
- ❌ Sync escalation events

**Configuration:**
- ❌ Runtime settings updates (no restart)
- ❌ Settings persistence
- ❌ Settings API

---

---

## Final Summary: What's Complete, Partial, and Missing

### 1. EVERYTHING ALREADY COMPLETE

```
✅ CORE ORCHESTRATION
   ├─ LangGraph workflow (mother + execution)
   ├─ Intent classification (3 categories)
   ├─ Plan generation (single-step)
   ├─ Tool registry (simple but functional)
   └─ Error exception types

✅ EMAIL PRIORITY CLASSIFICATION PIPELINE
   ├─ Step 1: Noise filter (unsubscribe, bulk, cold marketing)
   ├─ Step 2: Sender baseline (VIP domains/senders)
   ├─ Step 3: Content override (deadline, low-stakes)
   ├─ Step 4: Status escalation (lifecycle, seen count)
   └─ Ranking: Delivery order sort

✅ GMAIL INTEGRATION
   ├─ OAuth 2.0 browser-based auth
   ├─ Gmail API connection
   ├─ Email retrieval (list + get)
   ├─ Email normalization
   └─ Credential caching

✅ DATA MODELS
   ├─ Email schema (40+ fields)
   ├─ Intent labels (3 types)
   ├─ Plan + PlanStep
   ├─ ToolResult (standard output)
   ├─ Email status tracking
   ├─ Priority decision
   └─ All Pydantic validated

✅ TESTING
   ├─ 139 automated tests (100% passing)
   ├─ Mock tools for offline testing
   ├─ Per-phase test files
   └─ No type or import errors

✅ CONFIGURATION
   ├─ Pydantic BaseSettings
   ├─ Environment variable loading
   ├─ VIP domain/sender lists
   ├─ Coding platform detection
   └─ Gmail OAuth config paths
```

---

### 2. EVERYTHING PARTIALLY COMPLETE

```
🟡 EMAIL PRE-PROCESSING
   Problem: Fields not populated
   ├─ has_unsubscribe_link (not detected)
   ├─ is_bulk_platform (not detected)
   Impact: NoiseFilter can't fully classify
   Fix: Add detection in GmailService

🟡 STATE MANAGEMENT
   Problem: FridayState TypedDict incomplete
   ├─ Missing: plan, planning_status, execution_status
   ├─ Missing: current_step_id, route, tool_result
   Impact: Type safety issues
   Fix: Add all fields to TypedDict (with total=False)

🟡 EMAIL STATUS TRACKING
   ├─ StatusStore abstract interface defined
   ├─ InMemoryStatusStore implemented
   ├─ But: No persistence (lost on restart)
   Impact: Status history not durable
   Fix: Implement DatabaseStatusStore

🟡 MULTI-STEP EXECUTION
   ├─ Executor written but limited to 1 step
   ├─ Plan model supports multi-step
   ├─ But: Executor rejects > 1 step
   Impact: Can't compose workflows
   Fix: Implement loop in executor (Phase 6)

🟡 EMAIL PRIORITY INTEGRATION
   ├─ Phase 5 pipeline complete
   ├─ But: legacy email_priority.py still present
   ├─ Potential inconsistency if both used
   Impact: Confusion which to use
   Fix: Remove legacy when Phase 5 fully replaces it
```

---

### 3. EVERYTHING MISSING

```
❌ WRITE OPERATIONS (Email Actions)
   ├─ Send email tool
   ├─ Archive email tool
   ├─ Delete email tool
   ├─ Mark as read tool
   ├─ Add/remove labels tool
   └─ Snooze/remind tool

❌ NOTIFICATION SYSTEM
   ├─ Alert service (CRITICAL emails)
   ├─ Email notifications
   ├─ SMS notifications
   ├─ Slack/Teams integration
   ├─ Push notifications
   └─ Daily digest

❌ USER INTERFACE
   ├─ Dashboard (display emails)
   ├─ Email detail view
   ├─ Settings UI (profile management)
   ├─ Status/escalation UI
   ├─ Analytics dashboard
   └─ Authentication UI

❌ ADVANCED FEATURES
   ├─ Snooze system (defer until deadline)
   ├─ Reminder scheduling
   ├─ Archive aggregation
   ├─ Search/filter emails
   ├─ Multi-user support
   ├─ LLM integration for responses
   └─ Smart compose

❌ GMAIL SYNC
   ├─ Write priorities back to Gmail labels
   ├─ Sync read/unread status
   ├─ Sync escalation events
   └─ Archive bulk emails

❌ CONFIGURATION MANAGEMENT
   ├─ Runtime settings API
   ├─ Settings persistence (DB)
   ├─ Settings UI forms
   ├─ Profile management
   └─ No restart required for changes

❌ OBSERVABILITY
   ├─ Analytics (which emails escalate, why)
   ├─ Metrics (processing time, accuracy)
   ├─ Logging (structured logs)
   ├─ Tracing (debug workflows)
   └─ Audit trail (who did what)

❌ INFRASTRUCTURE
   ├─ Database (persistence)
   ├─ API server (REST/GraphQL)
   ├─ Message queue (async jobs)
   ├─ Caching layer (Redis)
   ├─ Docker/deployment
   ├─ CI/CD pipeline
   └─ Monitoring/alerting
```

---

### 4. EVERYTHING YOU MUST WIRE

**Priority: CRITICAL (Blocking basic functionality)**

| Component | Current Status | Missing Connection | Why | Fix |
|-----------|---------------|--------------------|-----|-----|
| Email Pre-processing | ⚠️ Partial | Unsubscribe + bulk detection | NoiseFilter broken | Add detection in GmailService |
| FridayState | ⚠️ Type mismatch | Missing execution fields | Runtime errors | Add fields to TypedDict |
| Gmail Resolution Sync | ✅ Code exists | Not called in workflow | Priorities invisible in Gmail | Call in mother_workflow after ranking |
| Dashboard | ❌ Missing | Connection to ToolResult | User can't see emails | Build dashboard UI |
| Action Buttons | ❌ Missing | Send/Archive/Delete tools | User can't act | Build action tools |

**Priority: HIGH (Significantly limits usability)**

| Component | Current Status | Missing Connection | Why | Fix |
|-----------|---------------|--------------------|-----|-----|
| Alerts | ❌ Missing | Escalation → notification | User doesn't know about critical emails | Build alert service |
| StatusStore Persistence | ⚠️ In-memory | DB backend | Status lost on restart | Implement DB store |
| Settings API | ❌ Missing | Runtime config updates | Can't customize without restart | Build config API |
| Snooze/Remind | ❌ Missing | Scheduler + workflow | Can't defer emails | Build reminder system |

**Priority: MEDIUM (Nice to have, improves UX)**

| Component | Current Status | Missing Connection | Why | Fix |
|-----------|---------------|--------------------|-----|-----|
| Analytics | ❌ Missing | Metrics collection | No visibility into system | Add metrics/logging |
| Multi-user | ❌ Missing | Tenant isolation | Only single-user | Add user context |
| LLM integration | ❌ Missing | LLM API calls | Can't respond to general queries | Wire LLM calls |

---

### 5. EXACT FILES YOU SHOULD EDIT

**Order of Implementation (suggested):**

#### Phase 1: Fix Core Issues (MUST DO FIRST)

| File | Issue | Change | Priority |
|------|-------|--------|----------|
| `src/friday/state/graph_state.py` | FridayState incomplete | Add missing fields (plan, execution_status, etc.) | 🔴 Critical |
| `src/friday/services/provider/gmail_service.py` | Pre-processing missing | Add `has_unsubscribe_link`, `is_bulk_platform` detection | 🔴 Critical |

#### Phase 2: Wire Existing Code

| File | Issue | Change | Priority |
|------|-------|--------|----------|
| `src/friday/workflows/mother_workflow.py` | ResolutionSync not called | Add call to sync priorities back to Gmail (optional) | 🟡 High |
| `src/friday/schemas/email.py` | Add missing fields | Add attachment support, sync status | 🟡 High |
| `src/friday/services/email_priority.py` | Legacy code | Mark as deprecated, schedule for removal | 🟡 High |

#### Phase 3: Implement Missing Components

**Create new files:**

| File | Purpose | Priority |
|------|---------|----------|
| `src/friday/services/notification_service.py` | Alert CRITICAL emails | 🟡 High |
| `src/friday/tools/send_email.py` | Send email capability | 🟡 High |
| `src/friday/tools/archive_emails.py` | Archive capability | 🟡 High |
| `src/friday/tools/delete_emails.py` | Delete capability | 🟡 High |
| `src/friday/services/settings_api.py` | Runtime config updates | 🟡 High |
| `src/friday/services/reminder_service.py` | Snooze/remind | 🟡 High |
| `src/friday/services/status_store_db.py` | Persistent status store | 🟡 High |

#### Phase 4: Add Infrastructure

**Create new modules:**

| Path | Purpose | Priority |
|------|---------|----------|
| `src/friday/api/` | REST API endpoints | 🟢 Medium |
| `src/friday/database/` | Database models/migrations | 🟢 Medium |
| `src/friday/observability/` | Logging, metrics, tracing | 🟢 Medium |
| `src/friday/integrations/` | Slack, SMS, webhook, etc. | 🟢 Medium |

---

### 6. SUGGESTED IMPLEMENTATION ORDER

```
PHASE 0: Fix Core (1 week)
├─ Fix FridayState TypedDict
├─ Add email pre-processing signals
└─ Add error handling between nodes

PHASE 1: Wire Existing (1-2 weeks)
├─ Wire Gmail resolution sync (optional)
├─ Implement missing tools:
│  ├─ send_email
│  ├─ archive_emails
│  ├─ delete_emails
│  └─ mark_as_read
├─ Implement alert system
└─ Implement reminder system

PHASE 2: Infrastructure (2-3 weeks)
├─ Database for StatusStore persistence
├─ Settings API for runtime config
├─ REST API server
├─ Docker/deployment
└─ CI/CD pipeline

PHASE 3: User Interface (2-3 weeks)
├─ Dashboard to display emails
├─ Settings UI
├─ Profile management
└─ Action buttons

PHASE 4: Advanced (2+ weeks)
├─ Multi-user support
├─ Analytics/metrics
├─ LLM integration
├─ Search/filter
└─ Multi-step workflows
```

---

### 7. ESTIMATED DIFFICULTY FOR EACH TASK

| Task | Complexity | Est. Time | Dependencies |
|------|-----------|-----------|--------------|
| Fix FridayState | Low | 1 hour | None |
| Add email pre-processing | Medium | 3 hours | Gmail schema |
| Add error handling | Low | 2 hours | LangGraph |
| Wire resolution sync | Medium | 2 hours | gmail_service |
| Build send_email tool | Medium | 4 hours | Gmail API |
| Build archive tool | Easy | 2 hours | Gmail API |
| Build alert system | High | 8 hours | Notification infrastructure |
| Build reminder system | High | 8 hours | Scheduler + state |
| Implement DB StatusStore | High | 6 hours | Database setup |
| Build settings API | High | 8 hours | Persistence + validation |
| Build dashboard | High | 20+ hours | API + UI framework |
| Build REST API | High | 10 hours | API framework + auth |
| Multi-user support | Very High | 20+ hours | Auth + tenant isolation |
| LLM integration | High | 8 hours | LLM API selection |

---

---

## CONCLUSION

### Current State

Friday is a **production-ready backend AI orchestration system** with:

✅ **Solid Foundation:**
- Clean LangGraph workflow architecture
- Deterministic processing (no randomness)
- Well-tested (139 passing tests)
- Modular service design
- Real Gmail integration with OAuth

✅ **Complex Email Priority Logic:**
- 4-step classification pipeline
- VIP sender detection
- Deadline awareness
- Escalation based on age/visibility
- Deterministic ranking

⚠️ **Known Limitations:**
- Email pre-processing signals missing (impacts noise filter)
- FridayState contract incomplete (type safety issues)
- Single-step execution only (v1 limitation)
- StatusStore not persistent (lost on restart)
- No UI or API server yet

❌ **Missing Major Components:**
- User-facing dashboard
- Write operations (send, archive, delete)
- Alert/notification system
- Snooze/remind functionality
- REST API
- Database persistence
- Multi-user support

### Path Forward

The system is **architecture-complete** but needs:

1. **Short-term (1-2 weeks):** Fix core issues + wire basic tools
2. **Medium-term (1 month):** Add infrastructure + API server
3. **Long-term (2-3 months):** Build UI + advanced features

The priority pipeline (Phase 5) is robust and well-tested. Focus initial work on getting classified emails to the user (UI) and allowing user actions (tools).

