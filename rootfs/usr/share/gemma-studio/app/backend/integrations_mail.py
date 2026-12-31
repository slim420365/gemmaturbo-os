"""Multi-Account Universal Email Integration (IMAP + SMTP — stdlib only, zero extra bloat).

Supports unlimited linked email accounts across Hotmail/Outlook, Gmail (App Password),
Yahoo, iCloud, Zoho, Fastmail, Proton Bridge, and custom business domains.
Credentials are stored locally in ~/.local/share/gemma-studio/mail_accounts.json with 0600 permissions.
"""
from __future__ import annotations

import email
import email.header
import email.message
import email.utils
import imaplib
import json
import os
import re
import smtplib
import ssl
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(Path.home() / ".local" / "share" / "gemma-studio")))
ACCOUNTS_FILE = DATA_DIR / "mail_accounts.json"

PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "hotmail": {
        "name": "Hotmail / Outlook.com / Live",
        "imap_host": "outlook.office365.com",
        "imap_port": 993,
        "smtp_host": "smtp-mail.outlook.com",
        "smtp_port": 587,
        "use_ssl": True,
    },
    "gmail": {
        "name": "Gmail (App Password)",
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "use_ssl": True,
    },
    "yahoo": {
        "name": "Yahoo Mail",
        "imap_host": "imap.mail.yahoo.com",
        "imap_port": 993,
        "smtp_host": "smtp.mail.yahoo.com",
        "smtp_port": 587,
        "use_ssl": True,
    },
    "icloud": {
        "name": "iCloud Mail",
        "imap_host": "imap.mail.me.com",
        "imap_port": 993,
        "smtp_host": "smtp.mail.me.com",
        "smtp_port": 587,
        "use_ssl": True,
    },
    "zoho": {
        "name": "Zoho Mail",
        "imap_host": "imap.zoho.com",
        "imap_port": 993,
        "smtp_host": "smtp.zoho.com",
        "smtp_port": 587,
        "use_ssl": True,
    },
    "fastmail": {
        "name": "Fastmail",
        "imap_host": "imap.fastmail.com",
        "imap_port": 993,
        "smtp_host": "smtp.fastmail.com",
        "smtp_port": 587,
        "use_ssl": True,
    },
    "proton": {
        "name": "Proton Mail Bridge (Local)",
        "imap_host": "127.0.0.1",
        "imap_port": 1143,
        "smtp_host": "127.0.0.1",
        "smtp_port": 1025,
        "use_ssl": False,
    },
    "custom": {
        "name": "Custom Business / Domain IMAP+SMTP",
        "imap_host": "",
        "imap_port": 993,
        "smtp_host": "",
        "smtp_port": 587,
        "use_ssl": True,
    },
}


def _accounts_path() -> Path:
    d = Path(os.environ.get("GEMMA_STUDIO_DATA_DIR", str(DATA_DIR)))
    d.mkdir(parents=True, exist_ok=True)
    return d / "mail_accounts.json"


