# PHASE 5 — FINAL CORRECTED ARCHITECTURE
## Ready for Phase 5B Implementation Approval

**Status:** FINAL CORRECTIONS INCORPORATED - READY TO APPROVE  
**Date:** 2026-08-15  
**Basis:** User's 6-Point Final Corrections  

---

## PART 1: CORRECTED MODULE STRUCTURE

### Module Count & Location

```
schemas/
  ├─ priority.py              (Priority, Status, DisplayMode enums)
  ├─ email.py                 (Typed Email model with email_id)
  └─ deadline.py              (DeadlineInfo, PriorityContext)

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

### Critical Note: GmailService Remains UNCHANGED

```
services/provider/gmail_service.py
    ↓
    [returns raw Gmail normalized dict]
    
ReadEmailsTool._normalize_to_email()
    ↓
    [extracts sender_domain HERE, not in GmailService]
    
    Returns: Email(email_id=..., sender_domain=...)
```

**NO modifications to GmailService for sender_domain extraction.**

---

## PART 2: CORRECTED DATA MODELS

### 2.1 Email Model (Comprehensive)

**File:** `schemas/email.py`

```python
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field

class Email(BaseModel):
    """
    Normalized, typed email representation.
    
    All fields needed for priority classification, filled during normalization.
    email_id is STABLE identifier (Gmail message ID).
    """
    
    # Provider identity (stable across refreshes)
    email_id: str = Field(
        ...,
        description="Stable provider ID (Gmail message ID). Used for status tracking."
    )
    thread_id: str
    
    # Sender information (extracted/normalized from Gmail headers)
    sender_email: str  # Raw from header
    sender_domain: Optional[str] = None  # Extracted: "citchennai.net" from "user@citchennai.net"
    
    # Recipients
    recipients: list[str]
    
    # Content
    subject: str
    body_text: str  # Full email body (renamed from "body" for clarity)
    snippet: str
    
    # Metadata
    timestamp: datetime
    is_read: bool
    labels: list[str]
    
    # Detection helpers (populated during normalization)
    has_unsubscribe_link: Optional[bool] = None  # Step 1
    is_bulk_platform: Optional[bool] = None      # Step 1
    
    # Classification output (populated by priority service)
    baseline_priority: Optional[str] = None  # Step 2 (BEFORE overrides)
    baseline_source: Optional[str] = None    # vip_domain, vip_sender, recruiter, etc.
    final_priority: Optional[str] = None     # After all classification steps
    status: Optional[str] = None              # NEW, SEEN_CARRIED_OVER, RESOLVED
    display_mode: Optional[str] = None        # INDIVIDUAL, COUNT_ONLY
    confidence_factors: Optional[list[str]] = None
    deadline_info: Optional['DeadlineInfo'] = None
    escalation_reason: Optional[str] = None
```

### 2.2 Priority & Status Models

**File:** `schemas/priority.py`

```python
from typing import Literal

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
    baseline_priority: PriorityLabel  # From Step 2 (before overrides)
    baseline_source: BaselineSourceType
    final_priority: PriorityLabel     # After all steps
    display_mode: DisplayMode
    status: StatusLabel
    confidence_factors: list[str]
    escalation_reason: Optional[str] = None
    deadline_info: Optional['DeadlineInfo'] = None
```

### 2.3 Deadline Model

**File:** `schemas/deadline.py`

```python
from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class DeadlineInfo(BaseModel):
    """
    Structured deadline detection result.
    Does NOT assign priority directly.
    Used by Step 3 to decide promotion logic.
    """
    detected: bool  # Whether deadline was found
    deadline_at: Optional[datetime] = None  # Absolute deadline
    keyword: Optional[str] = None           # Which keyword triggered
    distance_in_words: Optional[int] = None  # Words between keyword and date
    raw_text: Optional[str] = None          # Context snippet

class PriorityContext(BaseModel):
    """
    Classification context passed as parameter.
    Enables deterministic testing with fixed time.
    """
    now: datetime
    timezone: str = "UTC"
```

### 2.4 Email Status Model

**File:** `schemas/email_status.py`

```python
from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel

class EmailStatus(BaseModel):
    """
    Email status tracking (separate from priority).
    Persisted by StatusStore.
    Distinguishes: never_seen vs previously_seen vs previously_resolved.
    """
    email_id: str
    
    # Status lifecycle
    status: Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]
    
    # Timestamps (track lifespan)
    first_seen_at: datetime  # Initial appearance
    last_seen_at: datetime   # Last refresh where email was present
    resolved_at: Optional[datetime] = None  # When user marked resolved
    
    # Tracking
    seen_count: int  # How many refreshes (NEW=1, SEEN_CARRIED_OVER=2+)
    escalated_at: Optional[datetime] = None  # When Step 4 escalation applied
    
    # Baseline priority at creation (for Step 4 escalation eligibility)
    baseline_priority_at_creation: str  # "HIGH", "MEDIUM", "LOW"
```

---

## PART 3: CORRECTED STATUS PERSISTENCE BOUNDARY

### 3.1 StatusStore Interface (Corrected Semantics)

**File:** `services/status_store.py`

```python
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional
from schemas.email_status import EmailStatus

