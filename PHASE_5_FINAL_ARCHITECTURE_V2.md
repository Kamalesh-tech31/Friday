# PHASE 5 — FINAL CORRECTED ARCHITECTURE (v2)
## Fixed: Baseline for Noise, Stale Escalation API, In-Memory Durability

**Status:** FINAL CORRECTIONS (v2) - READY FOR PHASE 5B  
**Date:** 2026-08-15  
**Basis:** User's 3 Inconsistency Fixes  

---

## PART 1: THREE CRITICAL FIXES

### FIX 1: NO BASELINE FOR STEP-1 NOISE ✅

**Problem:** Noise emails were assigned artificial HIGH/MEDIUM baseline. But Step 1 noise emails never reach Step 2, so baseline_priority is meaningless and confusing.

**Solution:**

For Step-1 noise emails:
- `priority = LOW`
- `display_mode = COUNT_ONLY`
- **`baseline_priority = None`** ← CRITICAL: not artificially assigned
- `eligible_for_escalation = False`

Status tracking still occurs (email is tracked), but baseline is None.

**EmailStatus Model Update:**

```python
class EmailStatus(BaseModel):
    email_id: str
    status: Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]
    first_seen_at: datetime
    last_seen_at: datetime
    resolved_at: Optional[datetime] = None
    seen_count: int
    escalated_at: Optional[datetime] = None
    
    # UPDATED: Allow None for noise emails
    baseline_priority_at_creation: Optional[str] = None
```

**Email Model Update:**

```python
class Email(BaseModel):
    email_id: str
    # ... other fields ...
    
    # UPDATED: Allow None (noise emails)
    baseline_priority: Optional[str] = None
    baseline_source: Optional[str] = None
    final_priority: Optional[str] = None
```

**Step 1 Logic:**

```python
def step_one_hard_noise_filter(email: Email) -> tuple[Optional[str], Optional[str]]:
    """
    Hard noise filter checks THREE conditions.
    
    Returns: (priority, display_mode) or (None, None) if not noise
    """
    
    if email.has_unsubscribe_link or email.is_bulk_platform or looks_like_cold_mass_marketing(email):
        # IMPORTANT: Do NOT assign a fake baseline
        return ("LOW", "COUNT_ONLY")
    
    return (None, None)
```

**Step 4 Escalation Update:**

```python
def step_four_status_and_escalation(
    email: Email,
    baseline_priority: Optional[str],  # CAN BE None for noise
    current_priority: str,
    context: PriorityContext,
    status_store: StatusStore,
) -> tuple[str, Optional[str]]:
    """Apply escalation ONLY if baseline_priority is not None and equals HIGH."""
    
    # ... status tracking ...
    
    # Apply stale escalation
    escalation_reason = None
    final_priority = current_priority
    
    # CRITICAL: baseline_priority must be HIGH (not None, not MEDIUM)
    if (baseline_priority == "HIGH"  # Must be exactly HIGH
        and computed_status == "SEEN_CARRIED_OVER"
        and current_priority != "CRITICAL"):
        
        days_unresolved = (context.now - first_seen_at).days
        
        if days_unresolved >= 2:
            if current_priority == "MEDIUM":
                final_priority = "HIGH"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"
            elif current_priority == "HIGH":
                final_priority = "CRITICAL"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"
    
    return (final_priority, escalation_reason)
```

---

### FIX 2: STALE ESCALATION TEST WITH EXPLICIT NAMED ARGUMENTS ✅

**Problem:** The test used positional arguments ambiguously:

```python
step_four_status_and_escalation(
    email, "HIGH", "MEDIUM", ...
)
```

It's unclear which is baseline and which is current. The logic depends on baseline, not current.

**Solution:** Use explicit named arguments in both function signature and calls.

**Updated Function Signature:**

```python
def step_four_status_and_escalation(
    email: Email,
    baseline_priority: Optional[str],
    current_priority: str,
    context: PriorityContext,
    status_store: StatusStore,
) -> tuple[str, Optional[str]]:
    """
    Apply stale escalation based on BASELINE priority.
    
    Args:
        email: The email being classified
        baseline_priority: Priority from Step 2 (can be None for noise)
        current_priority: Priority after Step 3 overrides
        context: Classification context (now, timezone)
        status_store: Status persistence
    
    Returns:
        (final_priority, escalation_reason or None)
    
    Escalation rule:
        Only if baseline_priority == "HIGH" (exactly)
        AND status == SEEN_CARRIED_OVER
        AND days_unresolved >= 2
        AND current_priority != CRITICAL
    """
    # ... implementation ...
```

