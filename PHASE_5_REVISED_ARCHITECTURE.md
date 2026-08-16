# PHASE 5 — REVISED ARCHITECTURAL DESIGN
## Deterministic Email Priority with Persistent Status Boundary

**Status:** REVISED PLAN - AWAITING FINAL APPROVAL  
**Date:** 2026-08-15  
**Basis:** User's 13-Point Correction Memo  

---

## PART 1: REVISED MODULE STRUCTURE

### Conservative Module Count

Corrected from original ~10 new modules to **5 focused modules**:

```
services/
├─ email_priority.py        (REFACTOR - orchestrator)
├─ deadline_detector.py      (NEW - Step 3 deadline parsing)
├─ status_store.py           (NEW - Step 4 persistence boundary)
└─ email_ranking.py          (NEW - Step 6 final ordering)

schemas/
├─ priority.py               (NEW - Priority/Status/DisplayMode models)
├─ email.py                  (NEW - Typed Email with email_id)
└─ deadline.py               (NEW - DeadlineInfo, PriorityContext)

tools/
└─ (read_emails.py - modified to use new architecture)
```

**Total New Files:** 7 (down from 14)  
**Rationale:** Consolidate related logic, avoid artificial separation

---

## PART 2: REVISED DATA MODELS

### 2.1 Email Model (with stable identity)

**File:** `schemas/email.py`

```python
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class Email(BaseModel):
    """
    Normalized email representation.
    
    The email_id field MUST be a stable provider-specific identifier.
    Used to track email identity across refresh cycles.
    """
    
    # Provider identity (Gmail message ID)
    email_id: str = Field(
        ...,
        description="Stable email identifier from provider (Gmail message ID)"
    )
    thread_id: str
    
    # Sender information
    sender: str  # Full from header
    sender_domain: Optional[str] = None  # Extracted in normalization
    
    # Recipients
    recipients: list[str]
    
    # Content
    subject: str
    snippet: str
    body: str
    
    # Metadata
    timestamp: datetime
    is_read: bool
    labels: list[str]
    
    # Detection helpers (populated during normalization or early filtering)
    has_unsubscribe_link: Optional[bool] = None
    is_bulk_platform: Optional[bool] = None
    
    # Classification output (populated by priority service)
    baseline_priority: Optional[str] = None  # Sender baseline (before Step 3)
    final_priority: Optional[str] = None     # After all steps
    status: Optional[str] = None              # NEW/SEEN_CARRIED_OVER/RESOLVED
    display_mode: Optional[str] = None        # INDIVIDUAL/COUNT_ONLY
    confidence_factors: Optional[list[str]] = None
    deadline_info: Optional['DeadlineInfo'] = None
```

**Key Change:** Email_id is PRIMARY identifier for status tracking.

### 2.2 Priority Models

**File:** `schemas/priority.py`

```python
from typing import Literal

# Priority levels (CRITICAL added)
PriorityLabel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

# Status (separate from priority)
StatusLabel = Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]

# Display mode
DisplayMode = Literal["INDIVIDUAL", "COUNT_ONLY"]

# Baseline tracking
BaselineSourceType = Literal[
    "vip_domain",
    "vip_sender", 
    "recruiter",
    "coding_platform",
    "default"
]

class PriorityDecision(BaseModel):
    """
    Final priority classification.
    Preserves both baseline and final priority.
    """
    baseline_priority: PriorityLabel  # From Step 2
    final_priority: PriorityLabel      # After all steps
    baseline_source: BaselineSourceType
    display_mode: DisplayMode
    confidence_factors: list[str]  # Why this priority
    escalation_reason: Optional[str] = None  # If Step 4 escalated
```

**Key Change:** BOTH baseline_priority AND final_priority preserved for Step 4 logic.

### 2.3 Deadline Model

**File:** `schemas/deadline.py`

```python
from datetime import datetime
from typing import Optional, Literal

class DeadlineInfo(BaseModel):
    """
    Structured deadline detection result.
    Returned by deadline_detector, not directly promoting priority.
    """
    detected: bool  # Whether deadline was found
    deadline_at: Optional[datetime] = None  # Absolute deadline time
    keyword: Optional[str] = None  # Which keyword triggered detection
    distance_in_words: Optional[int] = None  # Words between keyword and date
    raw_text: Optional[str] = None  # Context snippet
    
class PriorityContext(BaseModel):
    """
    Classification context - passed to priority engine, not hardcoded.
    Enables deterministic testing with fixed time.
    """
    now: datetime
    timezone: str = "UTC"  # User's timezone
    
    # Cached information from previous refresh
    previous_email_ids: Optional[dict[str, 'EmailStatus']] = None
```