def _load_accounts_raw() -> list[dict[str, Any]]:
    p = _accounts_path()
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_accounts_raw(accounts: list[dict[str, Any]]) -> None:
    p = _accounts_path()
    p.write_text(json.dumps(accounts, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


def list_accounts_public() -> list[dict[str, Any]]:
    out = []
    for a in _load_accounts_raw():
        out.append({
            "id": a["id"],
            "label": a.get("label") or a.get("email", ""),
            "email": a.get("email", ""),
            "provider": a.get("provider", "custom"),
            "imap_host": a.get("imap_host", ""),
            "imap_port": a.get("imap_port", 993),
            "smtp_host": a.get("smtp_host", ""),
            "smtp_port": a.get("smtp_port", 587),
            "use_ssl": bool(a.get("use_ssl", True)),
            "has_password": bool(a.get("password")),
        })
    return out


def upsert_account(payload: dict[str, Any]) -> dict[str, Any]:
    provider = str(payload.get("provider") or "custom").strip().lower()
    preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["custom"])
    email_addr = str(payload.get("email") or "").strip()
    if not email_addr or "@" not in email_addr:
        raise ValueError("A valid email address is required.")

    password = str(payload.get("password") or "").strip()
    accounts = _load_accounts_raw()
    existing_idx = next((i for i, a in enumerate(accounts) if a.get("email", "").lower() == email_addr.lower() or (payload.get("id") and a.get("id") == payload.get("id"))), None)

    if existing_idx is not None and not password:
        password = accounts[existing_idx].get("password", "")
    if not password:
        raise ValueError("An account password or App Password is required.")

    rec = {
        "id": accounts[existing_idx]["id"] if existing_idx is not None else uuid.uuid4().hex[:10],
        "label": str(payload.get("label") or email_addr).strip(),
        "email": email_addr,
        "username": str(payload.get("username") or email_addr).strip(),
        "password": password,
        "provider": provider,
        "imap_host": str(payload.get("imap_host") or preset["imap_host"]).strip(),
        "imap_port": int(payload.get("imap_port") or preset["imap_port"] or 993),
        "smtp_host": str(payload.get("smtp_host") or preset["smtp_host"]).strip(),
        "smtp_port": int(payload.get("smtp_port") or preset["smtp_port"] or 587),
        "use_ssl": bool(payload.get("use_ssl", preset["use_ssl"])),
    }
    if not rec["imap_host"]:
        raise ValueError("IMAP host is required.")

    if existing_idx is not None:
        accounts[existing_idx] = rec
    else:
        accounts.append(rec)
    _save_accounts_raw(accounts)
    return {k: v for k, v in rec.items() if k != "password"}


def delete_account(account_id: str) -> bool:
    accounts = _load_accounts_raw()
    kept = [a for a in accounts if a.get("id") != account_id]
    if len(kept) == len(accounts):
        return False
    _save_accounts_raw(kept)
    return True


def _find_account(selector: str = "") -> list[dict[str, Any]]:
    accounts = _load_accounts_raw()
    if not selector or selector.strip().lower() in ("all", "*"):
        return accounts
    q = selector.strip().lower()
    matches = [
        a for a in accounts
        if q == a.get("id", "").lower()
        or q == a.get("email", "").lower()
        or q in a.get("label", "").lower()
        or q in a.get("email", "").lower()
        or q == a.get("provider", "").lower()
    ]
    return matches


def _connect_imap(acct: dict[str, Any], timeout: float = 15.0) -> imaplib.IMAP4:
    host = acct["imap_host"]
    port = int(acct.get("imap_port", 993))
    if acct.get("use_ssl", True) and port != 1143:
        conn: imaplib.IMAP4 = imaplib.IMAP4_SSL(host, port, timeout=timeout)
    else:
        conn = imaplib.IMAP4(host, port, timeout=timeout)
        try:
            conn.starttls(ssl_context=ssl.create_default_context())
        except Exception:
            pass
    conn.login(acct.get("username") or acct["email"], acct["password"])
    return conn


def _resolve_folder(conn: imaplib.IMAP4, logical: str) -> str:
    want = (logical or "INBOX").strip()
    upper = want.upper()
    if upper == "INBOX":
        return "INBOX"
    candidates_map = {
        "SENT": ["Sent", "Sent Items", "Sent Messages", "[Gmail]/Sent Mail", "INBOX.Sent"],
        "OUTBOX": ["Outbox", "Sent", "Sent Items", "[Gmail]/Sent Mail"],
        "TRASH": ["Trash", "Deleted", "Deleted Items", "[Gmail]/Trash", "INBOX.Trash"],
        "ARCHIVE": ["Archive", "[Gmail]/All Mail", "All Mail", "INBOX.Archive"],
        "SPAM": ["Junk", "Junk Email", "Spam", "[Gmail]/Spam"],
    }
    candidates = candidates_map.get(upper, [want])
    try:
        typ, data = conn.list()
        if typ == "OK" and data:
            available = []
            for raw in data:
                line = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
                m = re.search(r'"([^"]+)"\s*$|([^\s]+)\s*$', line)
                if m:
                    available.append(m.group(1) or m.group(2))
            avail_lower = {f.lower(): f for f in available}
            for c in candidates:
                if c.lower() in avail_lower:
                    return avail_lower[c.lower()]
    except Exception:
        pass
    return candidates[0]


def _decode_hdr(val: str | None) -> str:
    if not val:
        return ""
    parts = email.header.decode_header(val)
    out = []
    for chunk, enc in parts:
        if isinstance(chunk, bytes):
            out.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            out.append(str(chunk))
    return "".join(out).strip()


def _extract_body(msg: email.message.Message, max_chars: int = 4500) -> str:
    text_part = ""
    html_part = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if "attachment" in disp.lower():
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if ctype == "text/plain" and not text_part:
                text_part = decoded
            elif ctype == "text/html" and not html_part:
                html_part = decoded
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if msg.get_content_type() == "text/html":
                html_part = decoded
            else:
                text_part = decoded

    body = text_part.strip()
    if not body and html_part:
        cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html_part, flags=re.S | re.I)
        body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cleaned)).strip()
    return (body[:max_chars] + " ...[truncated]") if len(body) > max_chars else (body or "(No readable body)")