**Test 1: HIGH baseline → escalates**

```python
def test_high_baseline_medium_current_escalates_to_high():
    """
    HIGH baseline + MEDIUM current + ≥2 days unresolved → HIGH
    
    Demonstrates escalation depends on BASELINE, not current.
    """
    store = InMemoryStatusStore()
    now_t1 = datetime(2026, 8, 15, 12, 0)
    now_t2 = datetime(2026, 8, 17, 12, 0)  # 2 days later
    
    email = Email(email_id="abc123", ...)
    context = PriorityContext(now=now_t2)
    
    # First refresh: baseline was HIGH
    store.upsert("abc123", "NEW", now_t1, "HIGH", now_t1)
    
    # Second refresh: 2 days later, still unresolved
    store.upsert("abc123", "SEEN_CARRIED_OVER", now_t1, "HIGH", now_t2)
    
    # Step 4 with EXPLICIT named arguments
    final_priority, escalation_reason = step_four_status_and_escalation(
        email=email,
        baseline_priority="HIGH",  # From Step 2
        current_priority="MEDIUM",  # After Step 3 override
        context=context,
        status_store=store,
    )
    
    assert final_priority == "HIGH"
    assert escalation_reason is not None
    assert "Stale VIP" in escalation_reason
```

**Test 2: MEDIUM baseline → NO escalation**

```python
def test_medium_baseline_high_current_no_escalation():
    """
    MEDIUM baseline + HIGH current + ≥2 days unresolved → remains HIGH
    
    Even though current=HIGH, no escalation because baseline!=HIGH.
    Demonstrates baseline is CRITICAL for eligibility.
    """
    store = InMemoryStatusStore()
    now_t1 = datetime(2026, 8, 15, 12, 0)
    now_t2 = datetime(2026, 8, 17, 12, 0)  # 2 days later
    
    email = Email(email_id="def456", ...)
    context = PriorityContext(now=now_t2)
    
    # Baseline was MEDIUM (not HIGH)
    store.upsert("def456", "NEW", now_t1, "MEDIUM", now_t1)
    store.upsert("def456", "SEEN_CARRIED_OVER", now_t1, "MEDIUM", now_t2)
    
    # Step 4 with EXPLICIT named arguments
    final_priority, escalation_reason = step_four_status_and_escalation(
        email=email,
        baseline_priority="MEDIUM",  # NOT HIGH
        current_priority="HIGH",
        context=context,
        status_store=store,
    )
    
    assert final_priority == "HIGH"  # Remains HIGH
    assert escalation_reason is None  # No escalation (ineligible)
```

**Test 3: None baseline (noise) → NO escalation**

```python
def test_none_baseline_noise_no_escalation():
    """
    None baseline (noise email) → remains LOW regardless of days
    
    Noise emails never escalate.
    """
    store = InMemoryStatusStore()
    now_t1 = datetime(2026, 8, 1, 12, 0)
    now_t2 = datetime(2026, 8, 11, 12, 0)  # 10 days later
    
    email = Email(email_id="noise123", has_unsubscribe_link=True, ...)
    context = PriorityContext(now=now_t2)
    
    # Noise email: baseline is None
    store.upsert("noise123", "NEW", now_t1, None, now_t1)
    store.upsert("noise123", "SEEN_CARRIED_OVER", now_t1, None, now_t2)
    
    # Step 4
    final_priority, escalation_reason = step_four_status_and_escalation(
        email=email,
        baseline_priority=None,  # Noise emails have no baseline
        current_priority="LOW",
        context=context,
        status_store=store,
    )
    
    assert final_priority == "LOW"  # Remains LOW
    assert escalation_reason is None  # No escalation (baseline is None)
```

---

### FIX 3: CLARIFY IN-MEMORY STATUS DURABILITY ✅

**Problem:** InMemoryStatusStore was claimed to "survive process restarts", but it doesn't. It's just an in-memory dict.