**Key Changes:**
- DeadlineInfo is structured output, not direct priority
- PriorityContext passed as argument, not extracted inside
- Enables deterministic testing with fixed now/timezone

### 2.4 Status Model

**File:** `schemas/email_status.py` (if needed separately)

```python
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel

class EmailStatus(BaseModel):
    """
    Email status tracking (separate axis from priority).
    Persisted by StatusStore.
    """
    email_id: str
    status: Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]
    first_seen_at: datetime  # Initial appearance timestamp
    last_seen_at: datetime   # Last refresh timestamp
    seen_count: int          # How many refreshes
    resolved_at: Optional[datetime] = None
    escalated_at: Optional[datetime] = None  # When Step 4 escalation applied
    baseline_priority_at_creation: str  # Locked baseline (for escalation rules)
```

**Key Change:** Baseline priority locked at creation for escalation eligibility.

---

## PART 3: STATUS PERSISTENCE BOUNDARY

### 3.1 StatusStore Abstract Interface

**File:** `services/status_store.py` (NEW)

```python
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
from schemas.email_status import EmailStatus

class StatusStore(ABC):
    """
    Abstract status persistence layer.
    
    The priority engine depends on this interface, not a concrete implementation.
    Allows switching between in-memory, file-based, or database storage later.
    
    This boundary is ARCHITECTURAL, not deferred to Phase 5H.
    """
    
    @abstractmethod
    def get(self, email_id: str) -> Optional[EmailStatus]:
        """
        Retrieve status for an email, or None if not tracked yet.
        """
        pass
    
    @abstractmethod
    def upsert(
        self,
        email_id: str,
        status: str,  # "NEW", "SEEN_CARRIED_OVER", "RESOLVED"
        first_seen_at: datetime,
        baseline_priority: str,  # Locked at creation
    ) -> EmailStatus:
        """
        Create or update email status.
        
        If email_id exists: update last_seen_at, increment seen_count, preserve first_seen_at
        If new: create with first_seen_at, status=NEW, seen_count=1
        
        Returns the updated/created EmailStatus.
        """
        pass
    
    @abstractmethod
    def mark_resolved(self, email_id: str, resolved_at: datetime) -> Optional[EmailStatus]:
        """
        Mark email as resolved by user.
        
        Returns the updated status, or None if not found.
        """
        pass
    
    @abstractmethod
    def get_all_statuses(self) -> dict[str, EmailStatus]:
        """
        Get all tracked statuses.
        Used for status cache operations.
        """
        pass
```

### 3.2 In-Memory Implementation (Phase 5B)

**File:** `services/status_store.py` (continue)

```python
class InMemoryStatusStore(StatusStore):
    """
    Simple in-memory status store for Phase 5B-5G.
    
    Sufficient for single-session classification.
    Status cache lost on server restart (acceptable for now).
    
    File-based or database persistence can be added later without
    changing the interface.
    """
    
    def __init__(self):
        self._cache: dict[str, EmailStatus] = {}
    
    def get(self, email_id: str) -> Optional[EmailStatus]:
        return self._cache.get(email_id)
    
    def upsert(
        self,
        email_id: str,
        status: str,
        first_seen_at: datetime,
        baseline_priority: str,
    ) -> EmailStatus:
        if email_id in self._cache:
            # Update existing
            existing = self._cache[email_id]
            existing.status = status
            existing.last_seen_at = datetime.now()
            existing.seen_count += 1
            return existing
        else:
            # Create new
            new_status = EmailStatus(
                email_id=email_id,
                status=status,
                first_seen_at=first_seen_at,
                last_seen_at=first_seen_at,
                seen_count=1,
                baseline_priority_at_creation=baseline_priority,
            )
            self._cache[email_id] = new_status
            return new_status
    
    def mark_resolved(self, email_id: str, resolved_at: datetime) -> Optional[EmailStatus]:
        if email_id in self._cache:
            self._cache[email_id].status = "RESOLVED"
            self._cache[email_id].resolved_at = resolved_at
            return self._cache[email_id]
        return None
    
    def get_all_statuses(self) -> dict[str, EmailStatus]:
        return dict(self._cache)
```

**Key Points:**
- Interface-driven (StatusStore ABC)
- In-memory implementation sufficient for Phase 5B-5G
- File-based/database can be added later without changing priority engine
- Boundary established NOW, not deferred

---

## PART 4: PRIORITY DECISION FLOW

### 4.1 Step-by-Step Processing

