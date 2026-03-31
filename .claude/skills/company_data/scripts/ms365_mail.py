#!/usr/bin/env python3
"""
MS365 Mail Search — replacement for the MS365 MCP server.

Uses Microsoft Graph API with client credentials (app-only) auth
to search a target user's mailbox via KQL.

Environment variables (loaded from .env):
  MS365_MCP_CLIENT_ID     — Azure AD app registration client ID
  MS365_MCP_CLIENT_SECRET  — client secret
  MS365_MCP_TENANT_ID      — Azure AD tenant ID
  MS365_MCP_TARGET_USER    — UPN of the mailbox to search (e.g. user@org.onmicrosoft.com)

Usage:
  python ms365_mail.py verify                       # Test auth and print account info
  python ms365_mail.py search "KQL_QUERY" [--top N] [--select FIELDS]
                                                    # Search messages with KQL
  python ms365_mail.py get MESSAGE_ID               # Get a single message by ID

Examples:
  python ms365_mail.py verify

  python ms365_mail.py search "(from:nokia.com OR to:nokia.com) received>=2024-03-09" --top 50

  python ms365_mail.py search "(from:nokia.com OR to:nokia.com) received>=2024-03-09" \
      --top 50 --select id,subject,from,toRecipients,receivedDateTime

  python ms365_mail.py get AAMkADQ3...
"""

import argparse
import json
import os
import sys

import msal
import requests

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def load_env():
    """Load .env from project root if variables aren't already set."""
    env_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".env")
    env_path = os.path.normpath(env_path)
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key not in os.environ:
                    os.environ[key] = value


def get_access_token():
    """Acquire an access token using client credentials flow."""
    tenant_id = os.environ.get("MS365_MCP_TENANT_ID")
    client_id = os.environ.get("MS365_MCP_CLIENT_ID")
    client_secret = os.environ.get("MS365_MCP_CLIENT_SECRET")

    if not all([tenant_id, client_id, client_secret]):
        print(
            json.dumps(
                {
                    "error": "Missing MS365_MCP_TENANT_ID, MS365_MCP_CLIENT_ID, or MS365_MCP_CLIENT_SECRET"
                }
            )
        )
        sys.exit(1)

    authority = f"https://login.microsoftonline.com/{tenant_id}"
    app = msal.ConfidentialClientApplication(
        client_id,
        authority=authority,
        client_credential=client_secret,
    )

    result = app.acquire_token_for_client(
        scopes=["https://graph.microsoft.com/.default"]
    )
    if "access_token" not in result:
        print(
            json.dumps(
                {
                    "error": "Token acquisition failed",
                    "details": result.get("error_description", str(result)),
                }
            )
        )
        sys.exit(1)

    return result["access_token"]


def get_target_user():
    user = os.environ.get("MS365_MCP_TARGET_USER", "").strip()
    if not user:
        print(json.dumps({"error": "MS365_MCP_TARGET_USER not set"}))
        sys.exit(1)
    return user


def _sanitize_email_address(email_addr):
    """Replace name with 'XXX' and localpart of address with 'XXX@domain'."""
    if not isinstance(email_addr, dict):
        return
    if "name" in email_addr:
        email_addr["name"] = "XXX"
    if "address" in email_addr and "@" in email_addr["address"]:
        _, domain = email_addr["address"].rsplit("@", 1)
        email_addr["address"] = f"XXX@{domain}"


def sanitize_names(message):
    """Replace personal names and email localparts in from/toRecipients for privacy."""
    if isinstance(message, dict):
        from_field = message.get("from")
        if isinstance(from_field, dict):
            _sanitize_email_address(from_field.get("emailAddress"))
        to_recipients = message.get("toRecipients")
        if isinstance(to_recipients, list):
            for recipient in to_recipients:
                if isinstance(recipient, dict):
                    _sanitize_email_address(recipient.get("emailAddress"))
    return message


def cmd_verify(args):
    """Test authentication and print organisation info."""
    token = get_access_token()
    resp = requests.get(
        f"{GRAPH_BASE}/organization",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    if resp.ok:
        orgs = resp.json().get("value", [])
        org = orgs[0] if orgs else {}
        print(
            json.dumps(
                {
                    "status": "ok",
                    "mode": "client_credentials",
                    "target_user": get_target_user(),
                    "organization": org.get("displayName", "unknown"),
                },
                indent=2,
            )
        )
    else:
        print(
            json.dumps(
                {"error": f"Graph API returned {resp.status_code}", "body": resp.text}
            )
        )
        sys.exit(1)


def cmd_search(args):
    """Search messages in the target user's mailbox using KQL."""
    token = get_access_token()
    user = get_target_user()

    params = {"$search": f'"{args.query}"'}
    if args.top:
        params["$top"] = str(args.top)
    if args.select:
        params["$select"] = args.select

    resp = requests.get(
        f"{GRAPH_BASE}/users/{user}/messages",
        headers={
            "Authorization": f"Bearer {token}",
            "ConsistencyLevel": "eventual",
        },
        params=params,
        timeout=60,
    )

    if resp.ok:
        data = resp.json()
        messages = [sanitize_names(m) for m in data.get("value", [])]
        print(json.dumps({"count": len(messages), "messages": messages}, indent=2))
    else:
        print(
            json.dumps(
                {"error": f"Graph API returned {resp.status_code}", "body": resp.text}
            )
        )
        sys.exit(1)


def cmd_get(args):
    """Get a single message by ID."""
    token = get_access_token()
    user = get_target_user()

    resp = requests.get(
        f"{GRAPH_BASE}/users/{user}/messages/{args.message_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )

    if resp.ok:
        print(json.dumps(sanitize_names(resp.json()), indent=2))
    else:
        print(
            json.dumps(
                {"error": f"Graph API returned {resp.status_code}", "body": resp.text}
            )
        )
        sys.exit(1)


def main():
    load_env()

    parser = argparse.ArgumentParser(
        description="MS365 Mail Search via Microsoft Graph API"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("verify", help="Test authentication")

    sp_search = sub.add_parser("search", help="Search messages with KQL")
    sp_search.add_argument("query", help="KQL search query (without wrapping quotes)")
    sp_search.add_argument(
        "--top", type=int, default=50, help="Max results (default: 50)"
    )
    sp_search.add_argument(
        "--select",
        default="id,subject,from,toRecipients,receivedDateTime",
        help="Comma-separated fields to return",
    )

    sp_get = sub.add_parser("get", help="Get a single message by ID")
    sp_get.add_argument("message_id", help="Message ID")

    args = parser.parse_args()

    if args.command == "verify":
        cmd_verify(args)
    elif args.command == "search":
        cmd_search(args)
    elif args.command == "get":
        cmd_get(args)


if __name__ == "__main__":
    main()
