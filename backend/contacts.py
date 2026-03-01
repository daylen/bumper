"""Resolve iMessage handles to display names via the macOS AddressBook database."""

import glob
import re
import sqlite3
from pathlib import Path


def _display_name(first: str | None, last: str | None, nick: str | None, org: str | None) -> str | None:
    if first or last:
        return " ".join(p for p in (first, last) if p)
    if nick:
        return nick
    if org:
        return org
    return None


def _normalize_phone(raw: str) -> str:
    """Strip non-digits, return last 10 digits for matching."""
    digits = re.sub(r"\D", "", raw)
    return digits[-10:] if len(digits) >= 10 else digits


def build_contact_map(handles: list[str]) -> dict[str, str]:
    """Given iMessage handle IDs (phone numbers / emails), return handle → display name."""
    if not handles:
        return {}

    ab_pattern = str(Path.home() / "Library/Application Support/AddressBook/Sources/*/AddressBook-v22.abcddb")
    db_paths = glob.glob(ab_pattern)
    if not db_paths:
        return {}

    # Separate handles into phones vs emails
    phone_handles: dict[str, str] = {}  # normalized → original handle
    email_handles: dict[str, str] = {}  # lowered   → original handle

    for h in handles:
        if "@" in h:
            email_handles[h.lower()] = h
        else:
            norm = _normalize_phone(h)
            if norm:
                phone_handles[norm] = h

    result: dict[str, str] = {}

    for db_path in db_paths:
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        except sqlite3.OperationalError:
            continue

        try:
            # Phone lookup
            if phone_handles:
                try:
                    rows = conn.execute(
                        "SELECT p.ZFULLNUMBER, r.ZFIRSTNAME, r.ZLASTNAME, r.ZNICKNAME, r.ZORGANIZATION "
                        "FROM ZABCDPHONENUMBER p "
                        "JOIN ZABCDRECORD r ON p.ZOWNER = r.Z_PK"
                    ).fetchall()
                    for full_number, first, last, nick, org in rows:
                        if not full_number:
                            continue
                        norm = _normalize_phone(full_number)
                        if norm in phone_handles:
                            name = _display_name(first, last, nick, org)
                            if name:
                                result[phone_handles[norm]] = name
                except sqlite3.OperationalError:
                    pass

            # Email lookup
            if email_handles:
                try:
                    rows = conn.execute(
                        "SELECT e.ZADDRESS, r.ZFIRSTNAME, r.ZLASTNAME, r.ZNICKNAME, r.ZORGANIZATION "
                        "FROM ZABCDEMAILADDRESS e "
                        "JOIN ZABCDRECORD r ON e.ZOWNER = r.Z_PK"
                    ).fetchall()
                    for address, first, last, nick, org in rows:
                        if not address:
                            continue
                        if address.lower() in email_handles:
                            name = _display_name(first, last, nick, org)
                            if name:
                                result[email_handles[address.lower()]] = name
                except sqlite3.OperationalError:
                    pass
        finally:
            conn.close()

    return result


def build_handle_groups(handles: list[dict]) -> list[list[dict]]:
    """Group handle dicts by resolved contact name.

    Each input dict must have at least 'handle_id' and 'phone_or_email'.
    Returns a list of groups. Handles that don't resolve to a name are
    returned as singleton groups.
    """
    contact_map = build_contact_map([h["phone_or_email"] for h in handles])

    from collections import defaultdict
    named_groups: dict[str, list[dict]] = defaultdict(list)
    unnamed: list[list[dict]] = []

    for h in handles:
        name = contact_map.get(h["phone_or_email"])
        if name:
            h["_resolved_name"] = name
            named_groups[name].append(h)
        else:
            unnamed.append([h])

    return list(named_groups.values()) + unnamed
