# Agent Skill: Error Triage

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-SKILL.md-blue.svg)](SKILL.md)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg?logo=python&logoColor=white)](scripts/triage_errors.py)
[![Tests passing](https://img.shields.io/badge/Tests-passing-brightgreen.svg)](tests/test_triage_errors.py)
[![GitHub stars](https://img.shields.io/github/stars/dante29964438/agent-skill-error-triage?style=social)](https://github.com/dante29964438/agent-skill-error-triage/stargazers)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/dante29964438/agent-skill-error-triage/pulls)

Turn a wall of error logs into a short, ranked triage list. This agent skill
teaches an AI agent to group repeated errors, separate symptoms from causes,
and report each distinct problem once — with its count, first/last sighting,
sample evidence, a likely cause, and a first safe fix to try.

A dependency-free Python helper does the mechanical grouping, so the agent
spends its judgment on impact and next steps instead of counting lines.

## How to use this skill

📖 **Start with the detailed usage guide: [docs/USAGE.md](docs/USAGE.md)** —
it covers installing the skill, a copy-paste example request, every script
option, what the output looks like, troubleshooting, and limitations.

Quick version:

1. Load [`SKILL.md`](SKILL.md) into your agent (keep the YAML frontmatter intact).
2. Give the agent a log file, pasted log excerpt, or error output.
3. Ask it to triage — it will group, rank, and explain before suggesting fixes.

Or run the helper directly:

```bash
python3 scripts/triage_errors.py examples/sample.log
python3 scripts/triage_errors.py --format json --include-warnings app.log
cat app.log | python3 scripts/triage_errors.py --max-groups 10
```

## What you get

- **Groups, not lines** — repeats collapse by normalizing ids, numbers,
  addresses, and paths, so 3,000 identical failures read as one problem.
- **Ranked by severity, then frequency** — a single `CRITICAL` outranks a
  hundred routine `ERROR`s; among equals, the most frequent comes first.
- **Evidence per group** — count, first/last seen, and up to three raw
  sample lines, so every claim can be checked against the log.
- **Likely cause + first safe fix** — heuristic hints for common failure
  families (rate limits, auth, connection refused, disk full, validation…),
  clearly labeled as likely, never as proven.
- **Honest unknowns** — unrecognized errors are reported as needing
  investigation, with a reproduction step, instead of a guessed cause.

## Repository layout

| Path | What it is |
| --- | --- |
| [`SKILL.md`](SKILL.md) | The agent skill: when to use it and the step-by-step workflow |
| [`docs/USAGE.md`](docs/USAGE.md) | Detailed usage guide for first-time visitors |
| [`scripts/triage_errors.py`](scripts/triage_errors.py) | Dependency-free log grouper (Python 3.9+) |
| [`examples/sample.log`](examples/sample.log) | Worked example input |
| [`examples/triage-report.md`](examples/triage-report.md) | The report the helper produces from the sample |
| [`tests/test_triage_errors.py`](tests/test_triage_errors.py) | Unit tests (11 tests) |

## Run the tests

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