**Solution:** Explicitly document that InMemoryStatusStore is a **development/test implementation**, NOT durable persistence.

**Updated StatusStore Documentation:**

```python
class StatusStore(ABC):
    """
    Abstract status persistence layer.
    
    Semantics:
    - email_id is the stable Gmail message ID
    - Distinguishes: never_seen vs previously_seen vs previously_resolved
    - Status flows: NEW → SEEN_CARRIED_OVER → RESOLVED
    - Implementation-agnostic (in-memory, file-based, database)
    
    IMPORTANT: Implementations vary in durability:
    - InMemoryStatusStore: Lost on server restart (dev/test only)
    - FileStatusStore: Persisted (future Phase 5G)
    - DatabaseStatusStore: Durable (future Phase 5G)
    
    This architecture allows swapping implementations without changing
    the classification engine.
    """
    # ... interface methods ...
```

**Updated InMemoryStatusStore Documentation:**

```python
class InMemoryStatusStore(StatusStore):
    """
    Simple in-memory implementation for development and testing.
    
    Status cache is stored in a Python dict and is LOST on process restart.
    
    Use cases:
    - Local development (status doesn't need to persist)
    - Unit testing (each test gets fresh cache)
    - Integration tests with short lifespan
    
    Durability: NONE (not suitable for production without backup)
    
    Future alternatives:
    - FileStatusStore: Persist to JSON/YAML file
    - DatabaseStatusStore: Persist to SQLite/PostgreSQL
    - RedisStatusStore: Persist to Redis cache
    
    All implementations use the same StatusStore interface.
    """
    
    def __init__(self):
        self._cache: dict[str, EmailStatus] = {}
    
    # ... implementation ...
```

**Architecture Diagram with Durability Levels:**

```
StatusStore (Abstract Interface)
    │
    ├─ InMemoryStatusStore (CURRENT)
    │  │  Durability: NONE ❌
    │  │  Storage: Python dict in process memory
    │  │  Restart: Status lost ❌
    │  │  Use: Development, testing, Phase 5B-5F
    │  └─ Status lost on process restart
    │
    ├─ FileStatusStore (FUTURE - Phase 5G)
    │  │  Durability: MEDIUM ⚠️
    │  │  Storage: JSON/YAML file on disk
    │  │  Restart: Status preserved ✓
    │  │  Use: Production with file backup
    │  └─ (Not implemented yet)
    │
    └─ DatabaseStatusStore (FUTURE - Phase 5G)
       │  Durability: HIGH ✓
       │  Storage: SQLite/PostgreSQL
       │  Restart: Status preserved ✓
       │  Use: Production with database backup
       └─ (Not implemented yet)
```

**Explicit Test Comment:**

```python
def test_inmemory_store_does_not_survive_restart():
    """
    InMemoryStatusStore does NOT persist across process restarts.
    
    This is expected behavior for Phase 5B-5F development.
    Durable persistence is deferred to Phase 5G.
    """
    # Test scenario: simulate process restart
    store1 = InMemoryStatusStore()
    store1.upsert("abc123", "NEW", now, "HIGH", now)
    
    # Simulate process restart: create new store instance
    store2 = InMemoryStatusStore()  # Fresh dict
    
    # Status is lost
    existing = store2.get("abc123")
    assert existing is None  # Lost!
    
    # This is EXPECTED for InMemoryStatusStore
    # Phase 5G will add FileStatusStore or DatabaseStatusStore
```

---

## PART 2: MODULE STRUCTURE (UNCHANGED)

```
schemas/
  ├─ priority.py              (Priority, Status, DisplayMode enums)
  ├─ email.py                 (Typed Email model with email_id, baseline=Optional)
  ├─ deadline.py              (DeadlineInfo, PriorityContext)
  └─ email_status.py          (EmailStatus with baseline=Optional)

services/
  ├─ status_store.py          (StatusStore ABC + InMemoryStatusStore)
  ├─ deadline_detector.py      (Date/time extraction)
  └─ email_ranking.py         (Final delivery ordering)

tests/
  ├─ test_email_priority_integration.py
  ├─ test_deadline_detector.py
  ├─ test_status_store.py
  └─ test_email_normalization.py
```

---

## PART 3: PRIORITY DATA MODELS (CORRECTED)