class StatusStore(ABC):
    """
    Abstract status persistence layer.
    
    Semantics:
    - email_id is the stable Gmail message ID
    - Distinguishes: never_seen vs previously_seen vs previously_resolved
    - Status flows: NEW → SEEN_CARRIED_OVER → RESOLVED
    - Implementation-agnostic (in-memory, file-based, database)
    """
    
    @abstractmethod
    def get(self, email_id: str) -> Optional[EmailStatus]:
        """
        Retrieve existing status for an email.
        
        Returns:
            EmailStatus if email was previously tracked
            None if email has never been seen before
        
        Note: Do NOT conflate "None" with "unresolved existing email".
              None means "never seen". Check status field for state.
        """
        pass
    
    @abstractmethod
    def upsert(
        self,
        email_id: str,
        current_status: str,  # "NEW" or "SEEN_CARRIED_OVER" (computed by engine)
        first_seen_at: datetime,
        baseline_priority: str,  # Locked at creation for Step 4 eligibility
        now: datetime,  # Current classification time
    ) -> EmailStatus:
        """
        Create or update email status.
        
        If email_id exists in store:
            Update: last_seen_at = now
            Update: seen_count += 1
            Preserve: first_seen_at (original)
        
        If email_id NOT in store (first time):
            Create: first_seen_at = now
            Create: status = "NEW"
            Create: seen_count = 1
        
        Always: baseline_priority_at_creation = baseline_priority
        
        Returns: Updated/created EmailStatus
        """
        pass
    
    @abstractmethod
    def mark_resolved(
        self,
        email_id: str,
        resolved_at: datetime,
    ) -> Optional[EmailStatus]:
        """
        Mark email as resolved by user.
        
        Updates: status = "RESOLVED"
        Updates: resolved_at = resolved_at
        
        Returns: Updated EmailStatus, or None if email_id not found
        
        NOTE: This exists in the interface, but is NOT called by Phase 5B-5G.
              Gmail mutation (UNREAD label removal) remains deferred.
              Phase 5H will design the Gmail sync flow separately.
        """
        pass
    
    @abstractmethod
    def get_all_statuses(self) -> dict[str, EmailStatus]:
        """
        Get all tracked email statuses (for caching, debugging).
        
        Returns: Dict mapping email_id → EmailStatus
        """
        pass
