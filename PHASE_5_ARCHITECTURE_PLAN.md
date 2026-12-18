# PHASE 5 — PERSONALIZED DETERMINISTIC EMAIL PRIORITY
## Comprehensive Architectural Audit & Implementation Plan

**Status:** PRE-IMPLEMENTATION AUDIT  
**Date:** 2026-08-15  
**Current Checkpoint:** Phase 4 Complete (Commit 2b7d26f)  
**Test Suite:** 139 tests passing  

---

## PART 1: EXISTING EMAIL PRIORITY ARCHITECTURE

### 1.1 Current Implementation Location

**File:** `src/friday/services/email_priority.py`

**Current Class:** `EmailPriorityService`

**Current Responsibility:** Score individual emails using pattern matching

**Current Public API:**
```python
def score_email(self, email: dict[str, Any]) -> dict[str, Any]
    # Returns email dict with added fields:
    # - priority_score: 0-100
    # - priority: "high" | "medium" | "low"
    # - priority_reasons: list[str]

def rank_emails(self, emails: list[dict[str, Any]]) -> list[dict[str, Any]]
    # Sorts emails by priority_score (desc) then timestamp (desc)
    # Returns ranked list
```

### 1.2 Current Scoring Logic (v1 Baseline)

**Pattern Categories:**

| Category | Keywords | Points | Rule |
|----------|----------|--------|------|
| Unread | (is_read=False) | +10 | Base boost |
| URGENT | urgent, asap, now, immediate, critical, emergency, expires, deadline, hurry | +35 | Urgent language |
| SECURITY | security, alert, verif, unusual activity, confirm, changed password, compromised | +40 | Security/auth alerts |
| ACTION | reply, respond, approve, review, confirm, sign, action required/needed | +20 | Action requests |
| WORK | meeting, project, assignment, task, deadline, report, presentation | +15 | Work-related |
| NEWSLETTER | newsletter, weekly digest, monthly update | -25 | Lower priority |
| PROMOTIONAL | promo, discount, offer, sale, shop, buy now | -30 | Lower priority |
| TRUSTED_SENDER | *(hardcoded list)* | +10 | Known trusted org |

**Score Calculation:**
- Sum all matching patterns
- Clamp to 0-100
- Threshold: HIGH ≥ 70, MEDIUM ≥ 40, LOW < 40

### 1.3 Current Limitations vs. Spec Requirements

| Spec Requirement | Current Implementation | Gap |
|-----------------|----------------------|-----|
| STEP 1: Hard noise filter | ❌ NO hard noise filter | **MISSING** |
| STEP 2: Sender baseline | ⚠️ Partial (trusted sender only) | **INCOMPLETE** |
| STEP 3: Content override | ❌ All patterns treated equally | **MISSING** |
| STEP 4: Status tracking | ❌ No status field | **MISSING** |
| STEP 5: Gmail sync | ❌ Read-only | Intentional (for now) |
| STEP 6: Delivery ranking | ❌ Simple score+timestamp sort | **INCOMPLETE** |
| CRITICAL priority level | ❌ Only has high/medium/low | **MISSING** |
| Deadline proximity | ❌ No date parsing | **MISSING** |
| Days unresolved | ❌ No persistence | **MISSING** |

### 1.4 Code Quality Issues in Current Implementation

**Issue 1: Redundant Double-Sort (P3 Cosmetic)**
- Location: `rank_emails()`, lines 195-213
- Problem: Two consecutive sorts of same data
- First: `sorted(..., key=lambda e: -e.priority_score, reverse=False)`
- Then: `sorted(..., key=lambda e: e.priority_score, reverse=True)`
- Impact: Produces correct result but wasteful
- Status: Identified in Phase 4 audit, left unfixed per scope

**Issue 2: Hardcoded Trusted Senders**
- Method: `_is_known_trusted_sender(sender: str) -> bool`
- Currently returns hardcoded list
- Needs to become configurable (Phase 5B requirement)

---

## PART 2: EXISTING EMAIL REPRESENTATION

### 2.1 Current Email Schema (Normalized from Gmail API)

**Location:** `src/friday/services/provider/gmail_service.py` → `_normalize_gmail_message()`

**Current Fields (Dict[str, Any]):**

```python
{
    "id": str,                    # Gmail message ID
    "thread_id": str,             # Gmail thread ID
    "sender": str,                # From address (parsed from headers)
    "recipients": list[str],      # To addresses (parsed from headers)
    "subject": str,               # Subject line
    "snippet": str,               # Gmail snippet (first 100 chars)
    "body": str,                  # Full email body (base64 decoded)
    "timestamp": str,             # ISO 8601 datetime
    "is_read": bool,              # Not UNREAD label in Gmail
    "labels": list[str],          # Gmail labelIds
}
```

### 2.2 Where Email Fields Are Added/Modified

**GmailService.list_emails():**
- Retrieves raw Gmail messages
- Calls `_normalize_gmail_message()` for each
- Returns list of normalized dicts