```
Input: emails: list[Email], context: PriorityContext, status_store: StatusStore

for each email:
    
    ═══════════════════════════════════════════
    STEP 1: HARD NOISE FILTER
    ═══════════════════════════════════════════
    
    if has_unsubscribe_link OR is_bulk_platform:
        → priority = LOW
        → display_mode = COUNT_ONLY
        → status_tracking (mark as NEW/SEEN_CARRIED_OVER)
        → CONTINUE TO NEXT EMAIL (SKIP Steps 2-4)
    
    if looks_like_cold_marketing:
        → Conservative: require MULTIPLE signals
        → DO NOT classify as noise based on generic greeting alone
        → Default: proceed to Step 2
    
    ═══════════════════════════════════════════
    STEP 2: SENDER BASELINE
    ═══════════════════════════════════════════
    
    baseline_priority = get_sender_baseline(email.sender_domain, email.sender)
    baseline_source = "vip_domain" | "vip_sender" | "recruiter" | "coding_platform" | "default"
    
    if sender_domain == "citchennai.net":
        baseline = HIGH, source = vip_domain
    elif sender_domain == "classroom.google.com":
        baseline = HIGH, source = vip_domain
    elif is_known_professor_or_hod(email.sender):
        baseline = HIGH, source = vip_sender
    elif is_known_recruiter(email.sender):
        baseline = HIGH, source = recruiter
    elif is_coding_platform(email.sender) AND is_contest_alert(email, context.now):
        baseline = HIGH, source = coding_platform
    elif is_coding_platform(email.sender):
        baseline = MEDIUM, source = coding_platform
    else:
        baseline = MEDIUM, source = default
    
    PRESERVE: baseline_priority (needed for Step 4)
    
    ═══════════════════════════════════════════
    STEP 3: CONTENT OVERRIDE
    ═══════════════════════════════════════════
    
    3A - LOW-STAKES DEMOTION:
    
    if subject_or_body matches (feedback, survey, recap, office hours, week X, "how did we do"):
        → priority = LOW
        → display_mode = COUNT_ONLY
        → CONTINUE TO NEXT EMAIL (SKIP Step 4)
    
    3B - ACTION REQUIRED PROMOTION:
    
    deadline_info = deadline_detector.detect(email.subject, email.body, context)
    
    if deadline_info.detected:
        hours_until_deadline = (deadline_info.deadline_at - context.now).total_seconds() / 3600
        
        if hours_until_deadline <= 48:
            priority = CRITICAL
        else:
            priority = HIGH
    else:
        # No promotion without deadline
        priority = baseline_priority
    
    ═══════════════════════════════════════════
    STEP 4: STATUS & STALE ESCALATION
    ═══════════════════════════════════════════
    
    status = status_store.upsert(
        email_id=email.email_id,
        status="NEW" | "SEEN_CARRIED_OVER" | "RESOLVED",
        first_seen_at=?,
        baseline_priority=baseline_priority,
    )
    
    email.status = status.status
    days_unresolved = (context.now - status.first_seen_at).days
    
    # Stale escalation (ONLY if baseline was HIGH and days >= 2)
    if (status.status == "SEEN_CARRIED_OVER" 
        AND days_unresolved >= 2 
        AND baseline_priority == "HIGH"  # CRITICAL: baseline, not final
        AND priority != "CRITICAL"):  # Don't escalate CRITICAL further
        
        if priority == "MEDIUM":
            priority = "HIGH"
        elif priority == "HIGH":
            priority = "CRITICAL"
        # else: LOW/COUNT_ONLY never escalate
        
        email.escalation_reason = f"Stale {baseline_priority} email ({days_unresolved} days)"
    
    ═══════════════════════════════════════════
    FINAL PRIORITY DECISION
    ═══════════════════════════════════════════
    
    email.final_priority = priority
    email.baseline_priority = baseline_priority
    email.display_mode = display_mode or ("INDIVIDUAL" if priority != "LOW" else "COUNT_ONLY")
    email.status = status.status
    
    if deadline_info:
        email.deadline_info = deadline_info
```

**Critical Flows:**
- Step 1 STOPS LOW emails (no Steps 2-4)
- Step 3 demotion STOPS LOW emails (no Step 4)
- Step 4 escalation ONLY if baseline_priority was HIGH
- LOW never escalates

---

## PART 5: DEADLINE DETECTOR INTERFACE

### 5.1 DeadlineDetector Service

**File:** `services/deadline_detector.py` (NEW)