### 3.1 PriorityLabel Enum

**File:** `schemas/priority.py`

```python
from typing import Literal
from pydantic import BaseModel, Field

# Priority levels (four-tier)
PriorityLabel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]

# Status tracking (separate axis)
StatusLabel = Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]

# Display mode (how to show to user)
DisplayMode = Literal["INDIVIDUAL", "COUNT_ONLY"]

# Baseline source (for debugging/auditing)
BaselineSourceType = Literal[
    "vip_domain",
    "vip_sender",
    "recruiter",
    "coding_platform",
    "default",
]

class PriorityDecision(BaseModel):
    """Final priority classification with reasoning."""
    baseline_priority: Optional[PriorityLabel]  # None for noise
    baseline_source: Optional[BaselineSourceType]
    final_priority: PriorityLabel
    display_mode: DisplayMode
    status: StatusLabel
    confidence_factors: list[str]
    escalation_reason: Optional[str] = None
    deadline_info: Optional['DeadlineInfo'] = None
```

### 3.2 Email Model (CORRECTED)

**File:** `schemas/email.py`

```python
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class Email(BaseModel):
    """
    Normalized, typed email representation.
    """
    
    # Provider identity (stable)
    email_id: str = Field(..., description="Gmail message ID (stable identifier)")
    thread_id: str
    
    # Sender information
    sender_email: str
    sender_domain: Optional[str] = None
    
    # Recipients
    recipients: list[str]
    
    # Content
    subject: str
    body_text: str
    snippet: str
    
    # Metadata
    timestamp: datetime
    is_read: bool
    labels: list[str]
    
    # Detection helpers
    has_unsubscribe_link: Optional[bool] = None
    is_bulk_platform: Optional[bool] = None
    
    # Classification output (CORRECTED: baseline can be None)
    baseline_priority: Optional[str] = None  # CRITICAL: None for noise
    baseline_source: Optional[str] = None
    final_priority: Optional[str] = None
    status: Optional[str] = None
    display_mode: Optional[str] = None
    deadline_info: Optional['DeadlineInfo'] = None
```

### 3.3 EmailStatus Model (CORRECTED)

**File:** `schemas/email_status.py`

```python
from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel

class EmailStatus(BaseModel):
    """
    Email status tracking (separate from priority).
    Persisted by StatusStore.
    """
    email_id: str
    
    # Status lifecycle
    status: Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]
    
    # Timestamps
    first_seen_at: datetime
    last_seen_at: datetime
    resolved_at: Optional[datetime] = None
    
    # Tracking
    seen_count: int
    escalated_at: Optional[datetime] = None
    
    # CORRECTED: Can be None for noise emails
    baseline_priority_at_creation: Optional[str] = None
```

### 3.4 DeadlineInfo & PriorityContext

**File:** `schemas/deadline.py`

```python
from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class DeadlineInfo(BaseModel):
    """Structured deadline detection result."""
    detected: bool
    deadline_at: Optional[datetime] = None
    keyword: Optional[str] = None
    distance_in_words: Optional[int] = None
    raw_text: Optional[str] = None

class PriorityContext(BaseModel):
    """Classification context passed as parameter."""
    now: datetime
    timezone: str = "UTC"
```

---

## PART 4: STATUS STORE INTERFACE (CORRECTED)

**File:** `services/status_store.py`