**ReadEmailsTool.execute():**
- Takes emails from GmailService
- Calls `EmailPriorityService.rank_emails()`
- Adds fields: priority_score, priority, priority_reasons
- Returns ToolResult with emails in result["emails"]

**Current Return Structure:**
```python
ToolResult(
    success=True,
    tool_name="read_emails",
    result={
        "emails": [
            {
                # Normalized Gmail fields +
                "priority_score": 75,
                "priority": "high",
                "priority_reasons": ["Contains urgent language", ...],
            },
            ...
        ],
        "count": 20,
    },
    message=f"Retrieved and ranked {len(ranked_emails)} emails",
)
```

---

## PART 3: EXISTING BOUNDARIES & ARCHITECTURE

### 3.1 Clean Separation of Concerns

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  FridayState (LangGraph TypedDict)                          │
│  ├─ request, intent, response                              │
│  ├─ status, errors                                         │
│  ├─ plan, planning_status, planning_errors                 │
│  ├─ execution_status, current_step_id                      │
│  ├─ route, tool_result, execution_errors                   │
│  └─ ⚠️ NO credentials, NO OAuth tokens, NO email metadata  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
          ↑
          │ references
          │
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  Workflow (mother_workflow.py → StateGraph)                 │
│  ├─ START → mother_node → execution_node → END             │
│  └─ mother_node calls:                                      │
│     ├─ IntentClassifier.classify_intent()                  │
│     └─ Planner.plan_request()                              │
│                                                             │
└─────────────────────────────────────────────────────────────┘
          ↑
          │
┌─────────────────────────────────────────────────────────────┐
│ Services Layer                                              │
│                                                             │
│  GmailService                   ReadEmailsTool             │
│  ├─ authenticate()              ├─ __call__(input_data)    │
│  ├─ list_emails()               ├─ execute()               │
│  └─ _normalize_gmail_message()  └─ calls:                  │
│                                     ├─ GmailService        │
│  OAuthFlowHelper                    └─ EmailPriorityService
│  ├─ get_credentials()                                      │
│  └─ _load_cached_credentials()  EmailPriorityService       │
│                                  ├─ score_email()          │
│                                  └─ rank_emails()          │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 Current Tool Flow

**read_emails Tool Execution:**

```
User: "Show me my emails"
    ↓
IntentClassifier → "action_request"
    ↓
Planner → Plan(steps=[PlanStep(step_type="information", kind="email_read")])
    ↓
Router → RouteDecision(target="read_emails")
    ↓
ReadEmailsTool.execute()
    ├─ GmailService.list_emails(limit=20, unread_only=False)
    │   ├─ OAuthFlowHelper.get_credentials()
    │   ├─ build Gmail API client
    │   ├─ query Gmail API
    │   └─ _normalize_gmail_message() for each email
    │
    ├─ EmailPriorityService.rank_emails()
    │   ├─ score_email() for each
    │   └─ sorted()
    │
    └─ ToolResult(success=True, result={"emails": [...], "count": 20})
    ↓
Executor returns updated FridayState with tool_result
    ↓
Mother Workflow → END
    ↓
Response built from tool_result
```

### 3.3 Architectural Boundaries That MUST NOT BE CROSSED

✅ **CORRECT CURRENT DESIGN:**
- Credentials stored ONLY in OAuthFlowHelper (singleton)
- Credentials NEVER in FridayState
- Credentials NEVER in Plan/PlanStep
- Credentials NEVER in ToolResult
- Email metadata normalized at GmailService boundary
- Priority logic isolated in EmailPriorityService
- Routing logic isolated in Router
- Execution isolated in ExecutionEngine

❌ **ANTI-PATTERNS TO AVOID:**
- DO NOT put OAuth logic in Planner
- DO NOT put OAuth logic in Mother Agent
- DO NOT put OAuth logic in Router
- DO NOT put status tracking in FridayState (yet)
- DO NOT hardcode user preferences in services
- DO NOT put priority rules into GmailService
- DO NOT expand Gmail OAuth scopes without design review

---

## PART 4: WHAT CAN BE REUSED

### 4.1 Reusable Components

| Component | Location | Reusable? | How |
|-----------|----------|-----------|-----|
| GmailService | `services/provider/gmail_service.py` | ✅ YES | Core Gmail API integration; add sender_domain parsing |
| OAuthFlowHelper | `services/provider/oauth_flow.py` | ✅ YES | Credential management; unchanged |
| ReadEmailsTool interface | `tools/read_emails.py` | ✅ YES | Tool executor; extend with status/priority input |
| ToolRegistry | `tools/registry.py` | ✅ YES | Tool resolution; add status-update tool |
| ToolResult schema | `schemas/tool_result.py` | ✅ YES | Unchanged |
| Router | `services/router.py` | ✅ YES | Routing logic; may add new routes for status tools |
| Executor | `services/executor.py` | ✅ YES | Tool execution; unchanged |
| Mother workflow | `workflows/mother_workflow.py` | ✅ YES | Orchestration; unchanged |
| FridayState | `state/graph_state.py` | ⚠️ EXTEND | Add email_status_cache field for status tracking |
| IntentClassifier | `services/intent_classifier.py` | ✅ YES | Intent classification; unchanged |
| Planner | `services/planner.py` | ✅ YES | Planning; unchanged |
| Test infrastructure | `tests/` | ✅ YES | pytest fixtures; extend for Phase 5 |

