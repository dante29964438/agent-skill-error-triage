# Worked example

[`sample.log`](sample.log) is a small synthetic log: 11 lines containing a
disk-full `CRITICAL`, three "connection refused" errors that differ only by
request id and address, two rate-limit errors, one validation error, plus
`INFO`/`WARN` lines that are excluded by default.

Run the helper on it:

```bash
python3 scripts/triage_errors.py examples/sample.log
```

The output is saved in [`triage-report.md`](triage-report.md): 4 error
groups and 7 occurrences, ranked with the single `CRITICAL` first — severity
beats frequency — followed by the grouped connection-refused, rate-limit,
and validation errors, each with evidence, a likely cause, and a first safe
fix.

Try the variants:

```bash
python3 scripts/triage_errors.py --include-warnings examples/sample.log
python3 scripts/triage_errors.py --format json examples/sample.log
```