```python
from datetime import datetime
from typing import Optional
from schemas.deadline import DeadlineInfo, PriorityContext

class DeadlineDetector:
    """
    Deterministic deadline extraction from email text.
    
    Returns structured DeadlineInfo, does NOT assign priority directly.
    
    Rules:
    - Strong urgency keyword MUST be present (incomplete, pending, action required, deadline, due, submit, days left, hours left)
    - Specific date/time MUST be present within ~15 words
    - Conservative: if no date nearby, return detected=False
    
    Does NOT parse:
    - Relative dates beyond tomorrow/today
    - Fuzzy timeframes ("soon", "asap")
    """
    
    def detect(
        self,
        subject: str,
        body: str,
        context: PriorityContext,
    ) -> Optional[DeadlineInfo]:
        """
        Detect deadline in email.
        
        Returns DeadlineInfo or None if no deadline detected.
        """
        combined_text = f"{subject} {body}".lower()
        
        # Strong urgency keywords
        keywords = [
            "incomplete",
            "pending submission",
            "action required",
            "deadline",
            "due",
            "last date",
            "submit by",
            "days left",
            "hours left",
        ]
        
        for keyword in keywords:
            if keyword in combined_text:
                # Find keyword position
                keyword_pos = combined_text.find(keyword)
                
                # Extract window: ~15 words around keyword
                start = max(0, keyword_pos - 100)  # ~15 words
                end = min(len(combined_text), keyword_pos + len(keyword) + 100)
                window = combined_text[start:end]
                
                # Try to parse date/time in window
                deadline_at = self._parse_deadline(window, context.now)
                
                if deadline_at:
                    words_between = len(window.split()) // 2  # Rough estimate
                    return DeadlineInfo(
                        detected=True,
                        deadline_at=deadline_at,
                        keyword=keyword,
                        distance_in_words=words_between,
                        raw_text=window,
                    )
        
        return DeadlineInfo(detected=False)
    
    def _parse_deadline(self, text: str, now: datetime) -> Optional[datetime]:
        """
        Parse common deadline formats.
        
        Supported:
        - "August 17", "Aug 17", "08/17"
        - "tomorrow", "today"
        - "2 days left", "48 hours left"
        - "before 6 PM", "by midnight"
        - "due Friday"
        
        Returns datetime or None if no match.
        """
        # Implementation uses regex patterns for each format
        # Conservative: no parse = None (no false positives)
        
        # Example patterns (pseudocode):
        
        # Pattern: "August 17"
        if match := re.search(r'(january|february|...|december)\s+(\d{1,2})', text, re.IGNORECASE):
            month_name, day = match.groups()
            # Convert to datetime
            
        # Pattern: "tomorrow"
        if "tomorrow" in text:
            return now + timedelta(days=1)
        
        # Pattern: "2 days left"
        if match := re.search(r'(\d+)\s+(days?|hours?) left', text):
            count, unit = match.groups()
            if "day" in unit:
                return now + timedelta(days=int(count))
            elif "hour" in unit:
                return now + timedelta(hours=int(count))
        
        # ... more patterns ...
        
        return None
```

**Key Points:**
- Structured output (DeadlineInfo), not direct priority
- Conservative: keyword + date must be close, or no detection
- Keyword alone is NOT sufficient (safeguard against false positives)
- Timezone-aware via PriorityContext

---

## PART 6: EMAIL IDENTITY STRATEGY

### 6.1 Stable Identifier Pattern

```
GmailService.list_emails()
    ↓
    Returns: list[dict] (raw Gmail normalized)
    Contains: "id" = Gmail message ID
    
EmailNormalizer (or in ReadEmailsTool)
    ↓
    Input: raw Gmail dict
    Output: Email(email_id=id, sender_domain=extracted, ...)
    
ReadEmailsTool.execute()
    ↓
    Input: list[Email]
    Calls: email_priority_service.classify_and_rank(
        emails,
        context=PriorityContext(now=..., timezone=...),
        status_store=status_store,
    )
    ↓
    Returns: (ranked_emails, status_cache_updated)
```

### 6.2 Refresh Cycle Example

**Refresh 1 (Time=T1):**
```
Gmail API returns 20 emails
  ├─ id=abc123, subject="Action Required", ...
  ├─ id=def456, subject="Newsletter", ...
  └─ ...

After normalization and classification:
  email_id=abc123 → email_priority.classify() → status_store.upsert(..., status="NEW")
  email_id=def456 → email_priority.classify() → status_store.upsert(..., status="NEW")
  
Status cache now:
  {
    "abc123": EmailStatus(status="NEW", first_seen_at=T1, seen_count=1),
    "def456": EmailStatus(status="NEW", first_seen_at=T1, seen_count=1),
  }
```

**Refresh 2 (Time=T2, 4 hours later):**
```
Gmail API returns 21 emails (abc123 still present, def456 gone, new email ghi789)
  ├─ id=abc123, subject="Action Required", ...  (still here)
  ├─ id=ghi789, subject="Meeting", ...  (new)
  └─ ...

After normalization and classification:
  email_id=abc123 → status_store.upsert(..., status="SEEN_CARRIED_OVER")
    → status cache: status="SEEN_CARRIED_OVER", last_seen_at=T2, seen_count=2
  
  email_id=ghi789 → status_store.upsert(..., status="NEW")
    → status cache: status="NEW", first_seen_at=T2, seen_count=1
  
  (def456 remains in status cache with seen_count=1, not refreshed)
```

