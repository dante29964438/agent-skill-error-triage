#!/usr/bin/env python3
"""Group error log lines into a triage report.

Reads a log file (or stdin), keeps error-level lines, normalizes volatile
parts of each message (ids, numbers, addresses) so repeats collapse into
one group, and reports each group with its count, first/last sighting,
sample evidence, a likely-cause hint, and a first safe fix to try.

Standard library only. Python 3.9+.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import OrderedDict
from dataclasses import dataclass, field

LEVELS = ("CRITICAL", "FATAL", "ERROR", "ERR", "WARNING", "WARN")
SEVERITY_RANK = {"CRITICAL": 0, "FATAL": 0, "ERROR": 1, "ERR": 1,
                 "WARNING": 2, "WARN": 2}

TIMESTAMP_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)"
)
LEVEL_RE = re.compile(r"\b(CRITICAL|FATAL|ERROR|ERR|WARNING|WARN)\b", re.I)
EXCEPTION_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9_]*(?:Error|Exception|Timeout|Refused|Failure))\b"
)

# (pattern, likely cause, first safe fix) -- checked in order, first match wins.
CAUSE_RULES = [
    (r"\b429\b|rate.?limit|too many requests",
     "Upstream rate limit reached",
     "Back off and retry later with jitter; check the quota/usage dashboard before raising volume."),
    (r"\b401\b|\b403\b|unauthorized|forbidden|invalid (?:token|credentials)|auth(?:entication)? failed",
     "Authentication or authorization failure",
     "Verify the credential is present, unexpired, and scoped for this operation; do not print the secret."),
    (r"connection refused|ECONNREFUSED|connection reset|broken pipe",
     "Target service unreachable or restarting",
     "Check the service is listening on the expected host/port before changing client code."),
    (r"timed? ?out|deadline exceeded|ETIMEDOUT",
     "Operation exceeded its time budget",
     "Measure where the time goes (network vs. server vs. payload size) before raising the timeout."),
    (r"\b404\b|not found|no such (?:file|key|record)",
     "Referenced resource does not exist",
     "Confirm the identifier and environment; a wrong id or wrong environment looks identical to a deletion."),
    (r"permission denied|EACCES|operation not permitted",
     "Insufficient filesystem or OS permissions",
     "Check ownership and mode of the path; prefer fixing ownership over widening permissions."),
    (r"no space left|disk (?:full|quota)|ENOSPC",
     "Disk or quota exhausted",
     "Free or rotate the largest safe files first; confirm what filled the disk before deleting logs."),
    (r"out of memory|OOM|killed process|memoryerror",
     "Memory limit exceeded",
     "Check peak usage and input size; stream or chunk the work instead of loading it all at once."),
    (r"validation|invalid (?:input|argument|value)|schema|malformed|parse error|JSONDecodeError",
     "Input failed validation or parsing",
     "Log the offending field (not the whole payload) and compare it with the expected schema."),
    (r"duplicate|already exists|unique constraint|conflict|\b409\b",
     "Uniqueness conflict with existing data",
     "Decide whether the operation should be idempotent (reuse) or rejected; do not silently overwrite."),
    (r"null|NoneType|undefined|attributeerror|keyerror|indexerror",
     "Code assumed a value that was absent",
     "Reproduce with the failing input and add a guard at the boundary where the value enters."),
    (r"\b5\d\d\b|internal server error|bad gateway|service unavailable",
     "Upstream server-side failure",
     "Check the upstream status/health first; retry only idempotent operations, with backoff."),
]

NORMALIZERS = [
    (re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"), "<uuid>"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b"), "<ip>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<email>"),
    (re.compile(r"https?://\S+"), "<url>"),
    (re.compile(r"(?:/[\w.\-]+)+/?"), "<path>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<hex>"),
    (re.compile(r"\b[0-9a-fA-F]{16,}\b"), "<hex>"),
    (re.compile(r"'[^']*'|\"[^\"]*\""), "<quoted>"),
    (re.compile(r"\b\d+(?:\.\d+)?\b"), "<n>"),
    (re.compile(r"\s+"), " "),
]


def normalize(message: str) -> str:
    """Replace volatile tokens so repeat errors share one signature."""
    text = TIMESTAMP_RE.sub("<time>", message)
    for pattern, replacement in NORMALIZERS:
        text = pattern.sub(replacement, text)
    return text.strip().lower()


@dataclass
class Group:
    signature: str
    level: str
    title: str
    count: int = 0
    first_seen: str | None = None
    last_seen: str | None = None
    samples: list = field(default_factory=list)
    likely_cause: str = "Unknown — needs investigation"
    first_safe_fix: str = "Reproduce with the smallest failing input and capture the full stack trace."

    @property
    def fingerprint(self) -> str:
        return hashlib.sha1(self.signature.encode("utf-8")).hexdigest()[:10]


def classify(message: str) -> tuple[str, str]:
    lowered = message.lower()
    for pattern, cause, fix in CAUSE_RULES:
        if re.search(pattern, lowered):
            return cause, fix
    return ("Unknown — needs investigation",
            "Reproduce with the smallest failing input and capture the full stack trace.")


def parse_line(line: str, include_warnings: bool) -> dict | None:
    level_match = LEVEL_RE.search(line)
    exception_match = EXCEPTION_RE.search(line)
    if level_match:
        level = level_match.group(1).upper()
        if level in ("WARN", "WARNING") and not include_warnings:
            return None
    elif exception_match:
        level = "ERROR"
    else:
        return None
    ts_match = TIMESTAMP_RE.search(line)
    message = line.strip()
    if level_match:
        message = message[level_match.end():].lstrip(" :-|]").strip() or message
    return {
        "level": level,
        "timestamp": ts_match.group(1) if ts_match else None,
        "message": message,
        "raw": line.rstrip("\n"),
    }


def triage(lines, include_warnings: bool = False, max_samples: int = 3) -> list[Group]:
    groups: "OrderedDict[str, Group]" = OrderedDict()
    for line in lines:
        if not line.strip():
            continue
        parsed = parse_line(line, include_warnings)
        if parsed is None:
            continue
        signature = f"{parsed['level']}:{normalize(parsed['message'])}"
        group = groups.get(signature)
        if group is None:
            cause, fix = classify(parsed["message"])
            group = Group(signature=signature, level=parsed["level"],
                          title=parsed["message"][:160],
                          likely_cause=cause, first_safe_fix=fix)
            groups[signature] = group
        group.count += 1
        ts = parsed["timestamp"]
        if ts:
            if group.first_seen is None or ts < group.first_seen:
                group.first_seen = ts
            if group.last_seen is None or ts > group.last_seen:
                group.last_seen = ts
        if len(group.samples) < max_samples and parsed["raw"] not in group.samples:
            group.samples.append(parsed["raw"])
        # Keep the most severe level seen for this signature.
        if SEVERITY_RANK.get(parsed["level"], 9) < SEVERITY_RANK.get(group.level, 9):
            group.level = parsed["level"]
    return sorted(groups.values(),
                  key=lambda g: (SEVERITY_RANK.get(g.level, 9), -g.count, g.title))


def to_dict(groups: list[Group], total_lines: int) -> dict:
    return {
        "total_lines_scanned": total_lines,
        "error_groups": len(groups),
        "error_occurrences": sum(g.count for g in groups),
        "groups": [
            {
                "fingerprint": g.fingerprint,
                "level": g.level,
                "title": g.title,
                "count": g.count,
                "first_seen": g.first_seen,
                "last_seen": g.last_seen,
                "likely_cause": g.likely_cause,
                "first_safe_fix": g.first_safe_fix,
                "samples": g.samples,
            }
            for g in groups
        ],
    }


def to_markdown(groups: list[Group], total_lines: int) -> str:
    out = ["# Error triage report", ""]
    out.append(f"- Lines scanned: {total_lines}")
    out.append(f"- Error groups: {len(groups)}")
    out.append(f"- Error occurrences: {sum(g.count for g in groups)}")
    out.append("")
    if not groups:
        out.append("No error lines found. If errors were expected, check the "
                   "log level and time range before concluding the system is healthy.")
        return "\n".join(out) + "\n"
    out += ["| # | Level | Count | Likely cause | First seen | Last seen |",
            "| --- | --- | ---: | --- | --- | --- |"]
    for i, g in enumerate(groups, 1):
        out.append(f"| {i} | {g.level} | {g.count} | {g.likely_cause} | "
                   f"{g.first_seen or '—'} | {g.last_seen or '—'} |")
    out.append("")
    for i, g in enumerate(groups, 1):
        out += [f"## {i}. [{g.level}] {g.title}", "",
                f"- Fingerprint: `{g.fingerprint}`",
                f"- Occurrences: {g.count}",
                f"- First seen: {g.first_seen or 'unknown'}",
                f"- Last seen: {g.last_seen or 'unknown'}",
                f"- Likely cause: {g.likely_cause}",
                f"- First safe fix: {g.first_safe_fix}",
                "- Evidence:", ""]
        out += [f"  ```text", *[f"  {s}" for s in g.samples], "  ```", ""]
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Group error log lines into a triage report.")
    parser.add_argument("logfile", nargs="?", default="-",
                        help="Log file to read, or '-' / omitted for stdin.")
    parser.add_argument("--format", choices=("markdown", "json"),
                        default="markdown", help="Output format (default: markdown).")
    parser.add_argument("--include-warnings", action="store_true",
                        help="Also group WARN/WARNING lines (default: errors only).")
    parser.add_argument("--max-groups", type=int, default=0,
                        help="Limit the report to the top N groups (0 = all).")
    parser.add_argument("--max-samples", type=int, default=3,
                        help="Sample evidence lines kept per group (default: 3).")
    args = parser.parse_args(argv)

    if args.logfile == "-":
        lines = sys.stdin.read().splitlines()
    else:
        try:
            with open(args.logfile, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines()
        except OSError as exc:
            print(f"error: cannot read {args.logfile}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 2

    groups = triage(lines, include_warnings=args.include_warnings,
                    max_samples=max(0, args.max_samples))
    if args.max_groups > 0:
        groups = groups[:args.max_groups]

    if args.format == "json":
        print(json.dumps(to_dict(groups, len(lines)), indent=2))
    else:
        print(to_markdown(groups, len(lines)), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