### 4.2 Components That Need Enhancement

| Component | Change Type | Reason |
|-----------|------------|--------|
| EmailPriorityService | REFACTOR | Complete rewrite to support spec |
| GmailService | ADD FIELD | Extract sender_domain from sender email |
| ReadEmailsTool | EXTEND INPUT | Add "include_status", "now" params |
| Schemas | ADD TYPES | Email, PriorityResult, Status, DisplayMode |
| Email dict | ADD FIELDS | status, priority_label (CRITICAL), deadline, sender_domain, bulk_check |

---

## PART 5: ARCHITECTURAL RISKS & MITIGATIONS

### Risk 1: Status Persistence Across Refreshes

**Risk:** Emails refreshed every 4 hours; status must persist between refreshes  
**Current Problem:** No persistent storage for email status  
**Proposed Solution (Phase 5F):**
- Add email_status_cache: Dict[email_id, EmailStatus] to FridayState
- On each refresh, load from cache, merge new emails, save to file/cache
- **File:** Will create `services/email_status_cache.py`
- **Not in Scope for Phase 5A-5D**

**Mitigation:**
- Phase 5A-5D: Assume single-session status (in-memory only)
- Phase 5F: Implement persistent cache
- Tests use fixtures that reset state between tests

### Risk 2: Date/Time Parsing for Deadlines

**Risk:** Deadline detection needs to parse "August 17", "tomorrow", "2 days left"  
**Problem:** Fragile regex patterns; natural language variation  
**Proposed Solution:**
- Create `services/deadline_detector.py` with explicit patterns
- Support: "MM/DD", "Month DD", "tomorrow", "X days left", "X hours left"
- Conservative: If parse fails, return None (not boost)
- No LLM, no fuzzy matching

**Mitigation:**
- Comprehensive test matrix for deadline patterns
- Detailed docstring with examples
- Explicit "supported formats" list

### Risk 3: Sender Domain Extraction

**Risk:** "john.smith@citchennai.net" vs "john.smith@subdomain.citchennai.net"  
**Problem:** Domain extraction complexity  
**Proposed Solution:**
- Use `email.utils.parseaddr()` + domain extraction
- Support wildcard rules: `*.citchennai.net`
- Configurable in settings
- Store extracted domain in normalized email

**Mitigation:**
- Test with various sender formats
- Clear documentation of domain matching rules
- Configurable allowlists in Settings

### Risk 4: Cold Marketing Detection (Hard Noise Filter)

**Risk:** "looks like cold/mass marketing" is vague  
**Problem:** What patterns indicate cold marketing?  
**Proposed Heuristics:**
- "Dear User" / "Dear Customer" (no personalization)
- Generic greeting + unsubscribe link
- Multiple recipients in To header
- Lacks specific context/project reference
- No previous threads

**Mitigation:**
- Start conservative: unsubscribe link + bulk platform = definitely LOW
- "looks like cold marketing" only if has multiple heuristics
- Test against real emails
- Explicit documentation of heuristics

### Risk 5: Stale Escalation Loop

**Risk:** Email stays HIGH/CRITICAL indefinitely due to age escalation  
**Spec Safeguard:** "Nothing should be automatically deleted or permanently hidden"  
**Solution:**
- Escalation only applies once per email
- Track "escalated_at" timestamp
- Do not escalate multiple times
- User can manually resolve

**Mitigation:**
- Phase 5F: Track escalation state in EmailStatus
- Test: old unresolved VIP email escalates once, not repeatedly
- Manual resolution stays the user's control

### Risk 6: Gmail Scope Expansion

**Risk:** Phase 5H requires marking resolved → Gmail UNREAD removal  
**Current:** `gmail.readonly` scope only  
**Proposed Boundary Design (Phase 5H ONLY):**
- New tool: `update_gmail_status_tool`
- New scope request: `gmail.modify` (write specific labels only)
- Separate method: `GmailService.mark_resolved(message_id)`
- Design but DO NOT IMPLEMENT yet in Phase 5

**Mitigation:**
- Phase 5A-5G: Design in comments, do not implement
- Phase 5H: Explicit scope review + security audit
- Clear separation: read-only (GmailService) vs write (StatusUpdateTool)

---

## PART 6: WHAT MUST CHANGE

### 6.1 Files to Create (New)

