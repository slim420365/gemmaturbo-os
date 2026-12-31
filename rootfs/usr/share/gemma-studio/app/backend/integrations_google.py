"""Google Workspace (Drive, Docs, Sheets, Gmail, Calendar) OAuth & tool integration."""

from __future__ import annotations

import base64
import json
from email.message import EmailMessage
from typing import Any

from .db import DATA_DIR

CREDS_PATH = DATA_DIR / "google_credentials.json"
TOKEN_PATH = DATA_DIR / "google_token.json"

SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/calendar",
]

GOOGLE_TOOL_IDS = {
    "google_drive_search",
    "google_docs_read",
    "google_docs_create",
    "google_sheets_read",
    "google_gmail_search",
    "google_gmail_draft",
    "google_calendar_list",
    "google_calendar_create",
}

GOOGLE_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "google_drive_search",
        "label": "Google Drive Search",
        "category": "google",
        "description": "Search and list files and folders in your Google Drive.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_drive_search",
                "description": "Search files in Google Drive by name or keyword and return file IDs, names, types, and links.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Keyword or file name to search for."},
                        "max_results": {"type": "integer", "description": "Max files to return (default 10)."},
                    },
                    "required": ["query"],
                },
            },
        },
    },
    {
        "id": "google_docs_read",
        "label": "Google Docs Read",
        "category": "google",
        "description": "Read the full text content of a Google Doc by its document ID.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_docs_read",
                "description": "Read plain text from a Google Doc given its document_id.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "document_id": {"type": "string", "description": "The Google Doc ID from Drive."}
                    },
                    "required": ["document_id"],
                },
            },
        },
    },
    {
        "id": "google_docs_create",
        "label": "Google Docs Create",
        "category": "google",
        "description": "Create a new Google Doc with a title and body text.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_docs_create",
                "description": "Create a new Google Doc in Drive and insert the provided text content.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Document title."},
                        "content": {"type": "string", "description": "Body text to write into the document."},
                    },
                    "required": ["title", "content"],
                },
            },
        },
    },
    {
        "id": "google_sheets_read",
        "label": "Google Sheets Read",
        "category": "google",
        "description": "Read rows and cells from a Google Sheet.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_sheets_read",
                "description": "Read values from a Google Sheet by spreadsheet_id and optional A1 range (e.g. 'Sheet1!A1:F30').",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "spreadsheet_id": {"type": "string", "description": "Google Sheets spreadsheet ID."},
                        "range_name": {"type": "string", "description": "A1 range (default 'A1:Z50')."},
                    },
                    "required": ["spreadsheet_id"],
                },
            },
        },
    },
    {
        "id": "google_gmail_search",
        "label": "Gmail Search",
        "category": "google",
        "description": "Search Gmail messages and return subjects, senders, dates, and snippets.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_gmail_search",
                "description": "Search the user's Gmail inbox using standard Gmail search syntax (e.g. 'from:amazon', 'subject:invoice').",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Gmail search query."},
                        "max_results": {"type": "integer", "description": "Max messages to return (default 6)."},
                    },
                    "required": ["query"],
                },
            },
        },
    },
    {
        "id": "google_gmail_draft",
        "label": "Gmail Create Draft",
        "category": "google",
        "description": "Create a ready-to-review draft email in Gmail.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_gmail_draft",
                "description": "Save a draft email in Gmail (does not auto-send).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "to": {"type": "string", "description": "Recipient email address."},
                        "subject": {"type": "string", "description": "Email subject line."},
                        "body": {"type": "string", "description": "Plain-text email body."},
                    },
                    "required": ["to", "subject", "body"],
                },
            },
        },
    },
    {
        "id": "google_calendar_list",
        "label": "Google Calendar List",
        "category": "google",
        "description": "List upcoming events from your primary Google Calendar.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_calendar_list",
                "description": "List upcoming events on the user's primary Google Calendar.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "max_results": {"type": "integer", "description": "Max upcoming events (default 10)."}
                    },
                },
            },
        },
    },
    {
        "id": "google_calendar_create",
        "label": "Google Calendar Create",
        "category": "google",
        "description": "Create a new event on your primary Google Calendar.",
        "schema": {
            "type": "function",
            "function": {
                "name": "google_calendar_create",
                "description": "Create a Google Calendar event using ISO-8601 start/end timestamps (e.g. '2026-12-15T14:00:00-05:00').",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {"type": "string", "description": "Event title."},
                        "start_iso": {"type": "string", "description": "Start datetime in ISO-8601 format."},
                        "end_iso": {"type": "string", "description": "End datetime in ISO-8601 format."},
                        "description": {"type": "string", "description": "Optional event notes."},
                    },
                    "required": ["summary", "start_iso", "end_iso"],
                },
            },
        },
    },
]