**Key Point:** email_id (Gmail message ID) is stable across refreshes. StatusStore tracks it.

---

## PART 7: TEST ARCHITECTURE

### 7.1 Test Coverage (Behavioral, Not Metric-Driven)

**Do NOT target "100 tests" — target complete spec coverage.**

Each rule must have:
- ✅ Positive case
- ✅ Negative case
- ✅ Boundary case
- ✅ Precedence case

### 7.2 Test Matrix (Organized by Specification)

**STEP 1: HARD NOISE FILTER**

```python
test_noise_filter_unsubscribe_link_marketing()
    # Email with unsubscribe link → LOW / COUNT_ONLY
    # Example: promotional email with unsubscribe footer

test_noise_filter_bulk_platform()
    # Email from bulk platform (Mailchimp, etc) → LOW / COUNT_ONLY

test_noise_filter_urgent_marketing_still_low()
    # Urgent language + unsubscribe link → still LOW
    # Step 1 overrides urgency

test_noise_filter_cold_marketing_conservative()
    # Generic greeting alone → NOT automatically LOW
    # Only with multiple signals

test_noise_filter_does_not_reach_step_2()
    # Noise emails skip sender baseline, status tracking, etc.
```

**STEP 2: SENDER BASELINE**

```python
test_sender_baseline_citchennai_vip_domain()
    # sender_domain = "citchennai.net" → HIGH

test_sender_baseline_classroom_vip_domain()
    # sender_domain = "classroom.google.com" → HIGH

test_sender_baseline_known_professor()
    # sender in vip_senders list → HIGH

test_sender_baseline_known_recruiter()
    # sender in recruiter list → HIGH

test_sender_baseline_coding_platform_contest_24h()
    # Coding platform + contest alert within 24h → HIGH
    
test_sender_baseline_coding_platform_no_urgency()
    # Coding platform but no contest → MEDIUM

test_sender_baseline_unknown_sender()
    # Unknown sender, no special criteria → MEDIUM (NOT LOW)
```

**STEP 3: CONTENT OVERRIDE**

```python
test_content_override_feedback_form_low_stakes()
    # Subject contains "feedback form" → LOW (demotion)

test_content_override_survey_low_stakes()
    # Body contains "survey" → LOW (demotion)

test_content_override_office_hours_low_stakes()
    # Subject contains "office hours notes" → LOW (demotion)

test_content_override_vip_with_feedback_form()
    # VIP sender + "feedback form" → LOW
    # Step 3 demotion beats Step 2 baseline

test_content_override_action_required_date_48h()
    # "Action required" + "August 17" (within 48h) → CRITICAL
    
test_content_override_action_required_date_over_48h()
    # "Deadline" + "September 1" (>48h) → HIGH

test_content_override_action_required_no_date()
    # "Action required" but no date nearby → NO PROMOTION
    # Returns baseline_priority

test_content_override_keyword_15_words_away()
    # Deadline keyword + date far apart → safeguard against false positives
```

**STEP 4: STATUS & STALE ESCALATION**

```python
test_status_new_email()
    # Email not in status store → NEW

test_status_seen_carried_over()
    # Email in status store, not resolved → SEEN_CARRIED_OVER

test_status_resolved_email()
    # Email marked resolved → RESOLVED (not escalated)

test_stale_escalation_vip_high_baseline_2_days()
    # VIP (baseline=HIGH) + unresolved 2 days + priority=MEDIUM → escalate to HIGH
    
test_stale_escalation_vip_high_baseline_critical()
    # VIP + unresolved + priority=CRITICAL → NO FURTHER ESCALATION

test_stale_escalation_non_vip()
    # Non-VIP (baseline=MEDIUM) + unresolved 2 days → NO escalation
    
test_stale_escalation_low_never_escalates()
    # LOW / COUNT_ONLY + unresolved 10 days → remains LOW

test_stale_escalation_only_once()
    # Email escalated in refresh 1 → don't escalate again in refresh 2
    # (Tracked via escalated_at timestamp)
```

**PRECEDENCE & INTERACTION TESTS**

```python
test_precedence_urgent_marketing_is_noise()
    # Urgent language + unsubscribe → LOW (not CRITICAL)
    # Step 1 wins

test_precedence_vip_with_deadline_and_feedback()
    # VIP + deadline ≤48h + "feedback form" → ?
    # Expected: LOW (Step 3 demotion wins)
    
test_precedence_vip_unresolved_2d_with_feedback()
    # VIP + feedback form (→LOW) + unresolved 2d → remains LOW
    # (Step 4 escalation doesn't apply to LOW)

test_precedence_unknown_sender_with_deadline()
    # Unknown + deadline ≤48h → CRITICAL (deadline promotes)
    # baseline=MEDIUM, but deadline overrides
```

