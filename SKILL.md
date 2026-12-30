---
name: error-triage
description: Group errors from logs or tool output into a ranked triage report — each distinct problem once, with count, first/last seen, sample evidence, likely cause, impact, and a first safe fix. Use when a user pastes a log, asks "what's failing", shares a stack of error output, or needs to decide what to fix first after an incident or a failing job.
---

# Error Triage

Turn raw error output into a short, ranked list of distinct problems. The
goal is a decision — what to fix first, and what is safe to try — not a
recap of every line.

## When to use this skill

- The user pastes a log file, CI output, or a pile of error messages.
- A job, deployment, or service is failing and the cause is unclear.
- Many errors appeared at once and someone must pick the first fix.
- After an incident, to summarize what actually broke versus what was noise.

Do **not** use it to execute fixes. Triage ends with a recommended first
safe step per group; applying changes is a separate, approved action.

## Workflow

### 1. Scope the evidence

- Note the source (file, service, command), the time range covered, and how
  many lines you actually saw. A truncated log can hide the first failure.
- If the user can provide the full log file, prefer it over a pasted excerpt.
- Never ask the user to paste secrets; if lines contain tokens or passwords,
  redact them in your report and say you did.

### 2. Group before you interpret

Run the bundled helper when the log is in a file or can be piped:

```bash
python3 scripts/triage_errors.py app.log            # Markdown report
python3 scripts/triage_errors.py --format json app.log
python3 scripts/triage_errors.py --include-warnings app.log
```

It keeps error-level lines, normalizes volatile tokens (ids, numbers, IPs,
paths, quoted strings) so repeats collapse into one group, and ranks groups
by severity, then frequency. Without the helper, do the same by hand:
strip ids/timestamps/numbers from each message and merge what remains
identical.

Grouping rules:

- Same normalized message = one group, however many occurrences.
- Different root messages stay separate even if they share a status code.
- A downstream symptom (e.g. "request failed") and its upstream cause
  (e.g. "connection refused") are two groups; link them, don't merge them.

### 3. Rank by impact, not just count

Order groups by: severity first (critical/fatal before error), then
user-facing impact, then frequency, then recency. A single disk-full
`CRITICAL` outranks a thousand retried timeouts. Say explicitly when you
reorder away from raw frequency, and why.

### 4. For each group, report five things

1. **What** — one-line title in plain language, plus the raw sample line.
2. **Evidence** — occurrence count, first seen, last seen, sample lines.
3. **Likely cause** — your best hypothesis, labeled as likely. Distinguish
   "the log proves X" from "X usually means Y". If you cannot tell, write
   "unknown — needs investigation" and name the evidence that would decide it.
4. **Impact** — who or what is affected, and whether it is still happening
   (last seen close to the end of the log) or already stopped.
5. **First safe fix** — the smallest reversible step that tests the
   hypothesis or stops the bleeding. Prefer checks over changes: verify the
   service is listening before rewriting client code; check credential
   expiry before rotating secrets; measure before raising timeouts.

### 5. Call out patterns across groups

- **Cascade**: one early failure causing later, louder ones. Name the
  earliest group and say which others it probably explains.
- **Change correlation**: first-seen times clustering right after a deploy,
  config change, or quota reset.
- **Noise**: known-benign recurring errors. List them once, labeled noise,
  so they stop competing for attention — never silently drop them.

### 6. Close with the decision

End with: the single recommended first action, what result would confirm or
refute the leading hypothesis, and what information is still missing. If no
errors were found, say so plainly and note the caveats (log level, time
range, truncation) instead of declaring the system healthy.

## Output format

```markdown
# Error triage — <source>, <time range>
Lines scanned: N · Error groups: G · Occurrences: O

| # | Level | Count | Likely cause | First seen | Last seen |
|---|-------|------:|--------------|------------|-----------|

## 1. [CRITICAL] <plain-language title>
- Evidence: <count>, first/last seen, sample line(s)
- Likely cause: … (proven by log / inferred / unknown)
- Impact: …
- First safe fix: …

## Recommended first action
…
```

## Guardrails

- Quote sample lines verbatim (redacting secrets); never invent log lines,
  counts, or timestamps.
- Never present a heuristic cause as a proven root cause.
- Do not recommend destructive steps (deleting data, force-restarting,
  widening permissions) as a *first* step.
- If two groups might be one problem, say so and what would prove it,
  rather than merging on a guess.