def _libs_available() -> bool:
    import importlib.util
    return bool(importlib.util.find_spec("googleapiclient") and importlib.util.find_spec("google_auth_oauthlib"))


def get_google_status() -> dict[str, Any]:
    libs_ok = _libs_available()
    has_creds = CREDS_PATH.exists()
    has_token = TOKEN_PATH.exists()
    connected = False
    if libs_ok and has_token:
        try:
            creds = _load_credentials()
            connected = creds is not None and creds.valid
        except Exception:
            connected = False
    return {
        "libs_installed": libs_ok,
        "has_credentials_json": has_creds,
        "connected": connected,
        "credentials_path": str(CREDS_PATH),
    }


def save_credentials_json(raw_json: bytes) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_json.decode("utf-8"))
        if "installed" not in parsed and "web" not in parsed:
            raise ValueError("JSON must be a Google OAuth 2.0 Desktop Client credentials file.")
    except Exception as exc:
        raise ValueError(f"Invalid credentials JSON: {exc}") from exc
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CREDS_PATH.write_bytes(raw_json)
    return get_google_status()


def disconnect_google() -> dict[str, Any]:
    if TOKEN_PATH.exists():
        TOKEN_PATH.unlink()
    return get_google_status()


def _load_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    if not TOKEN_PATH.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_PATH.write_text(creds.to_json())
    return creds


def start_oauth_flow() -> dict[str, Any]:
    """Launch local browser OAuth consent flow on loopback port and save token."""
    if not _libs_available():
        raise RuntimeError("Google API libraries are not installed in the venv.")
    if not CREDS_PATH.exists():
        raise RuntimeError(f"Upload or place your Google OAuth credentials.json at {CREDS_PATH} first.")
    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_PATH), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_PATH.write_text(creds.to_json())
    return get_google_status()


def _get_service(api_name: str, version: str):
    from googleapiclient.discovery import build

    creds = _load_credentials()
    if not creds or not creds.valid:
        raise RuntimeError(
            "Google Workspace is not connected yet. Open Integrations -> Google Workspace in Gemma Studio to sign in."
        )
    return build(api_name, version, credentials=creds, cache_discovery=False)