def test_account_connection(account_id: str) -> dict[str, Any]:
    matches = _find_account(account_id)
    if not matches:
        return {"ok": False, "error": "Email account not found."}
    acct = matches[0]
    try:
        conn = _connect_imap(acct)
        try:
            typ, count_data = conn.select("INBOX", readonly=True)
            total = int(count_data[0].decode()) if typ == "OK" and count_data and count_data[0] else 0
            return {
                "ok": True,
                "email": acct["email"],
                "label": acct["label"],
                "inbox_count": total,
                "message": f"Connected to {acct['email']} ({total} messages in INBOX).",
            }
        finally:
            try:
                conn.logout()
            except Exception:
                pass
    except Exception as exc:
        return {"ok": False, "email": acct["email"], "error": f"IMAP login failed: {exc}"}


# ---- 6 Smart Zero-Preload Tool Definitions ----

MAIL_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "id": "mail_list_accounts",
        "label": "List Linked Email Accounts",
        "name": "List Linked Email Accounts",
        "category": "mail",
        "description": "List all linked email accounts (Hotmail, Outlook, Gmail, Yahoo, iCloud, custom domains) available for searching, reading, subscription scanning, and cleanup.",
        "schema": {
            "type": "function",
            "function": {
                "name": "mail_list_accounts",
                "description": "List all user-linked email accounts (Hotmail/Outlook, Gmail, Yahoo, iCloud, custom IMAP/SMTP).",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        },
    },
    {
        "id": "mail_search",
        "label": "Search Multi-Inbox Emails",
        "name": "Search Multi-Inbox Emails",
        "category": "mail",
        "description": "Search emails across one linked account or ALL linked accounts (INBOX, SENT/OUTBOX, ARCHIVE, TRASH) by keyword, sender, or unread status.",
        "schema": {
            "type": "function",
            "function": {
                "name": "mail_search",
                "description": "Search messages across one or all linked email accounts (INBOX, SENT, OUTBOX, ARCHIVE, TRASH).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "account": {"type": "string", "description": "Account email, label, provider, or 'all' (default 'all')."},
                        "folder": {"type": "string", "description": "Folder name: INBOX, SENT, OUTBOX, ARCHIVE, TRASH, or SPAM (default INBOX)."},
                        "query": {"type": "string", "description": "Optional subject/text keyword filter."},
                        "sender": {"type": "string", "description": "Optional From sender email/domain filter."},
                        "unread_only": {"type": "boolean", "description": "If true, return only unread messages."},
                        "limit": {"type": "integer", "description": "Max messages per account (default 15, max 40)."},
                    },
                    "required": [],
                },
            },
        },
    },
    {
        "id": "mail_read_message",
        "label": "Read Email Message",
        "name": "Read Full Email Message",
        "category": "mail",
        "description": "Read the full body, headers, and List-Unsubscribe links of a specific email by account and UID.",
        "schema": {
            "type": "function",
            "function": {
                "name": "mail_read_message",
                "description": "Read full email body and headers (including List-Unsubscribe) by account and UID.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "account": {"type": "string", "description": "Account email, label, or ID."},
                        "uid": {"type": "string", "description": "Message UID from mail_search."},
                        "folder": {"type": "string", "description": "Folder name (default INBOX)."},
                    },
                    "required": ["account", "uid"],
                },
            },
        },
    },
    {
        "id": "mail_scan_subscriptions",
        "label": "Scan Email Subscriptions",
        "name": "Scan Email Subscriptions & Newsletters",
        "category": "mail",
        "description": "Scan recent inbox messages across one or ALL linked email accounts to identify newsletters, mailing lists, and recurring promotional senders along with their List-Unsubscribe links.",
        "schema": {
            "type": "function",
            "function": {
                "name": "mail_scan_subscriptions",
                "description": "Scan one or all linked email inboxes for newsletters/subscriptions and return grouped senders + unsubscribe links.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "account": {"type": "string", "description": "Account email, label, or 'all' (default 'all')."},
                        "sample_size": {"type": "integer", "description": "How many recent emails per account to scan (default 80, max 200)."},
                    },
                    "required": [],
                },
            },
        },
    },
    {
        "id": "mail_cleanup_messages",
        "label": "Clean Up / Trash Emails",
        "name": "Clean Up / Trash / Archive Emails",
        "category": "mail",
        "description": "Clean up unwanted emails in a linked account by sender or UID list: move to Trash, Archive, mark as read, or permanently delete.",
        "schema": {
            "type": "function",
            "function": {
                "name": "mail_cleanup_messages",
                "description": "Move emails to Trash, Archive, mark read, or permanently delete by sender or UID list.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "account": {"type": "string", "description": "Account email, label, or ID."},
                        "action": {"type": "string", "description": "'trash' (default, safe), 'archive', 'mark_read', or 'delete_permanent'."},
                        "folder": {"type": "string", "description": "Source folder (default INBOX)."},
                        "sender": {"type": "string", "description": "Match all messages from this sender address or domain."},
                        "uids": {"type": "array", "items": {"type": "string"}, "description": "Specific message UIDs to act on."},
                        "max_count": {"type": "integer", "description": "Safety cap on number of messages modified per call (default 50, max 200)."},
                    },
                    "required": ["account"],
                },
            },
        },
    },
    {
        "id": "mail_send",
        "label": "Send Email (SMTP)",
        "name": "Send Email via Linked Account",
        "category": "mail",
        "description": "Send an email (or mailto unsubscribe request) from any linked Hotmail, Outlook, Gmail, Yahoo, iCloud, or business email account via SMTP.",
        "schema": {
            "type": "function",
            "function": {
                "name": "mail_send",
                "description": "Send an email from a linked account via SMTP.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "account": {"type": "string", "description": "Linked account email, label, or ID to send from."},
                        "to": {"type": "string", "description": "Recipient email address."},
                        "subject": {"type": "string", "description": "Email subject line."},
                        "body": {"type": "string", "description": "Plain-text email body."},
                    },
                    "required": ["account", "to", "subject", "body"],
                },
            },
        },
    },
]

