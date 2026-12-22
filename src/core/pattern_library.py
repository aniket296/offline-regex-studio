"""Curated offline regex pattern cookbook and persistent user snippet vault."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Optional

from src.models.regex_models import SavedPattern
from src.utils.config import atomic_write_json, get_user_patterns_path


BUILTIN_PATTERNS: tuple[SavedPattern, ...] = (
    SavedPattern(
        pattern_id="builtin-access-log",
        name="Apache / Nginx Access Log",
        category="Logs & Ops",
        pattern=(
            r'^(?P<ip>\d{1,3}(?:\.\d{1,3}){3})\s+\S+\s+\S+\s+\[(?P<timestamp>[^\]]+)\]\s+'
            r'"(?P<method>GET|POST|PUT|DELETE|PATCH|HEAD)\s+(?P<path>\S+)\s+HTTP/[\d.]+"\s+'
            r'(?P<status>\d{3})\s+(?P<bytes>\d+)'
        ),
        flags="m",
        description="Extracts IP, timestamp, HTTP method, path, status code, and byte size from web access logs.",
        sample_text=(
            '192.168.1.42 - - [22/Dec/2026:10:15:32 +0000] "GET /api/v2/orders?limit=25 HTTP/1.1" 200 4821\n'
            '10.0.4.18 - - [22/Dec/2026:10:15:34 +0000] "POST /api/v2/auth/token HTTP/1.1" 401 312\n'
            '172.16.0.9 - - [22/Dec/2026:10:15:39 +0000] "DELETE /api/v2/sessions/9821 HTTP/1.1" 204 0\n'
            'invalid-log-line without standard formatting\n'
            '203.0.113.77 - - [22/Dec/2026:10:16:01 +0000] "PUT /api/v2/users/42 HTTP/2.0" 200 1094'
        ),
        replacement=r"[\g<status>] \g<method> \g<path> (from \g<ip>, \g<bytes>B)",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-email",
        name="Email Address",
        category="Web & Auth",
        pattern=r"(?P<user>[\w.%+-]+)@(?P<domain>[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
        flags="im",
        description="Matches standard email addresses with named `user` and `domain` capture groups.",
        sample_text=(
            "Contact security@acme-corp.io or dev.ops+alerts@sub.example.com for escalation.\n"
            "Invalid samples: user@, @nodomain.org, plain-text-without-at\n"
            "Support desk: helpdesk_01@enterprise.co.uk"
        ),
        replacement=r"\g<user> [AT] \g<domain>",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-ipv4",
        name="IPv4 Address (Strict 0-255)",
        category="Networking",
        pattern=r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b",
        flags="m",
        description="Matches valid IPv4 addresses while rejecting out-of-range octets (>255).",
        sample_text=(
            "Gateway: 192.168.0.1 | DNS: 8.8.8.8 | Broadcast: 255.255.255.255\n"
            "Loopback: 127.0.0.1 | Rejected: 256.10.0.1 and 999.999.999.999"
        ),
        replacement="[REDACTED_IP]",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-iso8601",
        name="ISO-8601 Timestamp",
        category="Date & Time",
        pattern=(
            r"(?P<date>\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))"
            r"T(?P<time>(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?)"
            r"(?P<tz>Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)?"
        ),
        flags="m",
        description="Matches ISO-8601 timestamps (YYYY-MM-DDTHH:MM:SS) with optional fractional seconds and timezone.",
        sample_text=(
            "2026-12-22T14:30:05Z  INFO  Deployment started\n"
            "2026-12-22T19:45:12.450+05:30  WARN  Retry attempt #2\n"
            "2026-13-99T25:99:00Z  INVALID DATE"
        ),
        replacement=r"\g<date> \g<time>",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-semver",
        name="Semantic Version (SemVer 2.0)",
        category="DevOps & Packaging",
        pattern=(
            r"\bv?(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
            r"(?:-(?P<prerelease>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
            r"(?:\+(?P<build>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?\b"
        ),
        flags="m",
        description="Extracts SemVer 2.0 version strings into named major, minor, patch, prerelease, and build groups.",
        sample_text=(
            "Release tags: v1.0.0, 2.14.3-beta.1+exp.sha.5114f85, 0.9.12-rc.2\n"
            "Invalid: v01.2.3, 1.2, latest"
        ),
        replacement=r"major=\g<major> minor=\g<minor> patch=\g<patch>",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-uuid-v4",
        name="UUID v4",
        category="Identifiers",
        pattern=r"\b[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b",
        flags="im",
        description="Matches RFC 4122 Version 4 UUIDs (case-insensitive).",
        sample_text=(
            "request_id=550e8400-e29b-41d4-a716-446655440000\n"
            "trace_id=9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d\n"
            "not_v4=550e8400-e29b-11d4-a716-446655440000"
        ),
        replacement="<UUID>",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-jwt",
        name="JWT Token",
        category="Security & Auth",
        pattern=r"\b(?P<header>eyJ[A-Za-z0-9_-]+)\.(?P<payload>eyJ[A-Za-z0-9_-]+)\.(?P<signature>[A-Za-z0-9_-]{10,})\b",
        flags="m",
        description="Detects JSON Web Tokens (header.payload.signature) for secret scanning and log redaction.",
        sample_text=(
            "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
            "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkFsaWNlIn0."
            "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c\n"
            "Plain text token: abc.def.ghi"
        ),
        replacement="Bearer [REDACTED_JWT]",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-url",
        name="HTTP / HTTPS URL",
        category="Web & Auth",
        pattern=r"(?P<scheme>https?)://(?P<host>[A-Za-z0-9.-]+(?::\d{1,5})?)(?P<path>/[^\s\"'<>]*)?",
        flags="im",
        description="Matches HTTP/HTTPS URLs with named scheme, host, and optional path/query groups.",
        sample_text=(
            "Docs: https://docs.internal.local:8443/api/v1/search?q=regex#top\n"
            "Legacy: http://10.0.0.5/status\n"
            "FTP ignored: ftp://files.example.com/archive.zip"
        ),
        replacement=r"\g<scheme>://\g<host>",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-windows-path",
        name="Windows File Path",
        category="System & OS",
        pattern=r"(?P<drive>[A-Za-z]):\\(?:[^\\/:*?\"<>|\r\n]+\\)*[^\\/:*?\"<>|\r\n]*",
        flags="m",
        description="Matches standard Windows drive paths (e.g., C:\\Program Files\\App\\config.json).",
        sample_text=(
            r"Config loaded from C:\Users\Analyst\Documents\audit_2026.csv" + "\n"
            r"Executable: D:\Builds\OfflineRegexStudio\OfflineRegexStudio.exe" + "\n"
            "Unix path ignored: /var/log/syslog"
        ),
        replacement=r"\g<drive>:\[REDACTED_PATH]",
        builtin=True,
    ),
    SavedPattern(
        pattern_id="builtin-redos-demo",
        name="ReDoS Demo Pattern (Educational)",
        category="Security & ReDoS",
        pattern=r"(a+)+$",
        flags="m",
        description=(
            "Educational catastrophic backtracking demo. Inspect the Explainer & ReDoS tab "
            "to see HIGH-risk nested quantifier diagnostics and atomic/possessive mitigations."
        ),
        sample_text=(
            "aaaaaaaaaa\n"
            "aaaaaaaaaaaa!\n"
            "Try changing the pattern to (?>a+)+$ or a++$ to eliminate backtracking."
        ),
        replacement="",
        builtin=True,
    ),
)


class PatternLibrary:
    """Manages built-in cookbook presets and persistent user-saved regex patterns."""

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        self._storage_path = storage_path if storage_path is not None else get_user_patterns_path()
        self._user_patterns: list[SavedPattern] = []
        self._load_user_patterns()

    @property
    def storage_path(self) -> Path:
        return self._storage_path

    def _load_user_patterns(self) -> None:
        if not self._storage_path.exists():
            self._user_patterns = []
            return
        try:
            raw = json.loads(self._storage_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                self._user_patterns = [
                    SavedPattern.from_dict({**item, "builtin": False})
                    for item in raw
                    if isinstance(item, dict)
                ]
            else:
                self._user_patterns = []
        except (OSError, json.JSONDecodeError):
            self._user_patterns = []

    def _persist_user_patterns(self) -> None:
        payload = [p.to_dict() for p in self._user_patterns]
        atomic_write_json(self._storage_path, payload)

    def list_all(self) -> list[SavedPattern]:
        """Return all built-in cookbook presets followed by user-saved patterns."""
        return list(BUILTIN_PATTERNS) + list(self._user_patterns)

    def get_by_id(self, pattern_id: str) -> Optional[SavedPattern]:
        for item in self.list_all():
            if item.pattern_id == pattern_id:
                return item
        return None

    def get_default_preset(self) -> SavedPattern:
        """Return the initial preset loaded on studio launch."""
        return BUILTIN_PATTERNS[0]

    def save_user_pattern(
        self,
        name: str,
        pattern: str,
        category: str = "Custom",
        flags: str = "m",
        description: str = "",
        sample_text: str = "",
        replacement: str = "",
        pattern_id: Optional[str] = None,
    ) -> SavedPattern:
        """Create or update a user-saved pattern and persist atomically to disk."""
        pid = pattern_id or f"user-{uuid.uuid4().hex[:8]}"
        entry = SavedPattern(
            pattern_id=pid,
            name=name.strip() or "Untitled Pattern",
            category=category.strip() or "Custom",
            pattern=pattern,
            flags=flags,
            description=description.strip(),
            sample_text=sample_text,
            replacement=replacement,
            builtin=False,
        )
        for idx, existing in enumerate(self._user_patterns):
            if existing.pattern_id == pid:
                self._user_patterns[idx] = entry
                self._persist_user_patterns()
                return entry

        self._user_patterns.append(entry)
        self._persist_user_patterns()
        return entry

    def delete_user_pattern(self, pattern_id: str) -> bool:
        """Delete a user-saved pattern by ID. Built-in presets cannot be deleted."""
        before = len(self._user_patterns)
        self._user_patterns = [p for p in self._user_patterns if p.pattern_id != pattern_id]
        if len(self._user_patterns) < before:
            self._persist_user_patterns()
            return True
        return False

    def search(self, query: str) -> list[SavedPattern]:
        """Case-insensitive search across name, category, description, and pattern text."""
        q = (query or "").strip().lower()
        all_items = self.list_all()
        if not q:
            return all_items
        return [
            item
            for item in all_items
            if q in item.name.lower()
            or q in item.category.lower()
            or q in item.description.lower()
            or q in item.pattern.lower()
        ]