def execute_google_tool(name: str, args: dict[str, Any]) -> str:
    """Synchronously execute a Google Workspace tool (run inside asyncio.to_thread)."""
    try:
        if name == "google_drive_search":
            q_text = str(args.get("query", "")).replace("'", "\\'")
            limit = max(1, min(25, int(args.get("max_results") or 10)))
            svc = _get_service("drive", "v3")
            res = svc.files().list(
                q=f"name contains '{q_text}' and trashed = false",
                pageSize=limit,
                fields="files(id, name, mimeType, modifiedTime, webViewLink)",
            ).execute()
            files = res.get("files") or []
            if not files:
                return f"No Drive files found matching '{q_text}'."
            lines = [
                f"- {f['name']} (ID: {f['id']}, type: {f['mimeType']})\n  Link: {f.get('webViewLink', '')}"
                for f in files
            ]
            return "\n".join(lines)

        if name == "google_docs_read":
            doc_id = str(args.get("document_id", "")).strip()
            svc = _get_service("docs", "v1")
            doc = svc.documents().get(documentId=doc_id).execute()
            title = doc.get("title", "Untitled")
            chunks: list[str] = []
            for el in doc.get("body", {}).get("content", []):
                para = el.get("paragraph")
                if not para:
                    continue
                for elem in para.get("elements", []):
                    tr = elem.get("textRun")
                    if tr and tr.get("content"):
                        chunks.append(tr["content"])
            text = "".join(chunks).strip()
            if len(text) > 10000:
                text = text[:10000] + "\n... [truncated]"
            return f"Title: {title}\n\n{text}"

        if name == "google_docs_create":
            title = str(args.get("title", "Untitled Doc")).strip()
            content = str(args.get("content", ""))
            svc = _get_service("docs", "v1")
            created = svc.documents().create(body={"title": title}).execute()
            doc_id = created["documentId"]
            if content:
                svc.documents().batchUpdate(
                    documentId=doc_id,
                    body={"requests": [{"insertText": {"location": {"index": 1}, "text": content}}]},
                ).execute()
            return f"Created Google Doc '{title}'\nURL: https://docs.google.com/document/d/{doc_id}/edit"

        if name == "google_sheets_read":
            sid = str(args.get("spreadsheet_id", "")).strip()
            rng = str(args.get("range_name", "A1:Z50")).strip() or "A1:Z50"
            svc = _get_service("sheets", "v4")
            res = svc.spreadsheets().values().get(spreadsheetId=sid, range=rng).execute()
            rows = res.get("values") or []
            if not rows:
                return f"No data in range {rng}."
            return "\n".join(" | ".join(str(c) for c in row) for row in rows[:80])

        if name == "google_gmail_search":
            q = str(args.get("query", "")).strip()
            limit = max(1, min(15, int(args.get("max_results") or 6)))
            svc = _get_service("gmail", "v1")
            res = svc.users().messages().list(userId="me", q=q, maxResults=limit).execute()
            msgs = res.get("messages") or []
            if not msgs:
                return f"No Gmail messages found for '{q}'."
            out = []
            for m in msgs:
                full = svc.users().messages().get(
                    userId="me", id=m["id"], format="metadata", metadataHeaders=["From", "Subject", "Date"]
                ).execute()
                hdrs = {h["name"]: h["value"] for h in full.get("payload", {}).get("headers", [])}
                out.append(
                    f"- Subject: {hdrs.get('Subject', '(no subject)')}\n"
                    f"  From: {hdrs.get('From', '')} | Date: {hdrs.get('Date', '')}\n"
                    f"  Snippet: {full.get('snippet', '')}"
                )
            return "\n\n".join(out)

        if name == "google_gmail_draft":
            msg = EmailMessage()
            msg["To"] = str(args.get("to", ""))
            msg["Subject"] = str(args.get("subject", ""))
            msg.set_content(str(args.get("body", "")))
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
            svc = _get_service("gmail", "v1")
            draft = svc.users().drafts().create(userId="me", body={"message": {"raw": raw}}).execute()
            return f"Saved Gmail draft (ID: {draft.get('id', '')}) to {args.get('to')}."

        if name == "google_calendar_list":
            from datetime import datetime, timezone

            limit = max(1, min(25, int(args.get("max_results") or 10)))
            svc = _get_service("calendar", "v3")
            now_iso = datetime.now(timezone.utc).isoformat()
            res = svc.events().list(
                calendarId="primary",
                timeMin=now_iso,
                maxResults=limit,
                singleEvents=True,
                orderBy="startTime",
            ).execute()
            events = res.get("items") or []
            if not events:
                return "No upcoming Google Calendar events."
            lines = []
            for ev in events:
                start = ev.get("start", {}).get("dateTime") or ev.get("start", {}).get("date")
                lines.append(f"- {start}: {ev.get('summary', '(no title)')}")
            return "\n".join(lines)

        if name == "google_calendar_create":
            svc = _get_service("calendar", "v3")
            body = {
                "summary": str(args.get("summary", "New Event")),
                "description": str(args.get("description", "")),
                "start": {"dateTime": str(args.get("start_iso", ""))},
                "end": {"dateTime": str(args.get("end_iso", ""))},
            }
            ev = svc.events().insert(calendarId="primary", body=body).execute()
            return f"Created Calendar event '{ev.get('summary')}'\nLink: {ev.get('htmlLink', '')}"

        return f"Unknown Google tool: {name}"
    except Exception as exc:
        return f"Google Workspace error: {exc}"