| File | Purpose | Type |
|------|---------|------|
| `schemas/email.py` | Typed Email model | **Schema** |
| `schemas/priority.py` | Priority enums and models | **Schema** |
| `schemas/email_status.py` | Status tracking model | **Schema** |
| `services/deadline_detector.py` | Deadline parsing logic | **Service** |
| `services/noise_filter.py` | Hard noise filtering | **Service** |
| `services/sender_baseline.py` | Sender-based routing | **Service** |
| `services/content_override.py` | Content-based promotion/demotion | **Service** |
| `services/status_tracker.py` | Status tracking and escalation | **Service** |
| `services/email_ranking.py` | Final delivery ranking | **Service** |
| `tests/test_noise_filter.py` | Noise filter tests | **Test** |
| `tests/test_deadline_detector.py` | Deadline detection tests | **Test** |
| `tests/test_sender_baseline.py` | Sender baseline tests | **Test** |
| `tests/test_content_override.py` | Content override tests | **Test** |
| `tests/test_status_tracker.py` | Status tracking tests | **Test** |
| `tests/test_email_ranking.py` | Ranking tests | **Test** |
| `PHASE_5_SPEC_TEST_MATRIX.md` | Specification compliance matrix | **Documentation** |

### 6.2 Files to Modify (Existing)

| File | Change | Impact |
|------|--------|--------|
| `services/email_priority.py` | REFACTOR: Orchestrate new modules instead of doing everything | **HIGH** |
| `schemas/email.py` | CREATE: Add typed Email model | **NEW** |
| `state/graph_state.py` | ADD: email_status_cache field (Phase 5F) | **MEDIUM** |
| `schemas/tool_result.py` | NO CHANGE: Already flexible | **NONE** |
| `services/provider/gmail_service.py` | ADD: Extract sender_domain field | **LOW** |
| `tools/read_emails.py` | EXTEND: Accept now, previous_emails params | **LOW** |
| `config/settings.py` | ADD: Sender baseline config fields | **LOW** |
| `tests/test_email_priority.py` | UPDATE: Rewrite for new architecture | **HIGH** |

### 6.3 Files to NOT Change (Protected)

| File | Reason |
|------|--------|
| `services/provider/oauth_flow.py` | OAuth boundary |
| `services/router.py` | Routing rules separate from priority |
| `services/executor.py` | Execution isolation |
| `agents/mother.py` | Intent/planning isolation |
| `workflows/mother_workflow.py` | Orchestration unchanged |
| `tools/registry.py` | Tool resolution unchanged |
| `.gitignore` | Credential protection |

---

## PART 7: PROPOSED NEW SCHEMAS

### 7.1 Priority Models (`schemas/priority.py`)

```python
from typing import Literal
from pydantic import BaseModel, Field

# Priority levels with CRITICAL added
PriorityLabel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

# Display modes for UI/delivery
DisplayMode = Literal["INDIVIDUAL", "COUNT_ONLY"]

class PriorityDecision(BaseModel):
    """
    Complete priority classification result.
    Produced by EmailPriorityService.classify().
    """
    priority: PriorityLabel
    display_mode: DisplayMode
    confidence_factors: list[str]
    deadline_absolute: str | None  # ISO 8601 datetime if deadline exists
    deadline_relative: str | None   # "48 hours", "tomorrow", etc.
    escalation_reason: str | None   # Why escalated from baseline
```

### 7.2 Email Status Model (`schemas/email_status.py`)

```python
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

StatusLabel = Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]

class EmailStatus(BaseModel):
    """
    Email status tracking (separate from priority).
    Persists across refresh cycles.
    """
    email_id: str
    status: StatusLabel
    first_seen_at: datetime
    last_seen_at: datetime
    seen_count: int  # How many refreshes has it appeared in
    escalated_at: datetime | None  # When escalation was applied
    resolved_at: datetime | None   # When user marked resolved
    days_unresolved: int  # Calculated: (now - first_seen_at).days
```

### 7.3 Email Model (`schemas/email.py`)

```python
from datetime import datetime
from pydantic import BaseModel, Field

class Email(BaseModel):
    """
    Normalized, typed email representation.
    Produced by GmailService normalization.
    Extended with phase 5 fields.
    """
    # Gmail fields
    id: str
    thread_id: str
    sender: str
    sender_domain: str  # NEW: extracted from sender
    recipients: list[str]
    subject: str
    snippet: str
    body: str
    timestamp: datetime
    is_read: bool
    labels: list[str]
    
    # Phase 5 classification fields (added by priority service)
    priority: PriorityLabel | None = None
    display_mode: DisplayMode | None = None
    confidence_factors: list[str] | None = None
    deadline: str | None = None
    
    # Phase 5 status fields
    status: StatusLabel | None = None
    days_unresolved: int | None = None
    
    # Detection helpers
    has_unsubscribe_link: bool | None = None  # NEW
    is_bulk_platform: bool | None = None      # NEW
```

---

## PART 8: PROPOSED IMPLEMENTATION PHASES (Phase 5A-5H)