**DELIVERY & RANKING TESTS**

```python
test_delivery_critical_before_high()
    # 2 CRITICAL, 3 HIGH, 4 MEDIUM → CRITICAL first

test_delivery_within_tier_deadline_proximity()
    # 2 HIGH emails: one deadline tomorrow, one deadline next week
    # Expected: closer deadline first

test_delivery_top_10_limit()
    # 20 emails in result → return only top 10

test_delivery_low_excluded_from_individual()
    # LOW / COUNT_ONLY emails excluded from individual list
    # But counted in aggregate

test_delivery_status_not_priority()
    # NEW/SEEN_CARRIED_OVER/RESOLVED do not affect ranking
    # (Only priority and deadline affect ordering)
```

### 7.3 Test File Organization

```
tests/
├─ test_email_priority_integration.py
│  ├─ TestStepOne (noise filtering)
│  ├─ TestStepTwo (sender baseline)
│  ├─ TestStepThree (content override + deadline)
│  ├─ TestStepFour (status & escalation)
│  ├─ TestDeliveryRanking
│  └─ TestPrecedence (interaction of rules)
│
├─ test_deadline_detector.py
│  ├─ TestDateFormatParsing
│  ├─ TestRelativeDateParsing
│  ├─ TestKeywordBoundary (15 word window)
│  └─ TestNoFalsePositives
│
├─ test_status_store.py
│  ├─ TestInMemoryStatusStore
│  ├─ TestStatusTransitions
│  └─ TestConcurrency (if needed)
│
└─ test_email_normalization.py
   ├─ TestEmailIdStability
   ├─ TestSenderDomainExtraction
   └─ TestUnsubscribeLinkDetection
```

**Estimated Test Count:** 40-50 tests (focused on behavior, not metric)

---

## PART 8: EXACT FILES TO CREATE/MODIFY

### 8.1 New Files to Create

| File | Purpose | Scope |
|------|---------|-------|
| `schemas/priority.py` | Priority/Status/DisplayMode enums + PriorityDecision | 50 lines |
| `schemas/email.py` | Typed Email model with email_id | 70 lines |
| `schemas/deadline.py` | DeadlineInfo, PriorityContext models | 50 lines |
| `schemas/email_status.py` | EmailStatus model | 40 lines |
| `services/status_store.py` | StatusStore ABC + InMemoryStatusStore impl | 150 lines |
| `services/deadline_detector.py` | DeadlineDetector with pattern matching | 200 lines |
| `services/email_ranking.py` | Final delivery ranking | 100 lines |
| `tests/test_email_priority_integration.py` | 35-40 comprehensive tests | 500 lines |
| `tests/test_deadline_detector.py` | Deadline parsing tests | 300 lines |
| `tests/test_status_store.py` | Status store tests | 150 lines |

**Total New Code:** ~1,500 lines (services + schemas + tests)

### 8.2 Files to Modify

| File | Change | Impact |
|------|--------|--------|
| `services/email_priority.py` | REFACTOR to orchestrate Steps 1-4, delegate to modules | HIGH |
| `services/provider/gmail_service.py` | ADD sender_domain extraction in Email normalization | LOW |
| `tools/read_emails.py` | UPDATE to use new Email model + PriorityContext | MEDIUM |
| `config/settings.py` | ADD vip_domains, vip_senders, recruiter configs | LOW |
| `state/graph_state.py` | ADD status_store field (for persistent access) | LOW |

### 8.3 Files NOT to Modify (Protected)

- `services/provider/oauth_flow.py` (OAuth boundary)
- `services/router.py` (Routing rules)
- `services/executor.py` (Execution isolation)
- `services/intent_classifier.py` (Intent classification)
- `services/planner.py` (Planning logic)
- `agents/mother.py` (Mother workflow)
- `workflows/mother_workflow.py` (Orchestration)
- `tools/registry.py` (Tool resolution)

---

## PART 9: CRITICAL CLARIFICATIONS

### Ambiguity 1: Where does sender_domain extraction happen?

**CORRECTED ANSWER:**

NOT in GmailService.list_emails() (provider-specific boundary).

**Option A:** In ReadEmailsTool or Email normalization layer
```python
# ReadEmailsTool.execute()
emails = self.gmail_service.list_emails(...)  # Raw normalized
emails = [self._normalize_email(e) for e in emails]  # Add sender_domain
```

**Option B:** Separate EmailNormalizer service
```python
# ReadEmailsTool.execute()
emails = self.gmail_service.list_emails(...)
normalizer = EmailNormalizer()
emails = [normalizer.normalize(e) for e in emails]  # Add sender_domain
```

