# How to use the Error Triage skill

This guide explains, for a first-time visitor, how to use the **error-triage**
agent skill in this repository: what it produces, how to load it into an
agent, a copy-paste request to try, the step-by-step workflow, every option
of the bundled script, what the output looks like, troubleshooting, and
honest limitations.

## What the skill produces

Given a log file, pasted log excerpt, CI output, or any stack of error
messages, the skill produces a **ranked triage report**:

- Each *distinct* problem appears **once**, however many times it occurred.
- Groups are ranked by severity first, then frequency — so a single
  `CRITICAL` disk-full error outranks hundreds of routine retries.
- Every group carries its **evidence**: occurrence count, first seen, last
  seen, and up to three raw sample lines quoted from your log.
- Every group gets a **likely cause** (clearly labeled as a hypothesis, not
  a proven root cause), an **impact** note, and a **first safe fix** — the
  smallest reversible step that tests the hypothesis.
- The report ends with one **recommended first action** and what result
  would confirm or refute the leading hypothesis.

It does not fix anything by itself. Triage ends at the decision of what to
do first; applying changes stays a separate, approved step.

## Installing or loading the skill

The skill is a single Markdown file, [`../SKILL.md`](../SKILL.md), with YAML
frontmatter (`name` and `description`) at the top.

1. Clone or download this repository:

   ```bash
   git clone https://github.com/dante29964438/agent-skill-error-triage.git
   ```

2. Load `SKILL.md` into your agent the way your agent framework expects
   skills to be loaded — for example, copy the whole `agent-skill-error-triage`
   folder into your agent's skills directory, or paste the file's contents
   into the agent's instructions/context.
3. **Keep the YAML frontmatter intact.** The `name` and `description` fields
   are how agents decide when this skill applies; stripping them can stop
   the skill from being selected at the right moment.
4. Keep `scripts/triage_errors.py` alongside the skill if your agent can run
   code — the skill tells the agent to use it for the mechanical grouping.
   The skill also works without the script; the agent then groups by hand
   using the same normalization rules.

No dependencies are required. The script uses only the Python 3.9+ standard
library.

## Copy-paste example request

Give your agent a log and a request like this:

```text
Use the error-triage skill on the attached app.log. Group the errors,
rank them by severity and impact, and for each group give me the count,
first/last seen, a sample line, the likely cause, and the first safe fix
to try. End with the single action you recommend I take first.
```

Or, with pasted output instead of a file:

```text
Here is the output from my failing deploy. Triage these errors: which
distinct problems are there, which one probably caused the others, and
what should I check first? Don't suggest destructive fixes.
```

## Step-by-step workflow

Whether the agent runs the script or works by hand, the workflow is:

1. **Scope the evidence.** Note the source, time range, and how many lines
   were actually seen. A truncated log can hide the first failure, so the
   report states its coverage. Secrets appearing in lines are redacted.
2. **Group before interpreting.** Error-level lines are kept; volatile
   tokens (request ids, numbers, IP addresses, file paths, quoted strings,
   UUIDs, emails, URLs) are replaced with placeholders so repeats of the
   same failure collapse into one group. A downstream symptom and its
   upstream cause stay as separate, linked groups.
3. **Rank by impact.** Severity first, then user-facing impact, then
   frequency, then recency. If the agent reorders away from raw frequency,
   it says why.
4. **Report five things per group:** what happened (plain language plus a
   raw sample), the evidence, the likely cause (proven vs. inferred vs.
   unknown), the impact and whether it is still happening, and the first
   safe fix.
5. **Call out cross-group patterns:** cascades (one early failure explaining
   later ones), clustering right after a deploy or config change, and
   known-benign noise — listed once and labeled, never silently dropped.
6. **Close with the decision:** one recommended first action, what result
   would confirm or refute the leading hypothesis, and what information is
   still missing. If no errors are found, the report says so with caveats
   (log level, time range, truncation) instead of declaring health.

## Script reference: `scripts/triage_errors.py`

```bash
python3 scripts/triage_errors.py [options] [logfile]
```