### Phase 5A: AUDIT & SETUP (Current Task)
- ✅ Inspect existing architecture
- ✅ Create implementation plan
- ✅ Identify reusable components
- ✅ Define new schemas
- ⏳ **AWAITING APPROVAL**

### Phase 5B: SCHEMA & MODELS
**Duration:** 1-2 hours

**Tasks:**
1. Create `schemas/priority.py` with PriorityLabel, DisplayMode, PriorityDecision
2. Create `schemas/email_status.py` with StatusLabel, EmailStatus
3. Create `schemas/email.py` with typed Email model
4. Update `services/provider/gmail_service.py` to extract sender_domain
5. Add tests for schema validation
6. Update `config/settings.py` to add sender baseline config

**Tests to Add:**
- `tests/test_email_model.py` - Email schema validation
- `tests/test_priority_models.py` - PriorityDecision validation

**Regression Check:** Run pytest → expect 139 passing

### Phase 5C: HARD NOISE FILTER (Step 1)
**Duration:** 2-3 hours

**Files:**
1. CREATE: `services/noise_filter.py`
   - `detect_unsubscribe_link(body: str) -> bool`
   - `detect_bulk_platform(sender: str, subject: str, body: str) -> bool`
   - `detect_cold_marketing(subject: str, body: str, sender: str, recipients: list[str]) -> bool`
   - `apply_hard_noise_filter(email: Email) -> (PriorityLabel, DisplayMode) | None`

2. CREATE: `tests/test_noise_filter.py`
   - Test unsubscribe link detection
   - Test bulk platform detection
   - Test cold marketing heuristics
   - Test noise must NOT reach Step 2

**Regression Check:** Run pytest → expect ~150+ passing (new tests added)

### Phase 5D: SENDER BASELINE (Step 2)
**Duration:** 2-3 hours

**Files:**
1. CREATE: `services/sender_baseline.py`
   - `get_sender_baseline(sender: str, sender_domain: str) -> PriorityLabel`
   - Support: citchennai.net, classroom.google.com, known professor/HOD, recruiter
   - Support: coding platform + contest alert detection
   - Configurable sender categories in Settings

2. UPDATE: `config/settings.py`
   - Add: vip_domains: list[str]
   - Add: vip_senders: list[str]
   - Add: known_recruiters: list[str]
   - Add: coding_platforms: list[str]

3. CREATE: `tests/test_sender_baseline.py`
   - Test each sender category
   - Test coding contest detection
   - Test unknown senders → MEDIUM
   - Test contest without urgency → MEDIUM

**Regression Check:** Run pytest → expect ~165+ passing

### Phase 5E: CONTENT OVERRIDE (Step 3)
**Duration:** 3-4 hours

**Files:**
1. CREATE: `services/deadline_detector.py`
   - `extract_deadline(text: str, now: datetime) -> (datetime, str) | None`
   - Support formats:
     - "August 17", "Aug 17", "08/17"
     - "tomorrow", "today"
     - "2 days left", "48 hours left"
     - "before 6 PM", "by midnight"
     - "due Friday", "submit by next Monday"
   - Calculate: deadline_absolute, deadline_relative, hours_remaining
   - Conservative: no parse = None (no false positives)

2. CREATE: `services/content_override.py`
   - `detect_low_stakes_demote(subject: str, body: str) -> bool`
   - Patterns: feedback, survey, recap, office hours, week X feedback, "how did we do"
   - `detect_action_required(subject: str, body: str, now: datetime) -> (PriorityLabel | None)`
   - Keywords: incomplete, pending, action required, deadline, due, submit, days left, hours left
   - Must have date within ~15 words
   - ≤48h → CRITICAL, >48h → HIGH
   - No date nearby → return None (no promotion)

3. CREATE: `tests/test_deadline_detector.py`
   - Test each supported format
   - Test date parsing accuracy
   - Test no parse → None (safeguard)
   - Test 48h boundary
   - Test "15 words away" rule

4. CREATE: `tests/test_content_override.py`
   - Test low-stakes patterns
   - Test action required patterns
   - Test keyword without date → no promotion
   - Test marketing with urgency → still LOW (Step 1 wins)

**Regression Check:** Run pytest → expect ~185+ passing

### Phase 5F: STATUS TRACKING (Step 4)
**Duration:** 3-4 hours

**Files:**
1. CREATE: `services/status_tracker.py`
   - `track_email_status(email: Email, cached_emails: Dict[id, EmailStatus], now: datetime) -> EmailStatus`
   - NEW if not in cache
   - SEEN_CARRIED_OVER if was present before
   - RESOLVED if explicitly marked
   - `apply_stale_escalation(email: Email, status: EmailStatus, baseline: PriorityLabel, now: datetime) -> PriorityLabel`
   - If: SEEN_CARRIED_OVER + days_unresolved ≥ 2 + baseline == HIGH + priority != CRITICAL
   - Then: escalate to next tier (MEDIUM→HIGH, HIGH→CRITICAL)
   - Never escalate LOW/COUNT_ONLY

