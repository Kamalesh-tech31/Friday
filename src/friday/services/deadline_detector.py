"""
Phase 5E: Deadline detector for email priority classification.

Deterministic deadline parsing for dates, times, and day/hour counts.

Supported date/time patterns:
- Specific dates: August 17, 17 August, 17/08, 08/17
- Day counts: 2 days, 1 day, 12 days
- Hour counts: 6 hours, 2 hours
- Clock times: 6 PM, 18:00, 10:30 AM
- Relative: tomorrow, today

Proximity rule: date/time must be within ~15 words of action keyword.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from friday.config.settings import get_settings
from friday.schemas.deadline import DeadlineInfo, PriorityContext, ensure_utc


class DeadlineDetector:
    """
    Deterministic deadline detection from email subject/body.
    
    Parses dates, times, and relative deadline expressions.
    Enforces proximity between action keywords and deadline dates.
    """

    # Action-required strong keywords
    ACTION_KEYWORDS = [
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

    def detect(
        self,
        subject: str,
        body_text: str,
        context: PriorityContext,
    ) -> DeadlineInfo:
        """
        Detect deadline from subject and body text.

        Args:
            subject: Email subject line
            body_text: Email body text
            context: PriorityContext with now and timezone

        Returns:
            DeadlineInfo with detected status and deadline_at if found
        """
        combined = f"{subject} {body_text}"
        combined_lower = combined.lower()

        # Find all action keywords with positions
        keyword_positions = []
        for keyword in self.ACTION_KEYWORDS:
            for match in re.finditer(re.escape(keyword), combined_lower):
                keyword_positions.append((keyword, match.start()))

        if not keyword_positions:
            return DeadlineInfo(detected=False)

        # Split into words for proximity calculation
        words = combined.split()

        # For each keyword, search for nearby date/time within ~15 words
        for keyword, pos in keyword_positions:
            # Find which word the keyword starts at (approximately)
            # by counting words before this position
            char_count = 0
            word_index = 0
            for i, word in enumerate(words):
                char_count += len(word) + 1  # +1 for space
                if char_count > pos:
                    word_index = i
                    break

            # Look in a window of words around this keyword
            # (15 words before and after)
            start_idx = max(0, word_index - 5)
            end_idx = min(len(words), word_index + 15)
            window_text = " ".join(words[start_idx:end_idx])

            # Try to parse a deadline from the window
            deadline_at = self._parse_deadline_from_window(
                window_text, context
            )

            if deadline_at is not None:
                distance = end_idx - start_idx
                return DeadlineInfo(
                    detected=True,
                    deadline_at=deadline_at,
                    keyword=keyword,
                    distance_in_words=distance,
                    raw_text=window_text,
                )

        return DeadlineInfo(detected=False)

    def __init__(self, local_timezone: Optional[str] = None):
        self._local_timezone = local_timezone

    def _resolve_timezone(self, context: PriorityContext) -> ZoneInfo:
        """Resolve timezone for naive deadline text in email bodies.

        Explicitly set ``context.timezone`` wins; otherwise falls back to
        ``self._local_timezone`` or ``Settings.local_timezone`` (default
        ``"Asia/Kolkata"``).
        """
        if "timezone" in context.model_fields_set:
            tz_name = context.timezone
        elif self._local_timezone is not None:
            tz_name = self._local_timezone
        else:
            tz_name = get_settings().local_timezone
        return ZoneInfo(tz_name)

    def _parse_deadline_from_window(
        self, window: str, context: PriorityContext
    ) -> Optional[datetime]:
        """
        Parse a deadline from a text window.

        Naive dates/times are interpreted in the resolved local timezone and
        converted to timezone-aware UTC.
        """
        window_lower = window.lower()
        now_utc = ensure_utc(context.now)
        local_tz = self._resolve_timezone(context)
        local_now = now_utc.astimezone(local_tz)

        # Try relative dates first (today, tomorrow)
        if "today" in window_lower or "tomorrow" in window_lower:
            offset_days = 0 if "today" in window_lower else 1
            target_date = local_now.date() + timedelta(days=offset_days)
            hm = self._extract_clock_hm(window_lower)
            if hm is not None:
                hour, minute = hm
                return datetime(
                    target_date.year,
                    target_date.month,
                    target_date.day,
                    hour,
                    minute,
                    0,
                    tzinfo=local_tz,
                ).astimezone(timezone.utc)
            return datetime(
                target_date.year,
                target_date.month,
                target_date.day,
                23,
                59,
                59,
                tzinfo=local_tz,
            ).astimezone(timezone.utc)

        # Try day count patterns: "2 days", "1 day", "12 days"
        day_match = re.search(r"(\d+)\s*days?", window_lower)
        if day_match:
            days = int(day_match.group(1))
            return now_utc + timedelta(days=days)

        # Try hour count patterns: "6 hours", "2 hours"
        hour_match = re.search(r"(\d+)\s*hours?", window_lower)
        if hour_match:
            hours = int(hour_match.group(1))
            return now_utc + timedelta(hours=hours)

        # Try specific date patterns (with optional time)
        deadline = self._parse_specific_date_with_time(window, context)
        if deadline is not None:
            return deadline

        # Try clock time patterns: 6 PM, 18:00, 10:30 AM
        clock_deadline = self._parse_clock_time(window, context)
        if clock_deadline is not None:
            return clock_deadline

        return None

    def _parse_specific_date(
        self, window: str, context: PriorityContext
    ) -> Optional[datetime]:
        """Parse specific date patterns in local timezone and convert to UTC."""
        window_lower = window.lower()
        local_tz = self._resolve_timezone(context)
        current_year = ensure_utc(context.now).astimezone(local_tz).year

        # Months map
        months_map = {
            "january": 1, "february": 2, "march": 3, "april": 4,
            "may": 5, "june": 6, "july": 7, "august": 8,
            "september": 9, "october": 10, "november": 11, "december": 12,
        }

        # Pattern: "August 17" or "17 August"
        for month_name, month_num in months_map.items():
            # "August 17" format with optional time
            pattern1 = rf"{month_name}\s+(\d{{1,2}})\s+(\d{{1,2}}):(\d{{2}})\s*(am|pm)?"
            match = re.search(pattern1, window_lower)
            if match:
                try:
                    day = int(match.group(1))
                    hour = int(match.group(2))
                    minute = int(match.group(3))
                    am_pm = match.group(4)

                    if am_pm:
                        if am_pm == "pm" and hour != 12:
                            hour += 12
                        elif am_pm == "am" and hour == 12:
                            hour = 0

                    return datetime(
                        current_year, month_num, day, hour, minute, 0, tzinfo=local_tz
                    ).astimezone(timezone.utc)
                except ValueError:
                    pass

            # "August 17" format without time
            pattern_basic = rf"{month_name}\s+(\d{{1,2}})(?:\s|\.|\,|$|;|\?|!)"
            match = re.search(pattern_basic, window_lower)
            if match:
                try:
                    day = int(match.group(1))
                    return datetime(
                        current_year, month_num, day, 23, 59, 59, tzinfo=local_tz
                    ).astimezone(timezone.utc)
                except ValueError:
                    pass

            # "17 August" format
            pattern2 = rf"(\d{{1,2}})\s+{month_name}"
            match = re.search(pattern2, window_lower)
            if match:
                try:
                    day = int(match.group(1))
                    return datetime(
                        current_year, month_num, day, 23, 59, 59, tzinfo=local_tz
                    ).astimezone(timezone.utc)
                except ValueError:
                    pass

        # Pattern: "17/08" or "08/17"
        date_match = re.search(r"(\d{1,2})/(\d{1,2})", window)
        if date_match:
            part1 = int(date_match.group(1))
            part2 = int(date_match.group(2))

            # Try DD/MM first (European format)
            if part1 <= 31 and part2 <= 12:
                try:
                    return datetime(
                        current_year, part2, part1, 23, 59, 59, tzinfo=local_tz
                    ).astimezone(timezone.utc)
                except ValueError:
                    pass

            # Try MM/DD (American format)
            if part2 <= 31 and part1 <= 12:
                try:
                    return datetime(
                        current_year, part1, part2, 23, 59, 59, tzinfo=local_tz
                    ).astimezone(timezone.utc)
                except ValueError:
                    pass

        return None

    def _parse_specific_date_with_time(
        self, window: str, context: PriorityContext
    ) -> Optional[datetime]:
        """Parse specific date patterns, including with time."""
        # Delegate to the existing _parse_specific_date for now
        # This method maintains compatibility
        return self._parse_specific_date(window, context)

    @staticmethod
    def _extract_clock_hm(window_lower: str) -> Optional[tuple[int, int]]:
        """Extract (hour, minute) from an explicit AM/PM or HH:MM clock expression."""
        # Pattern: "6 PM", "6PM", "9:30 am", "12 AM" (12-hour format)
        clock_12h = re.search(
            r"\b(\d{1,2})\s*(?::(\d{2}))?\s*(am|pm)\b",
            window_lower,
        )
        if clock_12h:
            hour = int(clock_12h.group(1))
            minute = int(clock_12h.group(2)) if clock_12h.group(2) else 0
            am_pm = clock_12h.group(3)

            if 1 <= hour <= 12 and 0 <= minute <= 59:
                if am_pm == "pm" and hour != 12:
                    hour += 12
                elif am_pm == "am" and hour == 12:
                    hour = 0
                return (hour, minute)
            return None

        # Pattern: "18:00", "17:00" (24-hour format with colon)
        clock_24h = re.search(r"\b(\d{1,2}):(\d{2})\b", window_lower)
        if clock_24h:
            hour = int(clock_24h.group(1))
            minute = int(clock_24h.group(2))
            if 0 <= hour <= 23 and 0 <= minute <= 59:
                return (hour, minute)

        return None

    def _parse_clock_time(
        self, window: str, context: PriorityContext
    ) -> Optional[datetime]:
        """Parse clock time patterns like 6 PM, 18:00, 10:30 AM in local timezone."""
        hm = self._extract_clock_hm(window.lower())
        if hm is None:
            return None

        local_tz = self._resolve_timezone(context)
        local_now = ensure_utc(context.now).astimezone(local_tz)
        return local_now.replace(
            hour=hm[0], minute=hm[1], second=0
        ).astimezone(timezone.utc)

    def detect_in_window(
        self,
        window: str,
        now: datetime,
    ) -> Optional[datetime]:
        """Placeholder for future deadline parsing behavior."""
        return None