| Input / option | Default | Meaning |
| --- | --- | --- |
| `logfile` | `-` (stdin) | Log file to read. Omit it or pass `-` to read from standard input, e.g. `cat app.log \| python3 scripts/triage_errors.py`. |
| `--format markdown\|json` | `markdown` | Output format. Use `json` when another tool or agent will consume the report. |
| `--include-warnings` | off | Also group `WARN`/`WARNING` lines. By default only `CRITICAL`, `FATAL`, `ERROR`, `ERR`, and bare exception lines (e.g. `ValueError: ...`) are grouped. |
| `--max-groups N` | `0` (all) | Limit the report to the top N groups after ranking. |
| `--max-samples N` | `3` | Raw sample lines kept as evidence per group. `0` keeps none. |

Exit codes: `0` on success (including "no errors found"), `2` when the log
file cannot be read.

### What counts as an error line

A line is grouped if it contains a level keyword (`CRITICAL`, `FATAL`,
`ERROR`, `ERR`, and with `--include-warnings` also `WARN`/`WARNING`), or an
exception-style token such as `ValueError`, `ConnectionRefusedError`, or
`TimeoutException`. ISO-style timestamps (`2026-01-05T10:01:00Z`) are picked
up for first/last-seen when present; lines without timestamps still group,
with first/last seen reported as unknown.

### Likely-cause heuristics

The script recognizes common failure families by keyword and suggests a
cause plus a first safe fix: rate limits (429), auth failures (401/403),
connection refused/reset, timeouts, not-found (404), permission denied,
disk full, out of memory, validation/parse errors, uniqueness conflicts
(409), missing-value bugs (`NoneType`, `KeyError`, …), and upstream 5xx.
Anything else is reported as "Unknown — needs investigation" with a
reproduction step, rather than a guessed cause.

## What the output looks like

Running the helper on the bundled example:

```bash
python3 scripts/triage_errors.py examples/sample.log
```

produces [`../examples/triage-report.md`](../examples/triage-report.md). In
short: 11 lines scanned, 4 error groups, 7 occurrences — a `CRITICAL`
disk-full error ranked first, then 3 grouped "connection refused" errors,
2 rate-limit errors, and 1 validation error, each with evidence, likely
cause, and first safe fix.

The JSON format returns the same data as structured fields:
`total_lines_scanned`, `error_groups`, `error_occurrences`, and a `groups`
array where each group has `fingerprint` (a short stable id for the group),
`level`, `title`, `count`, `first_seen`, `last_seen`, `likely_cause`,
`first_safe_fix`, and `samples`.

## Troubleshooting

- **"No error lines found" but the service is clearly failing.** The log may
  use a level vocabulary the script doesn't know, log at `INFO`, or the
  excerpt may start after the failures. Check the time range and log level,
  try `--include-warnings`, and look at the raw lines around the first
  symptom. The agent should report this caveat rather than declare health.
- **One problem split into several groups.** Messages that embed free-text
  details (usernames, free-form reasons) may not normalize to the same
  signature. Ask the agent to merge groups that share a root message and to
  say what evidence links them.
- **Several problems merged into one group.** Over-normalization can happen
  when the only difference between two failures is a number or a quoted
  string (e.g. different HTTP status codes). Check the sample lines; if they
  describe different failures, split the group manually.
- **Likely cause looks wrong.** The cause is a keyword heuristic, not a
  diagnosis. Treat it as the first hypothesis to test, and prefer the
  evidence (samples, timing, what changed) over the label.
- **Timestamps missing or first/last seen empty.** Only ISO-style timestamps
  are parsed. Other formats still group correctly; ordering then relies on
  severity and count.
- **Huge log files.** The script reads the file into memory. For very large
  logs, slice the relevant window first, e.g.
  `tail -n 100000 app.log | python3 scripts/triage_errors.py --max-groups 20`.

## Limitations

- Grouping is textual. Two lines describing the same failure in different
  words form two groups; the agent's judgment is needed to link them.
- Likely causes are heuristics over message keywords. They cannot see your
  infrastructure, recent deploys, or upstream status pages.
- Stack traces spanning many lines are treated line by line; only lines
  with a level keyword or exception token are grouped, so trace context may
  need to be read from the original log.
- The script does not redact secrets from sample lines. Review the report
  before sharing it, and prefer logs that never contained secrets.
- Triage recommends a first safe step; it does not verify the fix. Re-run
  triage after acting to confirm the group stops growing.