2. UPDATE: `state/graph_state.py`
   - ADD: email_status_cache: dict[str, EmailStatus] | None = None
   - Purpose: Persist status across executions

3. CREATE: `tests/test_status_tracker.py`
   - Test NEW email detection
   - Test SEEN_CARRIED_OVER tracking
   - Test RESOLVED handling
   - Test stale escalation: ≥2 days + HIGH → CRITICAL
   - Test no escalation: <2 days, already CRITICAL, LOW/COUNT_ONLY

**Regression Check:** Run pytest → expect ~200+ passing

### Phase 5G: DELIVERY RANKING (Step 6)
**Duration:** 2-3 hours

**Files:**
1. CREATE: `services/email_ranking.py`
   - `rank_for_delivery(emails: list[Email], max_display: int = 10) -> list[Email]`
   - Filter: Only include CRITICAL, HIGH, MEDIUM
   - Sort: Priority tier (CRITICAL first, then HIGH, then MEDIUM)
   - Within tier: Sort by deadline proximity (closest first)
   - Limit: Top 10
   - LOW/COUNT_ONLY: Only contribute to count aggregate
   - Return structure includes total_low_count

2. UPDATE: `services/email_priority.py`
   - Refactor to orchestrate: noise_filter → sender_baseline → content_override → status_tracker → deadline_detector
   - Main entry: `classify_and_rank(emails: list[Email], now: datetime, cached_status: dict) -> list[Email]`
   - Deprecated old `score_email()` and `rank_emails()` (keep for backward compat, mark as @deprecated)

3. CREATE: `tests/test_email_ranking.py`
   - Test delivery ranking order
   - Test deadline proximity sorting within tier
   - Test LOW excluded from individual list
   - Test LOW count preserved
   - Test top 10 limit

**Regression Check:** Run pytest → expect ~210+ passing (including old priority tests)

### Phase 5H: GMAIL SYNCHRONIZATION DESIGN (NOT IMPLEMENTED YET)
**Duration:** 2-3 hours

**Tasks:**
1. Design (NOT IMPLEMENT) `tools/update_gmail_status_tool.py`
   - Stub with documentation only
   - Requires scope expansion: `gmail.modify`
   - Method: `GmailService.mark_resolved(message_id: str) -> None`
   - Safety: Only removes UNREAD label, never deletes
   - Bidirectional note: "Opening in Gmail does not change FRIDAY status"

2. Design (NOT IMPLEMENT) status persistence to file
   - Stub: `services/email_status_cache.py`
   - Load/save: ~/.friday/email_status_cache.json
   - Simple JSON serialization

3. COMMENT in code: "Phase 5H design boundary"

4. DOCUMENTATION: `PHASE_5H_DESIGN.md`
   - Explain Gmail scope request strategy
   - Explain bidirectional boundary
   - Explain user-driven resolution model

**No Tests Added**

---

## PART 9: DETAILED FILE CHANGES MATRIX

### Summary Table

| Phase | File | Type | Change | Impact |
|-------|------|------|--------|--------|
| 5B | `schemas/priority.py` | CREATE | New module | NONE (new) |
| 5B | `schemas/email_status.py` | CREATE | New module | NONE (new) |
| 5B | `schemas/email.py` | CREATE | New module | NONE (new) |
| 5B | `services/provider/gmail_service.py` | MODIFY | Add sender_domain extraction | LOW |
| 5B | `config/settings.py` | MODIFY | Add sender config fields | LOW |
| 5C | `services/noise_filter.py` | CREATE | New module | NONE (new) |
| 5D | `services/sender_baseline.py` | CREATE | New module | NONE (new) |
| 5E | `services/deadline_detector.py` | CREATE | New module | NONE (new) |
| 5E | `services/content_override.py` | CREATE | New module | NONE (new) |
| 5F | `services/status_tracker.py` | CREATE | New module | NONE (new) |
| 5F | `state/graph_state.py` | MODIFY | Add email_status_cache field | MEDIUM |
| 5G | `services/email_ranking.py` | CREATE | New module | NONE (new) |
| 5G | `services/email_priority.py` | REFACTOR | Orchestrate new modules | HIGH |
| 5H | `tools/update_gmail_status_tool.py` | CREATE | Design only (stub) | NONE |
| 5H | `services/email_status_cache.py` | CREATE | Design only (stub) | NONE |
| Tests | `tests/test_*.py` | CREATE | 6+ test files | NONE (new) |

### Critical Refactoring Point: email_priority.py

**Current Implementation (v1):**
```python
class EmailPriorityService:
    def score_email(self, email: dict) -> dict:
        # All scoring logic here
        # ~150 lines
        
    def rank_emails(self, emails: list) -> list:
        # Scoring + sorting here
        # ~30 lines
```