**Recommendation:** Option A is simpler. Add helper in ReadEmailsTool:
```python
def _extract_sender_domain(self, email_dict: dict) -> str:
    # Parse "name <email@domain.com>" → "domain.com"
    pass
```

### Ambiguity 2: How does PriorityContext.previous_email_ids get populated?

**CORRECTED ANSWER:**

ReadEmailsTool passes status_store state:

```python
# ReadEmailsTool.execute()
status_cache = status_store.get_all_statuses()
context = PriorityContext(
    now=datetime.now(timezone.utc),
    timezone="UTC",
    previous_email_ids=status_cache,  # Populated here
)

classified_emails = self.priority_service.classify_and_rank(
    emails,
    context,
    status_store,
)
```

### Ambiguity 3: How does status_store get into priority engine?

**CORRECTED ANSWER:**

ReadEmailsTool passes it as parameter:

```python
# ReadEmailsTool.__init__()
def __init__(self, gmail_service, priority_service, status_store):
    self.gmail_service = gmail_service
    self.priority_service = priority_service
    self.status_store = status_store

# ReadEmailsTool.execute()
classified_emails, updated_cache = self.priority_service.classify_and_rank(
    emails,
    context=context,
    status_store=self.status_store,
)
```

### Ambiguity 4: Should PriorityContext be passed per-email or per-batch?

**CORRECTED ANSWER:**

Per-batch (one context for entire batch).

```python
context = PriorityContext(now=datetime.now(timezone.utc), timezone="UTC")

for email in emails:
    # All emails use same context.now
    # Ensures deterministic relative deadlines
    result = self.priority_engine.classify(email, context, status_store)
```

### Ambiguity 5: What happens to emails that are resolved by user?

**CORRECTED ANSWER:**

Not handled yet (Part of Phase 5H design).

For now:
- status_store.mark_resolved() is implemented (abstract interface)
- But NO tool calls it yet
- No Gmail mutation (read-only still)
- User would need separate UI to resolve (not implemented)

This is explicitly DEFERRED to Phase 5H Gmail sync design.

---

## PART 10: IMPLEMENTATION ORDER (UNCHANGED)

### Phase 5B: Models & Persistence Boundary (2-3 hours)
1. Create schemas: priority.py, email.py, deadline.py, email_status.py
2. Create services: status_store.py (abstract + in-memory)
3. Add configuration: settings.py (vip_domains, vip_senders, etc.)
4. Update: services/provider/gmail_service.py (sender_domain extraction)
5. Tests: test_email_normalization.py, test_status_store.py

**Checkpoint:**
- No priority logic yet, just models + persistence
- Confirm schemas are valid
- Confirm status store interface works
- Run pytest: expect 140-145 tests passing

### Phase 5C: Step 1 (Hard Noise Filter) (2-3 hours)
1. Add to email_priority.py: step_one_hard_noise_filter()
2. Implement: unsubscribe detection, bulk platform detection, cold marketing heuristics
3. Tests: test_email_priority_integration.py (TestStepOne)

**Checkpoint:**
- Verify noise filter catches unsubscribe + bulk
- Verify conservative on cold marketing
- Verify noise emails skip to end

### Phase 5D: Step 2 (Sender Baseline) (2-3 hours)
1. Add to email_priority.py: step_two_sender_baseline()
2. Implement: VIP domains, VIP senders, recruiters, coding platforms
3. Use config from settings.py
4. Tests: test_email_priority_integration.py (TestStepTwo)

**Checkpoint:**
- Verify citchennai/classroom → HIGH
- Verify unknown → MEDIUM
- Verify coding platform detection

### Phase 5E: Step 3 (Content Override + Deadlines) (3-4 hours)
1. Create services/deadline_detector.py (standalone)
2. Add to email_priority.py: step_three_content_override()
3. Implement: low-stakes demotion, action-required promotion, deadline calling
4. Tests: test_email_priority_integration.py (TestStepThree), test_deadline_detector.py

**Checkpoint:**
- Verify feedback form → LOW
- Verify keyword + date → correct promotion
- Verify keyword without date → no promotion

### Phase 5F: Step 4 (Status & Escalation) (2-3 hours)
1. Add to email_priority.py: step_four_status_and_escalation()
2. Call status_store.upsert(), handle transitions
3. Implement stale escalation logic (baseline_priority check)
4. Tests: test_email_priority_integration.py (TestStepFour), test_status_store.py

**Checkpoint:**
- Verify NEW detection
- Verify SEEN_CARRIED_OVER tracking
- Verify stale escalation only for HIGH baseline
- Verify LOW never escalates