MAIL_TOOL_IDS = {t["id"] for t in MAIL_TOOL_DEFINITIONS}


def _search_account(acct: dict[str, Any], folder: str, query: str, sender: str, unread_only: bool, limit: int) -> list[dict[str, Any]]:
    conn = _connect_imap(acct)
    try:
        real_folder = _resolve_folder(conn, folder)
        typ, _ = conn.select(f'"{real_folder}"', readonly=True)
        if typ != "OK":
            typ, _ = conn.select(real_folder, readonly=True)
        if typ != "OK":
            return [{"account": acct["email"], "error": f"Could not open folder {real_folder}"}]

        criteria: list[str] = []
        if unread_only:
            criteria.append("UNSEEN")
        if sender:
            criteria.append(f'FROM "{sender}"')
        if query:
            criteria.append(f'TEXT "{query}"')
        search_expr = " ".join(criteria) if criteria else "ALL"

        typ, data = conn.uid("search", None, search_expr)
        if typ != "OK" or not data or not data[0]:
            return []
        uids = data[0].split()[-limit:][::-1]
        results = []
        for u in uids:
            uid_s = u.decode() if isinstance(u, bytes) else str(u)
            ftyp, fdata = conn.uid("fetch", uid_s, "(BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE LIST-UNSUBSCRIBE)])")
            if ftyp != "OK" or not fdata or not isinstance(fdata[0], tuple):
                continue
            hdr = email.message_from_bytes(fdata[0][1])
            results.append({
                "account": acct["email"],
                "label": acct["label"],
                "folder": real_folder,
                "uid": uid_s,
                "from": _decode_hdr(hdr.get("From")),
                "to": _decode_hdr(hdr.get("To")),
                "subject": _decode_hdr(hdr.get("Subject")) or "(no subject)",
                "date": _decode_hdr(hdr.get("Date")),
                "has_unsubscribe": bool(hdr.get("List-Unsubscribe")),
            })
        return results
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def _scan_subscriptions_account(acct: dict[str, Any], sample_size: int) -> dict[str, Any]:
    conn = _connect_imap(acct)
    try:
        conn.select("INBOX", readonly=True)
        typ, data = conn.uid("search", None, "ALL")
        if typ != "OK" or not data or not data[0]:
            return {"account": acct["email"], "scanned": 0, "subscriptions": []}
        uids = data[0].split()[-sample_size:][::-1]
        counts: Counter[str] = Counter()
        unsub_map: dict[str, str] = {}
        sample_subj: dict[str, str] = {}

        for u in uids:
            uid_s = u.decode() if isinstance(u, bytes) else str(u)
            ftyp, fdata = conn.uid("fetch", uid_s, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT LIST-UNSUBSCRIBE)])")
            if ftyp != "OK" or not fdata or not isinstance(fdata[0], tuple):
                continue
            hdr = email.message_from_bytes(fdata[0][1])
            unsub = _decode_hdr(hdr.get("List-Unsubscribe"))
            frm = _decode_hdr(hdr.get("From"))
            _, addr = email.utils.parseaddr(frm)
            key = (addr or frm or "unknown").lower()
            if unsub or any(k in key for k in ("newsletter", "noreply", "no-reply", "promo", "marketing", "deals", "news@", "updates@")):
                counts[key] += 1
                if unsub and key not in unsub_map:
                    unsub_map[key] = unsub[:240]
                if key not in sample_subj:
                    sample_subj[key] = _decode_hdr(hdr.get("Subject"))[:100]

        subs = [
            {
                "sender": sender,
                "count": cnt,
                "sample_subject": sample_subj.get(sender, ""),
                "unsubscribe": unsub_map.get(sender, ""),
            }
            for sender, cnt in counts.most_common(30)
        ]
        return {"account": acct["email"], "label": acct["label"], "scanned": len(uids), "subscriptions": subs}
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def execute_mail_tool(name: str, arguments: dict[str, Any]) -> str:
    if name == "mail_list_accounts":
        accts = list_accounts_public()
        if not accts:
            return "No email accounts linked yet. Open Apps & Tools → Accounts & Cloud to add Hotmail, Outlook, Gmail, Yahoo, iCloud, or custom business accounts."
        return json.dumps({"accounts": accts}, indent=2)

    if name == "mail_search":
        accts = _find_account(str(arguments.get("account") or "all"))
        if not accts:
            return "No matching linked email accounts found. Link an account under Apps & Tools → Accounts & Cloud."
        folder = str(arguments.get("folder") or "INBOX")
        query = str(arguments.get("query") or "").strip()
        sender = str(arguments.get("sender") or "").strip()
        unread_only = bool(arguments.get("unread_only", False))
        limit = max(1, min(40, int(arguments.get("limit") or 15)))
        all_hits = []
        for a in accts:
            try:
                all_hits.extend(_search_account(a, folder, query, sender, unread_only, limit))
            except Exception as exc:
                all_hits.append({"account": a["email"], "error": str(exc)})
        return json.dumps({"count": len(all_hits), "messages": all_hits}, indent=2)

    if name == "mail_read_message":
        accts = _find_account(str(arguments.get("account") or ""))
        if not accts:
            return "Matching email account not found."
        acct = accts[0]
        uid = str(arguments.get("uid") or "").strip()
        folder = str(arguments.get("folder") or "INBOX")
        if not uid:
            return "Message UID is required."
        conn = _connect_imap(acct)
        try:
            real_folder = _resolve_folder(conn, folder)
            conn.select(f'"{real_folder}"', readonly=True)
            typ, data = conn.uid("fetch", uid, "(RFC822)")
            if typ != "OK" or not data or not isinstance(data[0], tuple):
                return f"Message UID {uid} not found in {real_folder}."
            msg = email.message_from_bytes(data[0][1])
            return json.dumps({
                "account": acct["email"],
                "folder": real_folder,
                "uid": uid,
                "from": _decode_hdr(msg.get("From")),
                "to": _decode_hdr(msg.get("To")),
                "subject": _decode_hdr(msg.get("Subject")),
                "date": _decode_hdr(msg.get("Date")),
                "list_unsubscribe": _decode_hdr(msg.get("List-Unsubscribe")),
                "body": _extract_body(msg),
            }, indent=2)
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    if name == "mail_scan_subscriptions":
        accts = _find_account(str(arguments.get("account") or "all"))
        if not accts:
            return "No linked email accounts found. Add one in Apps & Tools → Accounts & Cloud."
        sample = max(10, min(200, int(arguments.get("sample_size") or 80)))
        out = []
        for a in accts:
            try:
                out.append(_scan_subscriptions_account(a, sample))
            except Exception as exc:
                out.append({"account": a["email"], "error": str(exc)})
        return json.dumps({"results": out}, indent=2)

    if name == "mail_cleanup_messages":
        accts = _find_account(str(arguments.get("account") or ""))
        if not accts:
            return "Matching email account not found."
        acct = accts[0]
        action = str(arguments.get("action") or "trash").strip().lower()
        folder = str(arguments.get("folder") or "INBOX")
        sender = str(arguments.get("sender") or "").strip()
        uids_in = [str(u).strip() for u in (arguments.get("uids") or []) if str(u).strip()]
        max_count = max(1, min(200, int(arguments.get("max_count") or 50)))

        if not sender and not uids_in:
            return "Specify either 'sender' or 'uids' to clean up messages."

        conn = _connect_imap(acct)
        try:
            real_folder = _resolve_folder(conn, folder)
            conn.select(f'"{real_folder}"', readonly=False)
            target_uids = list(uids_in)
            if sender:
                typ, data = conn.uid("search", None, f'FROM "{sender}"')
                if typ == "OK" and data and data[0]:
                    target_uids = [u.decode() if isinstance(u, bytes) else str(u) for u in data[0].split()]
            target_uids = target_uids[:max_count]
            if not target_uids:
                return f"No matching messages found in {acct['email']} ({real_folder})."

            uid_seq = ",".join(target_uids)
            if action == "mark_read":
                conn.uid("store", uid_seq, "+FLAGS", r"(\Seen)")
            elif action in ("trash", "archive"):
                dest = _resolve_folder(conn, "TRASH" if action == "trash" else "ARCHIVE")
                typ, _ = conn.uid("copy", uid_seq, f'"{dest}"')
                if typ == "OK":
                    conn.uid("store", uid_seq, "+FLAGS", r"(\Deleted)")
                    conn.expunge()
                else:
                    return f"Could not copy messages to {dest} on {acct['email']}."
            elif action == "delete_permanent":
                conn.uid("store", uid_seq, "+FLAGS", r"(\Deleted)")
                conn.expunge()
            else:
                return f"Unsupported action '{action}'. Use trash, archive, mark_read, or delete_permanent."

            return json.dumps({
                "ok": True,
                "account": acct["email"],
                "folder": real_folder,
                "action": action,
                "affected_count": len(target_uids),
            })
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    if name == "mail_send":
        accts = _find_account(str(arguments.get("account") or ""))
        if not accts:
            return "Matching linked email account not found."
        acct = accts[0]
        to_addr = str(arguments.get("to") or "").strip()
        subject = str(arguments.get("subject") or "").strip()
        body = str(arguments.get("body") or "").strip()
        if not to_addr or not subject:
            return "Recipient ('to') and 'subject' are required."

        msg = email.message.EmailMessage()
        msg["From"] = acct["email"]
        msg["To"] = to_addr
        msg["Subject"] = subject
        msg.set_content(body)

        host = acct.get("smtp_host")
        port = int(acct.get("smtp_port") or 587)
        if not host:
            return f"No SMTP server configured for {acct['email']}."
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=20) as smtp:
                smtp.login(acct.get("username") or acct["email"], acct["password"])
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=20) as smtp:
                smtp.ehlo()
                if port != 1025:
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                smtp.login(acct.get("username") or acct["email"], acct["password"])
                smtp.send_message(msg)
        return json.dumps({"ok": True, "from": acct["email"], "to": to_addr, "subject": subject})

    return f"Unknown mail tool: {name}"