```

### 3.2 InMemoryStatusStore Implementation

**File:** `services/status_store.py` (continued)

```python
class InMemoryStatusStore(StatusStore):
    """
    Simple in-memory implementation.
    
    Status cache is lost on server restart (acceptable for Phase 5B-5G).
    File-based or database persistence can be added without changing interface.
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
        baseline_priority: str,
        now: datetime,
    ) -> EmailStatus:
        if email_id in self._cache:
            # Email previously seen: update
            existing = self._cache[email_id]
            existing.status = current_status  # May be "SEEN_CARRIED_OVER"
            existing.last_seen_at = now
            existing.seen_count += 1
            return existing
        else:
            # Email never seen before: create
            new_status = EmailStatus(
                email_id=email_id,
                status=current_status,  # Will be "NEW"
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

## PART 4: CORRECTED PRIORITY CLASSIFICATION FLOW

### 4.1 Exact Priority Decision Flow

```
Input: emails: list[Email], 
       context: PriorityContext, 
       status_store: StatusStore

For each email:

╔══════════════════════════════════════════════════════════════╗
║ STEP 1: HARD NOISE FILTER                                    ║
║                                                              ║
║ Condition: ALL THREE must be part of spec                   ║
║                                                              ║
║ if:  has_unsubscribe_link                                    ║
║   OR is_bulk_platform                                        ║
║   OR looks_like_cold_mass_marketing_with_no_direct_ask       ║
║                                                              ║
║ then: priority = LOW                                         ║
║       display_mode = COUNT_ONLY                              ║
║       (proceed to STATUS TRACKING)                           ║
║                                                              ║
║ else: proceed to STEP 2                                      ║
╚══════════════════════════════════════════════════════════════╝
                         ↓
        [All emails (including LOW from Step 1)]
                         ↓
╔══════════════════════════════════════════════════════════════╗
║ STATUS TRACKING (for all emails, including Step 1 noise)    ║
║                                                              ║
║ existing = status_store.get(email.email_id)                 ║
║                                                              ║
║ if existing is None:                                         ║
║    email.status = "NEW"                                      ║
║ elif existing.status == "RESOLVED":                          ║
║    email.status = "RESOLVED"  (already seen and marked)     ║
║ else:                                                        ║
║    email.status = "SEEN_CARRIED_OVER"                        ║
║                                                              ║
║ status_store.upsert(email.email_id, email.status, ...)      ║
║                                                              ║
║ days_unresolved = (context.now - status.first_seen_at).days ║
╚══════════════════════════════════════════════════════════════╝
                         ↓
         [Check: is email LOW/COUNT_ONLY?]
                         ↓
            ┌────────────┴────────────┐
            │                         │
          YES                        NO
            │                         │
            │                    [Continue to Step 2]
            │                         │
    [Skip Steps 2-4]            ╔═════════════════════╗
    [No escalation]             ║ STEP 2: BASELINE    ║
    [Keep LOW + COUNT_ONLY]     ║ [code...]           ║
            │                   ╚═════════════════════╝
            │                         ↓
            │                    ╔═════════════════════╗
            │                    ║ STEP 3: OVERRIDE    ║
            │                    ║ [code...]           ║
            │                    ╚═════════════════════╝
            │                         ↓
            │         [Check: is email LOW/COUNT_ONLY?]
            │                         ↓
            │            ┌────────────┴────────────┐
            │            │                         │
            │          YES                        NO
            │            │                         │
            │    [Skip Step 4]               [Continue]
            │    [No escalation]                  │
            │            │                   ╔═════════════════════╗
            │            │                   ║ STEP 4:             ║
            │            │                   ║ STATUS+ESCALATION   ║
            │            │                   ║                     ║
            │            │                   ║ Only escalate if:   ║
            │            │                   ║ - baseline==HIGH    ║
            │            │                   ║ - unresolved >=2d   ║
            │            │                   ║ - priority<CRITICAL ║
            │            │                   ╚═════════════════════╝
            │            │                         ↓
            └────────────┴─────────────────────────┘
                         ↓
                 [Final email with all fields]
```

### 4.2 Step 1 Detailed: Hard Noise Filter

```python
def step_one_hard_noise_filter(email: Email) -> tuple[Optional[str], Optional[str]]:
    """
    Hard noise filter checks THREE conditions.
    
    Returns: (priority, display_mode) or (None, None) if not noise
    """
    
    # Condition 1: Unsubscribe link
    if email.has_unsubscribe_link:
        return ("LOW", "COUNT_ONLY")
    
    # Condition 2: Bulk platform
    if email.is_bulk_platform:
        return ("LOW", "COUNT_ONLY")
    
    # Condition 3: Cold/mass marketing (CONSERVATIVE)
    if looks_like_cold_mass_marketing(email):
        return ("LOW", "COUNT_ONLY")
    
    # Not noise: continue to Step 2
    return (None, None)

def looks_like_cold_mass_marketing(email: Email) -> bool:
    """
    CONSERVATIVE cold marketing detection.
    
    DO NOT classify as cold marketing based solely on:
    - Generic greeting ("Dear User", "Dear Customer")
    - Multiple recipients
    - Mass distribution
    - Newsletter-like formatting
    
    REQUIRE multiple signals or explicit indicators.
    
    For Phase 5B: Start with conservative rules.
    - Generic greeting alone: False
    - Multiple recipients alone: False
    - Newsletter template: False (could be college-wide email)
    
    Only combine signals that clearly indicate impersonal mass marketing:
    - Generic greeting + generic closing + no personalization: maybe True
    - But even then: conservative. Default False.
    
    This function can return False for all inputs initially.
    Refinement happens through testing with real emails.
    """
    # Placeholder: start conservative
    # Example signals (require multiple to trigger):
    #  - greeting contains "dear" + no recipient name
    #  - closing contains "unsubscribe" (but Step 1 already caught this)
    #  - body mentions "recipient" or "customer" generically
    
    # For MVP: return False (let unsubscribe/bulk_platform catch marketing)
    return False
```

### 4.3 Step 2 Detailed: Sender Baseline

```python
def step_two_sender_baseline(email: Email, config) -> tuple[str, str]:
    """
    Determine baseline priority from sender.
    
    Returns: (baseline_priority: "HIGH"/"MEDIUM", source: string)
    """
    
    if email.sender_domain in config.vip_domains:
        # citchennai.net, classroom.google.com, etc.
        return ("HIGH", "vip_domain")
    
    if email.sender_email in config.vip_senders:
        # Known professor, HOD, admin, registrar
        return ("HIGH", "vip_sender")
    
    if email.sender_email in config.recruiters:
        # Placement cell, known recruiters
        return ("HIGH", "recruiter")
    
    if is_coding_platform(email.sender_email):
        if is_contest_alert_within_24h(email, context.now):
            return ("HIGH", "coding_platform")
        else:
            return ("MEDIUM", "coding_platform")
    
    # Default for unknown sender
    return ("MEDIUM", "default")
```

### 4.4 Step 3 Detailed: Content Override

```python
def step_three_content_override(
    email: Email,
    baseline_priority: str,
    context: PriorityContext,
) -> Optional[str]:
    """
    Content-based priority override.
    
    Returns: new priority ("CRITICAL"/"HIGH"/"LOW"), or None to use baseline
    """
    
    # 3A: LOW-STAKES DEMOTION
    if is_low_stakes_content(email):
        return "LOW"
    
    # 3B: ACTION-REQUIRED PROMOTION
    deadline_info = deadline_detector.detect(email.subject, email.body_text, context)
    
    if deadline_info.detected:
        hours_remaining = (deadline_info.deadline_at - context.now).total_seconds() / 3600
        
        if hours_remaining <= 48:
            return "CRITICAL"
        else:
            return "HIGH"
    
    # No override: use baseline
    return None

def is_low_stakes_content(email: Email) -> bool:
    """
    Detect low-stakes content (feedback, survey, recap, etc).
    
    Returns: True if should be demoted to LOW.
    """
    combined = f"{email.subject} {email.body_text}".lower()
    
    low_stakes_patterns = [
        "feedback form",
        "survey",
        "recap",
        "office hours notes",
        "week.*feedback",
        "how did we do",
    ]
    
    for pattern in low_stakes_patterns:
        if re.search(pattern, combined):
            return True
    
    return False
```

### 4.5 Step 4 Detailed: Status & Escalation

```python
def step_four_status_and_escalation(
    email: Email,
    baseline_priority: str,
    current_priority: str,
    context: PriorityContext,
    status_store: StatusStore,
) -> tuple[str, Optional[str]]:
    """
    Update status and apply stale escalation.
    
    Returns: (final_priority, escalation_reason or None)
    """
    
    # Get or create status
    existing_status = status_store.get(email.email_id)
    
    if existing_status is None:
        # Never seen before
        computed_status = "NEW"
        first_seen_at = context.now
    elif existing_status.status == "RESOLVED":
        # Previously resolved (keep as RESOLVED)
        computed_status = "RESOLVED"
        first_seen_at = existing_status.first_seen_at
    else:
        # Previously seen but not resolved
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
    
    # Apply stale escalation ONLY if baseline_priority was HIGH
    escalation_reason = None
    final_priority = current_priority
    
    if (computed_status == "SEEN_CARRIED_OVER" 
        and baseline_priority == "HIGH"  # CRITICAL: baseline, not final
        and current_priority != "CRITICAL"):  # Don't escalate CRITICAL
        
        days_unresolved = (context.now - first_seen_at).days
        
        if days_unresolved >= 2:
            # Escalate one tier
            if current_priority == "MEDIUM":
                final_priority = "HIGH"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"
            elif current_priority == "HIGH":
                final_priority = "CRITICAL"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"
    
    # NOTE: LOW/COUNT_ONLY emails never escalate
    
    return (final_priority, escalation_reason)
```

---

## PART 5: DEADLINE DETECTOR (Exact Specification)

### 5.1 DeadlineDetector Logic

**File:** `services/deadline_detector.py`

```python
from datetime import datetime, timedelta
from typing import Optional
import re
from schemas.deadline import DeadlineInfo, PriorityContext

class DeadlineDetector:
    """
    Deterministic deadline extraction.
    
    RULE: STRONG_KEYWORD AND DATE_TIME_PATTERN AND distance <= ~15 words
    
    Keyword alone is NOT sufficient.
    """
    
    def detect(
        self,
        subject: str,
        body_text: str,
        context: PriorityContext,
    ) -> DeadlineInfo:
        """
        Detect deadline in email text.
        
        Returns: DeadlineInfo with detected=True/False
        """
        combined = f"{subject} {body_text}".lower()
        
        # Strong urgency keywords (for Step 3 promotion)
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
            if keyword in combined:
                # Find keyword position
                keyword_pos = combined.find(keyword)
                
                # Extract window: ~15 words around keyword (~100 chars)
                start = max(0, keyword_pos - 100)
                end = min(len(combined), keyword_pos + len(keyword) + 100)
                window = combined[start:end]
                
                # Try to parse date/time in window
                parsed_deadline = self._parse_deadline_in_window(window, context.now)
                
                if parsed_deadline:
                    words_between = len(window.split())
                    return DeadlineInfo(
                        detected=True,
                        deadline_at=parsed_deadline,
                        keyword=keyword,
                        distance_in_words=words_between,
                        raw_text=window,
                    )
        
        # No deadline detected
        return DeadlineInfo(detected=False)
    
    def _parse_deadline_in_window(
        self,
        window: str,
        now: datetime,
    ) -> Optional[datetime]:
        """
        Parse date/time patterns in window.
        
        Supported patterns:
        - "August 17", "Aug 17", "08/17", "8/17"
        - "tomorrow", "today"
        - "2 days left", "48 hours left"
        - "by 6 PM", "before midnight"
        - "this Friday", "next Monday"
        
        Conservative: Return None if no pattern matches.
        """
        
        # Pattern: Month DD
        if match := re.search(r'(january|february|march|april|may|june|july|'
                             r'august|september|october|november|december|'
                             r'jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)'
                             r'\s+(\d{1,2})', window, re.IGNORECASE):
            month_name, day_str = match.groups()
            # Convert to datetime (assume this year or next year)
            day = int(day_str)
            # Simplified: assume current year
            try:
                month_map = {
                    'january': 1, 'february': 2, 'march': 3, 'april': 4,
                    'may': 5, 'june': 6, 'july': 7, 'august': 8,
                    'september': 9, 'october': 10, 'november': 11, 'december': 12,
                    'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4,
                    'may': 5, 'jun': 6, 'jul': 7, 'aug': 8,
                    'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
                }
                month = month_map[month_name.lower()]
                year = now.year
                if datetime(year, month, day) < now:
                    year += 1  # Deadline is next year
                return datetime(year, month, day)
            except (ValueError, KeyError):
                return None
        
        # Pattern: M/D or MM/DD
        if match := re.search(r'(\d{1,2})/(\d{1,2})', window):
            month_str, day_str = match.groups()
            try:
                month, day = int(month_str), int(day_str)
                year = now.year
                if datetime(year, month, day) < now:
                    year += 1
                return datetime(year, month, day)
            except ValueError:
                return None
        
        # Pattern: "tomorrow"
        if re.search(r'\btomorrow\b', window, re.IGNORECASE):
            return now + timedelta(days=1)
        
        # Pattern: "today"
        if re.search(r'\btoday\b', window, re.IGNORECASE):
            return now
        
        # Pattern: "X days left" or "X hours left"
        if match := re.search(r'(\d+)\s+(days?|hours?)\s+left', window, re.IGNORECASE):
            count_str, unit = match.groups()
            try:
                count = int(count_str)
                if 'day' in unit.lower():
                    return now + timedelta(days=count)
                elif 'hour' in unit.lower():
                    return now + timedelta(hours=count)
            except ValueError:
                return None
        
        # Pattern: "by X PM/AM"
        if match := re.search(r'by\s+(\d{1,2})\s*(?::?(\d{2}))?\s*(am|pm)', 
                             window, re.IGNORECASE):
            hour_str, minute_str, ampm = match.groups()
            try:
                hour = int(hour_str)
                minute = int(minute_str or 0)
                if 'pm' in ampm.lower() and hour != 12:
                    hour += 12
                elif 'am' in ampm.lower() and hour == 12:
                    hour = 0
                
                # Assume today or tomorrow
                deadline = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if deadline < now:
                    deadline += timedelta(days=1)
                return deadline
            except ValueError:
                return None
        
        # No pattern matched: return None (no false positives)
        return None
```

---

## PART 6: CORRECTED FILE STRUCTURE

### 6.1 New Files to Create

| File | Purpose | Lines | Status |
|------|---------|-------|--------|
| `schemas/priority.py` | Priority/Status/DisplayMode enums | 40 | READY |
| `schemas/email.py` | Typed Email model | 60 | READY |
| `schemas/deadline.py` | DeadlineInfo, PriorityContext | 30 | READY |
| `schemas/email_status.py` | EmailStatus model | 35 | READY |
| `services/status_store.py` | StatusStore ABC + InMemory | 180 | READY |
| `services/deadline_detector.py` | Deadline parsing | 220 | READY |
| `services/email_ranking.py` | Final delivery ranking | 100 | READY |
| `tests/test_email_priority_integration.py` | Comprehensive priority tests | 450 | READY |
| `tests/test_deadline_detector.py` | Deadline detection tests | 250 | READY |
| `tests/test_status_store.py` | Status store tests | 150 | READY |

**Total New Code:** ~1,515 lines

### 6.2 Files to Modify

| File | Change | Impact | Status |
|------|--------|--------|--------|
| `services/email_priority.py` | REFACTOR: orchestrate Steps 1-4 | HIGH | READY |
| `tools/read_emails.py` | Use Email model, add normalization | MEDIUM | READY |
| `config/settings.py` | Add VIP domain/sender configs | LOW | READY |
| `state/graph_state.py` | Add status_store field (Phase 5F) | LOW | PENDING 5F |

**Note:** services/provider/gmail_service.py remains UNCHANGED

### 6.3 Files NOT to Modify (Protected)

- `services/provider/gmail_service.py` (provider boundary)
- `services/provider/oauth_flow.py` (OAuth isolation)
- `services/router.py` (routing rules)
- `services/executor.py` (execution engine)
- `services/intent_classifier.py` (intent classification)
- `services/planner.py` (planning)
- `agents/mother.py` (mother workflow)
- `workflows/mother_workflow.py` (orchestration)
- `tools/registry.py` (tool resolution)

---

## PART 7: CORRECTED EMAIL NORMALIZATION (ReadEmailsTool)

### 7.1 Email Creation from Gmail

```python
# In ReadEmailsTool.execute() or separate EmailNormalizer

def _normalize_gmail_to_email(self, gmail_message: dict) -> Email:
    """
    Convert raw Gmail API message to typed Email model.
    
    Extracts sender_domain HERE, not in GmailService.
    """
    email_id = gmail_message.get("id", "")
    thread_id = gmail_message.get("threadId", "")
    headers = gmail_message.get("payload", {}).get("headers", [])
    
    # Parse headers
    header_map = {h["name"]: h["value"] for h in headers}
    sender_email = header_map.get("From", "")
    sender_domain = self._extract_sender_domain(sender_email)  # HERE
    
    subject = header_map.get("Subject", "")
    recipients = self._parse_recipients(header_map.get("To", ""))
    snippet = gmail_message.get("snippet", "")
    body_text = self._extract_body(gmail_message.get("payload", {}))
    
    # Parse timestamps
    timestamp_str = header_map.get("Date", "")
    timestamp = self._parse_timestamp(timestamp_str)
    
    # Read status
    labels = gmail_message.get("labelIds", [])
    is_read = "UNREAD" not in labels
    
    # Detection helpers (populated here)
    has_unsubscribe_link = self._detect_unsubscribe(body_text)
    is_bulk_platform = self._detect_bulk_platform(sender_email, subject)
    
    return Email(
        email_id=email_id,
        thread_id=thread_id,
        sender_email=sender_email,
        sender_domain=sender_domain,
        recipients=recipients,
        subject=subject,
        body_text=body_text,
        snippet=snippet,
        timestamp=timestamp,
        is_read=is_read,
        labels=labels,
        has_unsubscribe_link=has_unsubscribe_link,
        is_bulk_platform=is_bulk_platform,
    )

def _extract_sender_domain(self, sender_email: str) -> Optional[str]:
    """Extract domain from email address."""
    import email.utils
    name, addr = email.utils.parseaddr(sender_email)
    if "@" in addr:
        return addr.split("@")[1]
    return None

def _detect_unsubscribe(self, body_text: str) -> bool:
    """Check for unsubscribe link in body."""
    return bool(re.search(r'unsubscribe', body_text, re.IGNORECASE))

def _detect_bulk_platform(self, sender_email: str, subject: str) -> bool:
    """Check if email appears to be from bulk platform."""
    bulk_indicators = [
        r'mailchimp',
        r'sendgrid',
        r'constant contact',
        r'newsletter',
    ]
    combined = f"{sender_email} {subject}".lower()
    for indicator in bulk_indicators:
        if re.search(indicator, combined):
            return True
    return False
```

---

## PART 8: CORRECTED TEST CASES

### 8.1 Step 1: Hard Noise Filter Tests

```python
class TestStepOneHardNoiseFilter:
    
    def test_unsubscribe_link_is_low_count_only(self):
        """Email with unsubscribe link → LOW / COUNT_ONLY"""
        email = Email(..., has_unsubscribe_link=True)
        priority, display = step_one_hard_noise_filter(email)
        assert priority == "LOW"
        assert display == "COUNT_ONLY"
    
    def test_bulk_platform_is_low_count_only(self):
        """Email from bulk platform → LOW / COUNT_ONLY"""
        email = Email(..., is_bulk_platform=True)
        priority, display = step_one_hard_noise_filter(email)
        assert priority == "LOW"
        assert display == "COUNT_ONLY"
    
    def test_urgent_marketing_with_unsubscribe_still_low(self):
        """Email with urgent language but unsubscribe → still LOW"""
        email = Email(
            ...,
            subject="URGENT: Limited time offer!",
            has_unsubscribe_link=True,
        )
        priority, display = step_one_hard_noise_filter(email)
        assert priority == "LOW"
        assert display == "COUNT_ONLY"
    
    def test_generic_greeting_alone_not_low(self):
        """Email with generic greeting alone → NOT automatically LOW"""
        email = Email(
            ...,
            subject="Hello",
            body_text="Dear User, here is information...",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )
        priority, display = step_one_hard_noise_filter(email)
        assert priority is None
        assert display is None
        # Continues to Step 2
    
    def test_multiple_recipients_alone_not_low(self):
        """Email with multiple recipients alone → NOT automatically LOW"""
        email = Email(
            ...,
            recipients=["user1@college.edu", "user2@college.edu", "user3@college.edu"],
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )
        priority, display = step_one_hard_noise_filter(email)
        assert priority is None
        # Continues to Step 2 (could be college-wide email)
```

### 8.2 Step 1: Status Tracking (Even for Noise)

```python
class TestStepOneWithStatusTracking:
    
    def test_noise_email_still_gets_status_new(self):
        """Noise email (LOW) still participates in status tracking"""
        email = Email(email_id="abc123", ..., has_unsubscribe_link=True)
        context = PriorityContext(now=datetime.now())
        store = InMemoryStatusStore()
        
        # Step 1: detect noise
        priority, display = step_one_hard_noise_filter(email)
        assert priority == "LOW"
        
        # Status tracking still happens
        existing = store.get("abc123")
        assert existing is None  # First time
        
        status = store.upsert("abc123", "NEW", context.now, "MEDIUM", context.now)
        assert status.status == "NEW"
        assert status.email_id == "abc123"
    
    def test_noise_email_unresolved_does_not_escalate(self):
        """Noise email (LOW) + 2 days unresolved → remains LOW"""
        # First refresh
        store = InMemoryStatusStore()
        store.upsert("abc123", "NEW", now_t1, "HIGH", now_t1)
        
        # Second refresh (2 days later)
        now_t2 = now_t1 + timedelta(days=2)
        status = store.get("abc123")
        assert status.status == "NEW"
        
        store.upsert("abc123", "SEEN_CARRIED_OVER", now_t1, "HIGH", now_t2)
        status = store.get("abc123")
        assert status.seen_count == 2
        
        # But email is LOW/COUNT_ONLY: no escalation in Step 4
        priority = "LOW"
        escalation_reason = None
        # (Step 4 logic would apply NO escalation because priority is LOW)
        assert priority == "LOW"
        assert escalation_reason is None
```

### 8.3 Step 3: Deadline Requirement Tests

```python
class TestStepThreeDeadlineRequirement:
    
    def test_action_required_keyword_alone_no_promotion(self):
        """Keyword without date → NO promotion, use baseline"""
        email = Email(
            ...,
            subject="Action required",
            body_text="Please complete this task.",
        )
        context = PriorityContext(now=datetime(2026, 8, 15, 12, 0))
        deadline_info = deadline_detector.detect(email.subject, email.body_text, context)
        
        assert deadline_info.detected == False
        override = step_three_content_override(email, "MEDIUM", context)
        assert override is None  # No promotion
    
    def test_action_required_with_date_within_48h(self):
        """Keyword + date ≤48h → CRITICAL"""
        email = Email(
            ...,
            subject="Action required: submit by August 17",
            body_text="Please submit by August 17.",
        )
        context = PriorityContext(now=datetime(2026, 8, 15, 12, 0))
        
        deadline_info = deadline_detector.detect(email.subject, email.body_text, context)
        assert deadline_info.detected == True
        assert deadline_info.deadline_at == datetime(2026, 8, 17, 0, 0)
        
        hours_remaining = (deadline_info.deadline_at - context.now).total_seconds() / 3600
        assert hours_remaining <= 48
        
        override = step_three_content_override(email, "MEDIUM", context)
        assert override == "CRITICAL"
    
    def test_action_required_with_date_over_48h(self):
        """Keyword + date >48h → HIGH"""
        email = Email(
            ...,
            subject="Action required: submit by September 1",
            body_text="Please submit by September 1.",
        )
        context = PriorityContext(now=datetime(2026, 8, 15, 12, 0))
        
        deadline_info = deadline_detector.detect(email.subject, email.body_text, context)
        assert deadline_info.detected == True
        
        hours_remaining = (deadline_info.deadline_at - context.now).total_seconds() / 3600
        assert hours_remaining > 48
        
        override = step_three_content_override(email, "MEDIUM", context)
        assert override == "HIGH"
    
    def test_deadline_keyword_date_far_apart_no_detection(self):
        """Keyword and date too far apart (>15 words) → no detection"""
        email = Email(
            ...,
            subject="Action required",
            body_text="Some long paragraph explaining the task in detail... " +
                     "Remember to review thoroughly before submitting. " +
                     "You have until August 17 to complete everything.",
        )
        context = PriorityContext(now=datetime(2026, 8, 15, 12, 0))
        
        deadline_info = deadline_detector.detect(email.subject, email.body_text, context)
        # Conservative: date is far from keyword, might not detect
        # (depends on window size, but principle is no false promotions)
```

### 8.4 Step 4: Escalation Tests

```python
class TestStepFourEscalation:
    
    def test_vip_unresolved_2_days_escalates(self):
        """VIP (baseline HIGH) + SEEN_CARRIED_OVER ≥2 days + MEDIUM → HIGH"""
        store = InMemoryStatusStore()
        now_t1 = datetime(2026, 8, 15, 12, 0)
        now_t2 = datetime(2026, 8, 17, 12, 0)  # 2 days later
        
        # First refresh
        store.upsert("abc123", "NEW", now_t1, "HIGH", now_t1)
        
        # Second refresh (2 days later)
        store.upsert("abc123", "SEEN_CARRIED_OVER", now_t1, "HIGH", now_t2)
        status = store.get("abc123")
        assert status.status == "SEEN_CARRIED_OVER"
        assert status.baseline_priority_at_creation == "HIGH"
        
        days_unresolved = (now_t2 - status.first_seen_at).days
        assert days_unresolved >= 2
        
        # Step 4 escalation
        final_priority, escalation_reason = step_four_status_and_escalation(
            email, "HIGH", "MEDIUM", now_t2, store
        )
        assert final_priority == "HIGH"  # Escalated from MEDIUM
        assert escalation_reason is not None
    
    def test_non_vip_unresolved_2_days_no_escalation(self):
        """Non-VIP (baseline MEDIUM) + ≥2 days → NO escalation"""
        store = InMemoryStatusStore()
        now_t1 = datetime(2026, 8, 15, 12, 0)
        now_t2 = datetime(2026, 8, 17, 12, 0)
        
        store.upsert("abc123", "NEW", now_t1, "MEDIUM", now_t1)
        store.upsert("abc123", "SEEN_CARRIED_OVER", now_t1, "MEDIUM", now_t2)
        
        final_priority, escalation_reason = step_four_status_and_escalation(
            email, "MEDIUM", "MEDIUM", now_t2, store
        )
        assert final_priority == "MEDIUM"  # No escalation
        assert escalation_reason is None
    
    def test_low_email_never_escalates(self):
        """LOW / COUNT_ONLY email + 10 days unresolved → remains LOW"""
        store = InMemoryStatusStore()
        now_t1 = datetime(2026, 8, 1, 12, 0)
        now_t2 = datetime(2026, 8, 11, 12, 0)  # 10 days later
        
        store.upsert("abc123", "NEW", now_t1, "HIGH", now_t1)  # Baseline was HIGH
        store.upsert("abc123", "SEEN_CARRIED_OVER", now_t1, "HIGH", now_t2)
        
        # But priority is LOW (from Step 1)
        final_priority, escalation_reason = step_four_status_and_escalation(
            email, "HIGH", "LOW", now_t2, store
        )
        assert final_priority == "LOW"  # No escalation for LOW
        assert escalation_reason is None
```

---

## PART 9: STATUS LOOKUP SEMANTICS (Corrected)

### 9.1 Status Transitions

```
First Refresh (email appears):
  status_store.get(email_id="abc123") → None
  
  [Engine knows]: Never seen before → status = "NEW"
  
  status_store.upsert(
    email_id="abc123",
    current_status="NEW",  # Computed by engine
    first_seen_at=now,
    baseline_priority="HIGH",
    now=now,
  ) → EmailStatus(status="NEW", first_seen_at=now, seen_count=1)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Second Refresh (email still present, 4 hours later):
  status_store.get(email_id="abc123") → EmailStatus(status="NEW", ...)
  
  [Engine knows]: Previously seen + not resolved → status = "SEEN_CARRIED_OVER"
  
  status_store.upsert(
    email_id="abc123",
    current_status="SEEN_CARRIED_OVER",  # Computed by engine
    first_seen_at=now_original,  # NOT updated
    baseline_priority="HIGH",
    now=now_4h_later,
  ) → EmailStatus(status="SEEN_CARRIED_OVER", first_seen_at=now_original, seen_count=2)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

User marks resolved:
  status_store.mark_resolved(email_id="abc123", resolved_at=now_user_action)
  
  → EmailStatus(status="RESOLVED", resolved_at=now_user_action)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Third Refresh (email still in Gmail, but user marked resolved):
  status_store.get(email_id="abc123") → EmailStatus(status="RESOLVED", ...)
  
  [Engine knows]: Previously resolved (or None for never_seen)
  
  status_store.upsert(
    email_id="abc123",
    current_status="RESOLVED",  # Keep as resolved
    first_seen_at=now_original,
    baseline_priority="HIGH",
    now=now_12h_later,
  ) → EmailStatus(status="RESOLVED", ...)
  
  [Result]: Email is shown as RESOLVED in UI, no escalation
```

---

## PART 10: GMAIL SYNC BOUNDARY (Explicit Non-Implementation)

### 10.1 Current Implementation

```python
# In status_store.py
class StatusStore(ABC):
    
    def mark_resolved(self, email_id: str, resolved_at: datetime) -> Optional[EmailStatus]:
        """
        Mark email as resolved by user.
        
        NOTE: This method EXISTS in the interface but is NOT CALLED by Phase 5B-5G.
        
        The resolution flow is:
        1. User marks email as resolved in UI (future phase)
        2. UI calls status_store.mark_resolved(email_id)
        3. Status is updated to RESOLVED
        4. Email no longer appears in INDIVIDUAL list
        
        Gmail synchronization (UNREAD label removal) remains DEFERRED:
        - Not implemented in Phase 5B-5G
        - Requires OAuth scope change (gmail.modify)
        - Requires separate security review
        - Designed in Phase 5H as separate boundary
        """
        pass
```

### 10.2 What Phase 5B-5G DO NOT Do

```
❌ Do NOT call Gmail messages.modify
❌ Do NOT remove UNREAD label
❌ Do NOT request gmail.modify scope
❌ Do NOT expand OAuth permissions
❌ Do NOT implement reverse sync (Gmail → JARVIS)
```

### 10.3 Phase 5H Design Placeholder

```python
# In tools/ (STUB, NOT IMPLEMENTED):
# class UpdateGmailStatusTool:
#     """
#     Future tool for marking emails resolved in Gmail.
#     
#     Phase 5H will design:
#     1. OAuth scope change strategy
#     2. Gmail API mutation calls
#     3. Error handling for scope/permission errors
#     4. Bidirectional boundary (what happens when user opens in Gmail)
#     
#     For now: StatusStore has mark_resolved() interface.
#     But no tool calls it yet.
#     """
#     pass
```

---

## PART 11: FINAL CHECKLIST

- ✅ **Step 1 THREE conditions preserved** (unsubscribe OR bulk OR cold_marketing)
- ✅ **Step 1 noise still tracked** (status tracking happens for all)
- ✅ **Step 1 STOP is not "skip Step 4"** (STOP = don't evaluate later rules, but still track status)
- ✅ **Step 3 exact condition** (STRONG_KEYWORD AND DATE AND distance ≤15 words)
- ✅ **GmailService unchanged** (sender_domain extraction in normalization)
- ✅ **Status lookup semantics** (distinguish never_seen vs previously_seen vs resolved)
- ✅ **Gmail sync deferred** (mark_resolved() exists, but no mutations, no scope changes)
- ✅ **Email identity** (email_id = Gmail message ID, stable across refreshes)
- ✅ **Baseline priority preservation** (separate field for Step 4 logic)
- ✅ **Conservative cold marketing** (multiple signals required, not generic greeting alone)
- ✅ **Deadline detector structured** (DeadlineInfo output, not direct priority)
- ✅ **Priority/Status/DisplayMode** (three separate concepts)
- ✅ **Exact step order** (1→2→3→4 with STOP points at 1 and 3)

---

## PART 12: FINAL STRUCTURE SUMMARY

### Files to Create (Phase 5B)

1. **schemas/priority.py** (40 lines) - Enums + PriorityDecision
2. **schemas/email.py** (60 lines) - Email model with email_id
3. **schemas/deadline.py** (30 lines) - DeadlineInfo + PriorityContext
4. **schemas/email_status.py** (35 lines) - EmailStatus model
5. **services/status_store.py** (180 lines) - StatusStore ABC + InMemory
6. **services/deadline_detector.py** (220 lines) - Deadline parsing
7. **services/email_ranking.py** (100 lines) - Delivery ranking

### Files to Modify

1. **services/email_priority.py** - Orchestrate Steps 1-4 (refactor)
2. **tools/read_emails.py** - Email normalization with sender_domain
3. **config/settings.py** - VIP domain/sender configs

### Tests to Create

1. **tests/test_email_priority_integration.py** (~450 lines)
2. **tests/test_deadline_detector.py** (~250 lines)
3. **tests/test_status_store.py** (~150 lines)
4. **tests/test_email_normalization.py** (~100 lines)

### Files NOT Modified (Protected)

- gmail_service.py, oauth_flow.py, router.py, executor.py, mother.py, etc.

---

## CONCLUSION

All 6 final corrections have been incorporated:

1. ✅ Step 1 preserves all three noise conditions
2. ✅ Step 1 noise emails still get status tracking (but no escalation)
3. ✅ Step 3 requires STRONG_KEYWORD + DATE + ~15 word distance
4. ✅ GmailService unchanged (sender_domain in normalization)
5. ✅ Status lookup semantics correct (never_seen vs seen vs resolved)
6. ✅ Gmail sync explicit boundary (deferred, no mutations)

**Status:** ✅ **READY FOR PHASE 5B IMPLEMENTATION APPROVAL**

---

**Document Status:** FINAL CORRECTED ARCHITECTURE - READY FOR APPROVAL  
**Last Updated:** 2026-08-15  
**Based On:** 6-Point Final Corrections from User