### Phase 5G: Final Ranking & Delivery (2-3 hours)
1. Create services/email_ranking.py
2. Add to email_priority.py: orchestrate Steps 1-4 + final ranking
3. Implement: CRITICAL→HIGH→MEDIUM ordering, deadline proximity, top-10 limit
4. Deprecate old score_email(), keep for backward compat
5. Tests: test_email_priority_integration.py (TestDeliveryRanking)

**Checkpoint:**
- Verify ranking order
- Verify LOW excluded from individual list
- Verify delivery size limits

### Phase 5H: Gmail Sync Design (Design only, no implementation)
1. Document (in comments): status_store.mark_resolved() flow
2. Document: OAuth scope change strategy
3. Document: bidirectional boundary ("Gmail opening ≠ JARVIS resolve")
4. NO IMPLEMENTATION: No tool changes, no scope requests, no Gmail mutations

**Checkpoint:**
- Design document complete
- Scope change strategy clear
- Ready for future phase (with security review)

---

## PART 11: KEY ARCHITECTURAL DIFFERENCES FROM ORIGINAL PLAN

| Aspect | Original Plan | Revised Plan | Reason |
|--------|---------------|-------------|--------|
| Modules | ~14 new files | 7 new files | Consolidate, avoid over-separation |
| Status store | In-memory dict | StatusStore ABC + InMemory impl | Establish persistence boundary now |
| Email identity | Implicit | email_id: str (Gmail message ID) | Explicit, stable across refreshes |
| Sender domain | In GmailService | In Email normalization | Keep provider logic separated |
| Deadline output | Direct priority | DeadlineInfo struct | Composable, testable |
| Classification time | datetime.now() inside | PriorityContext parameter | Deterministic, testable |
| Baseline tracking | Implicit | baseline_priority separate field | Required for Step 4 logic |
| Cold marketing | Aggressive heuristics | Conservative multiple signals | Avoid false LOW classifications |
| Test count | "~100 tests" | 40-50 focused tests | Behavioral coverage, not metric |
| Gmail mutations | Not deferred | Design-only, strict boundary | No scope changes in Phase 5 |

---

## PART 12: RISK MITIGATION SUMMARY

| Risk | Mitigation | Status |
|------|-----------|--------|
| Status lost between refreshes | StatusStore abstraction (this phase) | ✅ SOLVED |
| Email identity unstable | email_id field (this phase) | ✅ SOLVED |
| False negatives in noise detection | Conservative heuristics + tests | ✅ MANAGED |
| Timezone issues in deadlines | PriorityContext parameter | ✅ SOLVED |
| Step 4 logic breaks | baseline_priority preserved | ✅ SOLVED |
| Gmail scope creep | Design-only Phase 5H | ✅ PREVENTED |
| Over-architecture | Consolidated modules | ✅ MANAGED |

---

## PART 13: FINAL CHECKLIST FOR APPROVAL

- ✅ **Status persistence:** StatusStore ABC with InMemory impl (Phase 5B, not deferred)
- ✅ **Email identity:** email_id field required for tracking
- ✅ **Provider boundary:** sender_domain extracted outside GmailService
- ✅ **Cold marketing:** Conservative, multiple signals required
- ✅ **Deadline detection:** Structured output, not direct priority
- ✅ **Classification time:** PriorityContext parameter for determinism
- ✅ **Baseline tracking:** Separate baseline_priority field
- ✅ **Step order:** Exact 1→2→3→4 with STOP points
- ✅ **Priority/Status/Display:** Three separate concepts
- ✅ **Gmail sync:** Design-only, no mutations
- ✅ **Module count:** 7 new (not 14)
- ✅ **Test strategy:** Behavioral coverage, not metric-driven
- ✅ **Implementation order:** 5B-5H incremental with checkpoints

---

## CONCLUSION

The revised architecture incorporates all 13 corrections:

1. ✅ StatusStore abstract boundary (Phase 5B)
2. ✅ Email identity (email_id field)
3. ✅ Provider boundary preservation
4. ✅ Conservative cold marketing heuristics
5. ✅ Structured DeadlineInfo output
6. ✅ Explicit PriorityContext parameter
7. ✅ Baseline priority preservation
8. ✅ Exact step order enforcement
9. ✅ Separate Priority/Status/Display concepts
10. ✅ Gmail sync design-only (no mutations)
11. ✅ Pragmatic module count (7 focused modules)
12. ✅ Behavioral test coverage
13. ✅ Incremental Phase 5B-5H implementation

**Status:** ✅ **READY FOR FINAL APPROVAL**

Once approved, I will proceed with Phase 5B implementation (Models & Persistence Boundary).

---

**Document Status:** REVISED PLAN - AWAITING FINAL APPROVAL  
**Last Updated:** 2026-08-15  
**Based On:** 13-Point Correction Memo from User