```python
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
from schemas.email_status import EmailStatus

class StatusStore(ABC):
    """
    Abstract status persistence layer.
    
    Implementation-agnostic (in-memory, file, database).
    
    Durability varies by implementation:
    - InMemoryStatusStore: NONE (dev/test only)
    - FileStatusStore: MEDIUM (future)
    - DatabaseStatusStore: HIGH (future)
    """
    
    @abstractmethod
    def get(self, email_id: str) -> Optional[EmailStatus]:
        """Retrieve existing status. Returns None if never seen."""
        pass
    
    @abstractmethod
    def upsert(
        self,
        email_id: str,
        current_status: str,
        first_seen_at: datetime,
        baseline_priority: Optional[str],  # Can be None for noise
        now: datetime,
    ) -> EmailStatus:
        """Create or update email status."""
        pass
    
    @abstractmethod
    def mark_resolved(
        self,
        email_id: str,
        resolved_at: datetime,
    ) -> Optional[EmailStatus]:
        """Mark email as resolved by user."""
        pass
    
    @abstractmethod
    def get_all_statuses(self) -> dict[str, EmailStatus]:
        """Get all tracked email statuses."""
        pass


class InMemoryStatusStore(StatusStore):
    """
    Simple in-memory implementation for development and testing.
    
    DURABILITY: NONE — Status cache is LOST on process restart.
    
    Use cases:
    - Local development
    - Unit testing
    - Integration tests with short lifespan
    
    Suitable for: Phase 5B-5F
    Not suitable for: Production without external backup
    
    Future alternatives:
    - FileStatusStore (Phase 5G)
    - DatabaseStatusStore (Phase 5G)
    """
    
    def __init__(self):
        self._cache: dict[str, EmailStatus] = {}
    
    def get(self, email_id: str) -> Optional[EmailStatus]:
        return self._cache.get(email_id)
    
    def upsert(
        self,
        email_id: str,
        current_status: str,
        first_seen_at: datetime,
        baseline_priority: Optional[str],
        now: datetime,
    ) -> EmailStatus:
        if email_id in self._cache:
            existing = self._cache[email_id]
            existing.status = current_status
            existing.last_seen_at = now
            existing.seen_count += 1
            return existing
        else:
            new_status = EmailStatus(
                email_id=email_id,
                status=current_status,
                first_seen_at=first_seen_at,
                last_seen_at=now,
                seen_count=1,
                baseline_priority_at_creation=baseline_priority,
            )
            self._cache[email_id] = new_status
            return new_status
    
    def mark_resolved(
        self,
        email_id: str,
        resolved_at: datetime,
    ) -> Optional[EmailStatus]:
        if email_id in self._cache:
            self._cache[email_id].status = "RESOLVED"
            self._cache[email_id].resolved_at = resolved_at
            return self._cache[email_id]
        return None
    
    def get_all_statuses(self) -> dict[str, EmailStatus]:
        return dict(self._cache)
```

---

## PART 5: EXACT PRIORITY CLASSIFICATION FLOW (CORRECTED)

### 5.1 Step 1: Hard Noise Filter (No Artificial Baseline)

```python
def step_one_hard_noise_filter(email: Email) -> tuple[Optional[str], Optional[str]]:
    """
    Hard noise filter.
    
    Returns: (priority, display_mode) or (None, None)
    
    IMPORTANT: Does NOT assign a baseline_priority. Noise emails have baseline=None.
    """
    
    if email.has_unsubscribe_link:
        return ("LOW", "COUNT_ONLY")
    
    if email.is_bulk_platform:
        return ("LOW", "COUNT_ONLY")
    
    if looks_like_cold_mass_marketing(email):
        return ("LOW", "COUNT_ONLY")
    
    return (None, None)
```

### 5.2 Step 2: Sender Baseline (Assigns baseline if not noise)

```python
def step_two_sender_baseline(
    email: Email,
    config: Settings,
) -> tuple[str, str]:
    """
    Assign baseline priority based on sender.
    
    Returns: (priority, source)
    
    Only called if Step 1 did NOT classify as noise.
    """
    
    domain = email.sender_domain or ""
    sender = email.sender_email
    
    if domain in config.vip_domains or sender in config.vip_senders:
        return ("HIGH", "vip_domain" if domain in config.vip_domains else "vip_sender")
    
    if sender in config.recruiters:
        return ("HIGH", "recruiter")
    
    if domain in config.coding_platforms:
        return ("HIGH", "coding_platform")
    
    return ("MEDIUM", "default")
```

### 5.3 Step 3: Content Override (Preserves baseline for escalation eligibility)

```python
def step_three_content_override(
    email: Email,
    baseline_priority: str,
    context: PriorityContext,
    deadline_detector,
) -> Optional[str]:
    """
    Apply content-based overrides.
    
    Returns: Final priority or None (use baseline)
    
    IMPORTANT: Preserves baseline_priority for Step 4 escalation eligibility.
    """
    
    # Low-stakes demotion (feedback form)
    if contains_feedback_form(email.body_text):
        return "LOW"
    
    # Deadline promotion (keyword + date required)
    deadline_info = deadline_detector.detect(email.subject, email.body_text, context)
    
    if deadline_info.detected:
        hours_remaining = (deadline_info.deadline_at - context.now).total_seconds() / 3600
        
        if hours_remaining <= 48:
            return "CRITICAL"
        else:
            return "HIGH"
    
    # No override: use baseline
    return None
```

