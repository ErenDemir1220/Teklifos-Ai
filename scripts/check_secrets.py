"""Fail CI when source files contain likely hard-coded credentials.

The scanner intentionally prints only file locations and rule names. It never
prints the candidate value.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_TEXT_BYTES = 2 * 1024 * 1024

SKIPPED_NAMES = {
    "package-lock.json",
}
SKIPPED_SUFFIXES = {
    ".jpeg",
    ".jpg",
    ".pdf",
    ".png",
    ".pptx",
    ".pyc",
    ".webp",
}
SAFE_MARKERS = {
    "change-me",
    "development",
    "dummy",
    "example",
    "fake",
    "invalid",
    "local-only",
    "not-a-secret",
    "placeholder",
    "test-only",
    "your-",
    "yerel-",
}

ASSIGNMENT_PATTERN = re.compile(
    r"""(?ix)
    ["']?
    [a-z0-9_]*
    (?:password|passwd|secret|token|api[_-]?key|private[_-]?key)
    [a-z0-9_]*
    ["']?
    \s*[:=]\s*
    (?P<quote>["'])
    (?P<value>[^"'\r\n]{16,})
    (?P=quote)
    """
)
BEARER_PATTERN = re.compile(
    r"(?i)\bbearer\s+(?P<value>[a-z0-9._~+/=-]{20,})"
)
KNOWN_TOKEN_PATTERNS = (
    ("GitHub token", re.compile(r"\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)


def repository_files() -> list[Path]:
    result = subprocess.run(
        [
            "git",
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return [
        ROOT / raw.decode("utf-8", errors="surrogateescape")
        for raw in result.stdout.split(b"\0")
        if raw
    ]


def is_explicit_example(path: Path) -> bool:
    lowered = path.name.lower()
    return lowered == ".env.example" or lowered.endswith(".env.example")


def candidate_is_safe(value: str) -> bool:
    lowered = value.strip().lower()
    return any(marker in lowered for marker in SAFE_MARKERS)


def findings_for(path: Path) -> list[tuple[int, str]]:
    if (
        not path.is_file()
        or path.name in SKIPPED_NAMES
        or path.suffix.lower() in SKIPPED_SUFFIXES
        or is_explicit_example(path)
    ):
        return []

    raw = path.read_bytes()
    if len(raw) > MAX_TEXT_BYTES or b"\0" in raw:
        return []
    text = raw.decode("utf-8", errors="replace")
    findings: list[tuple[int, str]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if "secret-scan: allow" in line:
            continue
        for match in ASSIGNMENT_PATTERN.finditer(line):
            if not candidate_is_safe(match.group("value")):
                findings.append((line_number, "credential assignment"))
        for match in BEARER_PATTERN.finditer(line):
            if not candidate_is_safe(match.group("value")):
                findings.append((line_number, "Bearer token"))
        for name, pattern in KNOWN_TOKEN_PATTERNS:
            if pattern.search(line):
                findings.append((line_number, name))
    return findings


def main() -> int:
    findings: list[tuple[str, int, str]] = []
    for path in repository_files():
        for line_number, rule in findings_for(path):
            findings.append(
                (path.relative_to(ROOT).as_posix(), line_number, rule)
            )

    if findings:
        print("Olasi sabit secret degerleri bulundu:", file=sys.stderr)
        for relative_path, line_number, rule in findings:
            print(
                f"- {relative_path}:{line_number} ({rule})",
                file=sys.stderr,
            )
        print(
            "Degeri kaynaga yazmak yerine environment degiskeni kullanin.",
            file=sys.stderr,
        )
        return 1

    print("Current-tree secret kontrolu basarili.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