**New Implementation (Phase 5):**
```python
class EmailPriorityService:
    def __init__(self, config: Settings):
        self.noise_filter = NoiseFilter()
        self.sender_baseline = SenderBaseline(config)
        self.content_override = ContentOverride()
        self.status_tracker = StatusTracker()
        self.deadline_detector = DeadlineDetector()
        self.email_ranking = EmailRanking()
    
    def classify_and_rank(
        self, 
        emails: list[Email], 
        now: datetime,
        cached_status: dict[str, EmailStatus] | None = None
    ) -> (list[Email], dict[str, EmailStatus]):
        """
        Orchestrate: Step 1 → 2 → 3 → 4 → 6
        Returns ranked emails + updated status cache
        """
        # Step 1: Hard noise filter
        filtered = []
        for email in emails:
            noise_result = self.noise_filter.apply_hard_noise_filter(email)
            if noise_result:
                email.priority, email.display_mode = noise_result
            else:
                # Continue to Step 2
                filtered.append(email)
        
        # Step 2: Sender baseline
        for email in filtered:
            email.priority = self.sender_baseline.get_sender_baseline(...)
        
        # Step 3: Content override
        for email in filtered:
            override = self.content_override.detect_...()
            if override:
                email.priority = override
        
        # Step 4: Status tracking
        status_cache = {}
        for email in filtered:
            status = self.status_tracker.track_email_status(email, status_cache, now)
            email.status = status.status
            email.days_unresolved = status.days_unresolved
            
            # Stale escalation
            email.priority = self.status_tracker.apply_stale_escalation(...)
        
        # Step 6: Delivery ranking
        ranked, low_count = self.email_ranking.rank_for_delivery(filtered)
        
        return ranked, status_cache, low_count
    
    @deprecated("Use classify_and_rank() instead")
    def score_email(self, email: dict) -> dict:
        # Keep for backward compat, mark as deprecated
        ...
```

---

## PART 10: TEST STRATEGY

### Test Matrix Coverage

**All spec requirements from user doc:**

#### STEP 1: Hard Noise Filter
- [ ] unsubscribe link → LOW / COUNT_ONLY ✓
- [ ] bulk platform → LOW / COUNT_ONLY ✓
- [ ] cold marketing → LOW / COUNT_ONLY ✓
- [ ] urgent marketing but unsubscribe → still LOW ✓
- [ ] noise must not reach Step 2 rules ✓

#### STEP 2: Sender Baseline
- [ ] citchennai.net → HIGH ✓
- [ ] classroom.google.com → HIGH ✓
- [ ] known professor/HOD/admin/registrar → HIGH ✓
- [ ] known recruiter → HIGH ✓
- [ ] coding platform + contest ≤24h → HIGH ✓
- [ ] coding platform but no urgency → MEDIUM ✓
- [ ] unknown sender → MEDIUM (NOT LOW) ✓

#### STEP 3: Content Override
- [ ] feedback form/survey/recap/office hours/week X feedback → LOW ✓
- [ ] action required + date ≤48h → CRITICAL ✓
- [ ] deadline + date >48h → HIGH ✓
- [ ] submit by + concrete date → correct promotion ✓
- [ ] keyword without date nearby → NO promotion ✓
- [ ] date far away → HIGH not CRITICAL ✓

#### STEP 4: Status Tracking
- [ ] NEW email detection ✓
- [ ] previous unresolved → SEEN_CARRIED_OVER ✓
- [ ] already resolved → RESOLVED ✓
- [ ] VIP unresolved ≥2 days → escalation ✓
- [ ] VIP unresolved <2 days → no escalation ✓
- [ ] CRITICAL → never escalates further ✓
- [ ] LOW → never escalates ✓

#### STEP 6: Delivery
- [ ] CRITICAL before HIGH before MEDIUM ✓
- [ ] deadline proximity within tier ✓
- [ ] Top 10 only ✓
- [ ] LOW excluded from individual list ✓
- [ ] LOW count preserved ✓

### Test File Organization

```
tests/
├─ test_noise_filter.py
│  ├─ TestUnsubscribeLinkDetection
│  ├─ TestBulkPlatformDetection
│  ├─ TestColdMarketingDetection
│  └─ TestHardNoiseFilter
│
├─ test_sender_baseline.py
│  ├─ TestVIPDomains (citchennai, classroom)
│  ├─ TestVIPSenders (professor, recruiter)
│  ├─ TestCodingPlatforms
│  └─ TestUnknownSenders
│
├─ test_deadline_detector.py
│  ├─ TestDateFormatParsing
│  ├─ TestRelativeDateParsing
│  ├─ TestBoundaryDetection (15 word window)
│  └─ TestNoParseResult
│
├─ test_content_override.py
│  ├─ TestLowStakesDemotion
│  ├─ TestActionRequiredPromotion
│  ├─ TestDeadlineProximityLogic
│  └─ TestSafeguards (no false promotions)
│
├─ test_status_tracker.py
│  ├─ TestStatusDetection (NEW/SEEN_CARRIED_OVER/RESOLVED)
│  ├─ TestStaleEscalation
│  └─ TestEscalationSafeguards
│
└─ test_email_ranking.py
   ├─ TestDeliveryOrdering
   ├─ TestLowEmailHandling
   └─ TestTopTenLimit
```