### 5.4 Step 4: Status & Escalation (CORRECTED)

```python
def step_four_status_and_escalation(
    email: Email,
    baseline_priority: Optional[str],  # Can be None
    current_priority: str,
    context: PriorityContext,
    status_store: StatusStore,
) -> tuple[str, Optional[str]]:
    """
    Apply status tracking and stale escalation.
    
    CRITICAL: Escalation eligibility depends on baseline_priority == "HIGH"
    
    Returns: (final_priority, escalation_reason or None)
    """
    
    # Get or create status
    existing_status = status_store.get(email.email_id)
    
    if existing_status is None:
        computed_status = "NEW"
        first_seen_at = context.now
    elif existing_status.status == "RESOLVED":
        computed_status = "RESOLVED"
        first_seen_at = existing_status.first_seen_at
    else:
        computed_status = "SEEN_CARRIED_OVER"
        first_seen_at = existing_status.first_seen_at
    
    # Update store
    status = status_store.upsert(
        email_id=email.email_id,
        current_status=computed_status,
        first_seen_at=first_seen_at,
        baseline_priority=baseline_priority,
        now=context.now,
    )
    
    # Apply stale escalation (ONLY if baseline_priority is exactly HIGH)
    escalation_reason = None
    final_priority = current_priority
    
    if (baseline_priority == "HIGH"  # CRITICAL: exactly HIGH (not None, not MEDIUM)
        and computed_status == "SEEN_CARRIED_OVER"
        and current_priority != "CRITICAL"):
        
        days_unresolved = (context.now - first_seen_at).days
        
        if days_unresolved >= 2:
            if current_priority == "MEDIUM":
                final_priority = "HIGH"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"
            elif current_priority == "HIGH":
                final_priority = "CRITICAL"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"
    
    # NOTE: Noise (baseline=None) and non-VIP (baseline=MEDIUM) never escalate
    
    return (final_priority, escalation_reason)
```

---

## PART 6: CORRECTED TEST CASES

### 6.1 Test: Noise Email Has No Baseline

```python
def test_noise_email_baseline_is_none():
    """Step 1 noise email has baseline_priority = None, not artificial HIGH"""
    email = Email(email_id="abc123", has_unsubscribe_link=True, ...)
    
    priority, display = step_one_hard_noise_filter(email)
    assert priority == "LOW"
    assert display == "COUNT_ONLY"
    
    # Baseline is NOT assigned
    assert email.baseline_priority is None
```

### 6.2 Test: Stale Escalation (Named Arguments)

```python
def test_high_baseline_escalates_medium_to_high():
    """
    HIGH baseline + MEDIUM current + ≥2 days unresolved → HIGH
    
    Uses explicit named arguments to avoid ambiguity.
    """
    store = InMemoryStatusStore()
    now_t1 = datetime(2026, 8, 15, 12, 0)
    now_t2 = datetime(2026, 8, 17, 12, 0)  # 2 days later
    
    email = Email(email_id="abc123", ...)
    context = PriorityContext(now=now_t2)
    
    store.upsert("abc123", "NEW", now_t1, "HIGH", now_t1)
    store.upsert("abc123", "SEEN_CARRIED_OVER", now_t1, "HIGH", now_t2)
    
    # EXPLICIT named arguments
    final_priority, escalation_reason = step_four_status_and_escalation(
        email=email,
        baseline_priority="HIGH",  # From Step 2
        current_priority="MEDIUM",  # After Step 3
        context=context,
        status_store=store,
    )
    
    assert final_priority == "HIGH"
    assert escalation_reason is not None


def test_medium_baseline_no_escalation():
    """
    MEDIUM baseline + HIGH current + ≥2 days unresolved → remains HIGH
    
    Demonstrates escalation eligibility depends ONLY on baseline.
    """
    store = InMemoryStatusStore()
    now_t1 = datetime(2026, 8, 15, 12, 0)
    now_t2 = datetime(2026, 8, 17, 12, 0)
    
    email = Email(email_id="def456", ...)
    context = PriorityContext(now=now_t2)
    
    store.upsert("def456", "NEW", now_t1, "MEDIUM", now_t1)
    store.upsert("def456", "SEEN_CARRIED_OVER", now_t1, "MEDIUM", now_t2)
    
    final_priority, escalation_reason = step_four_status_and_escalation(
        email=email,
        baseline_priority="MEDIUM",  # NOT HIGH
        current_priority="HIGH",
        context=context,
        status_store=store,
    )
    
    assert final_priority == "HIGH"  # Stays HIGH
    assert escalation_reason is None  # No escalation
```

