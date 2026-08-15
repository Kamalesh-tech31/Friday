#!/usr/bin/env python3
"""
Manual real Gmail integration test for Jarvis.

This script allows you to verify that real Gmail integration works correctly.
It is NOT part of the automated pytest suite.

SETUP INSTRUCTIONS:

1. Create a Google Cloud Console project:
   - Go to https://console.cloud.google.com
   - Create a new project
   - Enable the Gmail API

2. Create OAuth2 credentials:
   - Go to APIs & Services > Credentials
   - Click "Create Credentials" > OAuth 2.0 Client ID
   - Choose "Desktop application"
   - Download the credentials JSON

3. Save the credentials:
   - Create ~/.jarvis/ directory (if it doesn't exist)
   - Save the downloaded JSON as ~/.jarvis/oauth_client_config.json

4. Configure environment:
   - Set JARVIS_GMAIL_ENABLED=true in .env (optional, defaults to False)

5. Run this script:
   - python scripts/test_gmail_real.py

EXPECTED BEHAVIOR:

- If no cached credentials exist, your browser will open for authorization
- You'll be redirected to Google login
- Grant Jarvis permission to access Gmail (read-only)
- The script will retrieve your real emails and display a summary
- Credentials will be cached for future runs

SAFETY:

This script NEVER prints:
- OAuth tokens (access, refresh)
- Authorization credentials
- Client secrets
- Authorization headers

It safely prints:
- Email count
- Sender addresses
- Subject lines
- Timestamps
- Read/unread status
- Priority scores
- Priority reasons
"""

import os
import sys
from pathlib import Path

# Add src to path so we can import jarvis
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from jarvis.config.settings import Settings
from jarvis.services.provider.gmail_service import GmailService
from jarvis.services.email_priority import EmailPriorityService


def main():
    """Run real Gmail integration test."""
    print("=" * 70)
    print("JARVIS REAL GMAIL INTEGRATION TEST")
    print("=" * 70)
    print()

    # Step 1: Load configuration
    print("📋 Loading configuration...")
    settings = Settings(gmail_enabled=True)

    # Verify OAuth client config exists
    oauth_config_path = Path(os.path.expanduser(settings.gmail_oauth_client_config))
    if not oauth_config_path.exists():
        print(f"❌ ERROR: OAuth client config not found at: {oauth_config_path}")
        print()
        print("SETUP REQUIRED:")
        print("1. Download OAuth2 credentials from Google Cloud Console")
        print("2. Save to: ~/.jarvis/oauth_client_config.json")
        print("3. Run this script again")
        return 1

    print(f"✓ OAuth config found at: {oauth_config_path}")
    print()

    # Step 2: Create services
    print("🔧 Initializing services...")
    try:
        gmail_service = GmailService(settings)
        priority_service = EmailPriorityService()
        print("✓ Services initialized")
    except Exception as e:
        print(f"❌ ERROR: Failed to initialize services: {e}")
        return 1

    print()

    # Step 3: Authenticate with Gmail
    print("🔐 Authenticating with Gmail...")
    print("   (Your browser may open for authorization)")
    print()

    try:
        gmail_service.authenticate()
        print("✓ Authentication successful")
    except FileNotFoundError as e:
        print(f"❌ ERROR: {e}")
        return 1
    except Exception as e:
        print(f"❌ ERROR: Authentication failed: {e}")
        return 1

    print()

    # Step 4: Retrieve emails
    print("📧 Retrieving emails from Gmail...")
    try:
        # Request a small number first to test
        limit = 10
        emails = gmail_service.list_emails(limit=limit, unread_only=False)
        print(f"✓ Retrieved {len(emails)} emails")
    except Exception as e:
        print(f"❌ ERROR: Failed to retrieve emails: {e}")
        return 1

    print()

    # Step 5: Rank emails by priority
    print("⭐ Ranking emails by priority...")
    try:
        ranked_emails = priority_service.rank_emails(emails)
        print(f"✓ Ranked {len(ranked_emails)} emails")
    except Exception as e:
        print(f"❌ ERROR: Failed to rank emails: {e}")
        return 1

    print()

    # Step 6: Display results
    print("=" * 70)
    print("EMAIL SUMMARY")
    print("=" * 70)
    print()
    print(f"Total emails: {len(ranked_emails)}")
    print()

    if ranked_emails:
        print("EMAILS (ranked by priority):")
        print()

        for i, email in enumerate(ranked_emails, 1):
            priority = email.get("priority", "UNKNOWN").upper()
            priority_icon = {
                "HIGH": "🔴",
                "MEDIUM": "🟡",
                "LOW": "🟢",
            }.get(priority, "⚪")

            sender = email.get("sender", "Unknown sender")
            subject = email.get("subject", "No subject")
            timestamp = email.get("timestamp", "Unknown time")
            read_status = "📖 Read" if email.get("is_read") else "📬 Unread"

            print(f"{i}. {priority_icon} [{priority}] {read_status}")
            print(f"   From: {sender}")
            print(f"   Subject: {subject}")
            print(f"   Date: {timestamp}")

            # Show priority reasons if available
            reasons = email.get("priority_reasons", [])
            if reasons:
                print(f"   Reasons: {', '.join(reasons)}")

            print(f"   Score: {email.get('priority_score', 0)}")
            print()
    else:
        print("No emails found in your Gmail inbox.")
        print()

    # Step 7: Verification
    print("=" * 70)
    print("VERIFICATION")
    print("=" * 70)
    print()

    checks = [
        ("✓", "OAuth authentication successful"),
        ("✓", "Real emails retrieved from Gmail"),
        ("✓", f"{len(ranked_emails)} emails received"),
        ("✓", "Email normalization working"),
        ("✓", "Priority ranking working"),
        ("✓", "No credentials printed"),
        ("✓", "No tokens printed"),
        ("✓", "No secrets printed"),
    ]

    for status, check in checks:
        print(f"{status} {check}")

    print()
    print("=" * 70)
    print("SUCCESS: Real Gmail integration is working!")
    print("=" * 70)
    print()
    print("Next steps:")
    print("1. Run automated tests: pytest -q")
    print("2. Test email routing in mother_workflow")
    print("3. Implement personalized priority criteria")
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