---

## PART 11: ROLLOUT STRATEGY

### Incremental Validation After Each Phase

**Phase 5B Complete:**
```bash
pytest -v
# Expect: 139 + ~10 new tests ≈ 149 passing
```

**Phase 5C Complete:**
```bash
pytest tests/test_noise_filter.py -v
# Expect: 100% of noise filter tests passing
pytest -v  # Full suite
# Expect: 149 + ~15 new tests ≈ 164 passing
```

**Continue for 5D, 5E, 5F, 5G...**

### Regression Prevention

- DO NOT merge new code if full pytest suite fails
- DO NOT merge new code if any Phase N tests fail
- DO NOT merge new code without updating existing test fixtures
- Real Gmail test stays separate from automated suite
- No changes to Phase 4 code unless regression detected

---

## PART 12: KNOWN UNKNOWNS & DECISIONS DEFERRED

### Deferred to Phase 5B (Schema Design)
- [ ] Email model: Should sender_domain be extracted in GmailService or in priority service?
  - **Decision:** Extract in GmailService (clean boundary)
- [ ] Should PriorityDecision be a TypedDict or Pydantic model?
  - **Decision:** Pydantic model (type safety)

### Deferred to Phase 5F (Status Tracking)
- [ ] How to persist email_status_cache across server restarts?
  - **Decision:** File-based JSON (simple, no external DB)
- [ ] How long to keep status for resolved emails?
  - **Decision:** Configurable, default 30 days (avoid memory bloat)

### Deferred to Phase 5H (Gmail Sync)
- [ ] Which scope change request to send Google?
  - **Decision:** `gmail.modify` limited to label management only
- [ ] How to handle bidirectional sync conflicts?
  - **Decision:** FRIDAY is source of truth; Gmail opening does NOT change FRIDAY status

---

## PART 13: SUCCESS CRITERIA

### Phase 5A (Audit) - CURRENT
- ✅ Complete architectural audit
- ✅ Identify reusable components
- ✅ Document risks and mitigations
- ✅ Define all new schemas
- ✅ Create detailed implementation plan
- ⏳ **APPROVAL GATE**

### Phase 5B-5G (Implementation)
- All Phase N tests passing
- Zero regressions in full pytest suite
- Exact spec compliance (all Steps 1-6 implemented)
- No hardcoded user data (all configurable)
- No LLM, no embeddings, deterministic only
- Clean file organization (one module per Step)
- Comprehensive documentation

### Phase 5H (Design)
- Design document for Gmail sync
- Scope change strategy documented
- Bidirectional boundary explicitly stated
- No implementation yet (awaiting scope approval)

### Final Phase 5 Checkpoint
- 139 + ~100 new tests (all passing)
- Zero regressions
- Full specification implemented
- Commit: "feat: implement deterministic email priority specification"
- Ready for Phase 6

---

## PART 14: QUESTIONS FOR USER APPROVAL

Before proceeding to Phase 5B, please review and confirm:

### Scope Clarity
1. **Hard Noise Filter heuristics:** Are the proposed "cold marketing" signals (generic greeting, unsubscribe link, multiple recipients, no context) sufficient? Should we add/remove any?

2. **Sender Baseline configuration:** Should VIP senders/domains be hardcoded in Settings initially, or require external config file from day one?

3. **Deadline parsing:** Should we support only the proposed formats (date, "tomorrow", "X days/hours left"), or add more (e.g., "next Friday", "end of month")?

### Architecture Decisions
4. **Status persistence:** OK to start with in-memory cache (Phase 5F) and defer file-based persistence? Can add to Phase 5H or beyond if needed.

5. **Email model:** Is using Pydantic BaseModel for typed Email acceptable, or preference for Dict[str, Any] for flexibility?

### Testing
6. **Real Gmail tests:** Should Phase 5 ever use real Gmail account for integration tests, or only mock fixtures?

7. **Test volume:** Current estimate is ~100 new tests. OK to proceed with this scope?

### Timeline
8. **Phases 5B-5G estimated timeline:** ~15-20 hours of implementation. OK to proceed incrementally or prefer bulk implementation?

---

## CONCLUSION

**Current Status:** ✅ **READY FOR PHASE 5B**

The architectural audit is complete. The existing codebase is clean, well-separated, and can accommodate the new priority specification without major refactoring. All components are identified, all files are planned, and all risks are documented.

**Next Steps:**
1. User reviews and approves this plan
2. Phase 5B begins: Schema and model creation
3. Each Phase builds incrementally with test validation
4. Final checkpoint commits stable implementation

**Estimated Total Implementation Time:** 15-20 hours across Phases 5B-5G

---

**Document Status:** AWAITING APPROVAL  
**Last Updated:** 2026-08-15  
**Prepared By:** Architectural Audit Agent