### 6.3 Test: In-Memory Durability

```python
def test_inmemory_status_lost_on_restart():
    """
    InMemoryStatusStore does NOT persist across process restarts.
    
    This is expected behavior for Phase 5B-5F.
    Durable persistence is Phase 5G concern.
    """
    # First process
    store1 = InMemoryStatusStore()
    store1.upsert("abc123", "NEW", now, "HIGH", now)
    
    # Simulate restart: new store instance
    store2 = InMemoryStatusStore()
    
    # Status is lost
    existing = store2.get("abc123")
    assert existing is None
```

---

## PART 7: PHASE 5B SCOPE (NO STEP IMPLEMENTATION)

**Create (7 files, ~715 lines):**
- `schemas/priority.py` — PriorityLabel, StatusLabel, DisplayMode enums
- `schemas/email.py` — Email model with optional baseline_priority
- `schemas/deadline.py` — DeadlineInfo, PriorityContext
- `schemas/email_status.py` — EmailStatus with optional baseline_priority
- `services/status_store.py` — StatusStore ABC + InMemoryStatusStore
- `services/deadline_detector.py` — Deadline parsing (~220 lines)
- `services/email_ranking.py` — Final ranking (~100 lines)

**Modify (3 files):**
- `config/settings.py` — Add VIP domain/sender configs
- `tools/read_emails.py` — Use Email model, add normalization
- `services/email_priority.py` — Stub for future Steps

**DO NOT IMPLEMENT:**
- ❌ Step 1 classification logic
- ❌ Step 2 baseline assignment
- ❌ Step 3 override logic
- ❌ Step 4 escalation logic
- ❌ Email ranking logic
- ❌ Gmail sync (mark_resolved)

**Test Suite:**
- `tests/test_status_store.py` — StatusStore interface tests
- `tests/test_email_normalization.py` — Email creation from Gmail
- Empty stubs for remaining tests

---

## PART 8: FINAL CHECKLIST (v2)

✅ Step 1 noise emails have baseline_priority = None (not artificial)  
✅ Noise emails still participate in status tracking  
✅ Step 4 escalation uses explicit named arguments (baseline_priority, current_priority)  
✅ Step 4 escalation eligibility: baseline_priority == "HIGH" ONLY  
✅ Inverse test: MEDIUM baseline → NO escalation  
✅ InMemoryStatusStore durability: NONE (explicitly documented)  
✅ FileStatusStore/DatabaseStatusStore: Future Phase 5G  
✅ Architecture boundary: StatusStore ABC allows implementation swapping  
✅ Process restart scenario: Status lost with InMemory (expected)  
✅ Email identity stable: Gmail message ID  
✅ Baseline locked at creation: baseline_priority_at_creation field  
✅ Step 1 status tracking even for noise  

---

## ✅ STATUS v2

**FINAL ARCHITECTURE v2:** ✅ **COMPLETE & CORRECTED**

**THREE FIXES:** ✅ **INCORPORATED**

1. ✅ No artificial baseline for Step 1 noise
2. ✅ Stale escalation test with explicit named arguments
3. ✅ In-memory durability clearly documented

**APPROVAL GATE:** ⏳ **AWAITING APPROVAL TO START PHASE 5B**

Once approved, I will:
1. Create 7 new schema/service files
2. Modify 3 existing files (config, tools, email_priority)
3. Add StatusStore interface + InMemoryStatusStore implementation
4. Run full pytest suite (no Step logic yet)
5. Show exact files changed
6. Show new models/interfaces
7. **STOP and wait for approval before proceeding to Step implementation**
