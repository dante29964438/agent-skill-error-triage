# Error triage report

- Lines scanned: 11
- Error groups: 4
- Error occurrences: 7

| # | Level | Count | Likely cause | First seen | Last seen |
| --- | --- | ---: | --- | --- | --- |
| 1 | CRITICAL | 1 | Disk or quota exhausted | 2026-01-05T10:05:00Z | 2026-01-05T10:05:00Z |
| 2 | ERROR | 3 | Target service unreachable or restarting | 2026-01-05T10:01:00Z | 2026-01-05T10:02:44Z |
| 3 | ERROR | 2 | Upstream rate limit reached | 2026-01-05T10:03:05Z | 2026-01-05T10:03:40Z |
| 4 | ERROR | 1 | Input failed validation or parsing | 2026-01-05T10:04:12Z | 2026-01-05T10:04:12Z |

## 1. [CRITICAL] disk write failed: No space left on device

- Fingerprint: `b092d820d6`
- Occurrences: 1
- First seen: 2026-01-05T10:05:00Z
- Last seen: 2026-01-05T10:05:00Z
- Likely cause: Disk or quota exhausted
- First safe fix: Free or rotate the largest safe files first; confirm what filled the disk before deleting logs.
- Evidence:

  ```text
  2026-01-05T10:05:00Z CRITICAL disk write failed: No space left on device
  ```

## 2. [ERROR] request 42 failed: connection refused to 10.0.0.5:5432

- Fingerprint: `b0cf2a8e5a`
- Occurrences: 3
- First seen: 2026-01-05T10:01:00Z
- Last seen: 2026-01-05T10:02:44Z
- Likely cause: Target service unreachable or restarting
- First safe fix: Check the service is listening on the expected host/port before changing client code.
- Evidence:

  ```text
  2026-01-05T10:01:00Z ERROR request 42 failed: connection refused to 10.0.0.5:5432
  2026-01-05T10:01:30Z ERROR request 43 failed: connection refused to 10.0.0.5:5432
  2026-01-05T10:02:44Z ERROR request 51 failed: connection refused to 10.0.0.9:5432
  ```

## 3. [ERROR] upstream returned 429 rate limit exceeded for account 7781

- Fingerprint: `a082fa7860`
- Occurrences: 2
- First seen: 2026-01-05T10:03:05Z
- Last seen: 2026-01-05T10:03:40Z
- Likely cause: Upstream rate limit reached
- First safe fix: Back off and retry later with jitter; check the quota/usage dashboard before raising volume.
- Evidence:

  ```text
  2026-01-05T10:03:05Z ERROR upstream returned 429 rate limit exceeded for account 7781
  2026-01-05T10:03:40Z ERROR upstream returned 429 rate limit exceeded for account 9020
  ```

## 4. [ERROR] ValueError: invalid input for field 'email' in payload 331

- Fingerprint: `cad3a9fc4d`
- Occurrences: 1
- First seen: 2026-01-05T10:04:12Z
- Last seen: 2026-01-05T10:04:12Z
- Likely cause: Input failed validation or parsing
- First safe fix: Log the offending field (not the whole payload) and compare it with the expected schema.
- Evidence:

  ```text
  2026-01-05T10:04:12Z ERROR ValueError: invalid input for field 'email' in payload 331
  ```
