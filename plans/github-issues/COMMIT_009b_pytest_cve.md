fix(deps): raise pytest past PYSEC-2026-1845

pip-audit fails CI on pytest 8.4.2 (PYSEC-2026-1845, fixed in 9.0.3).
The old `pytest>=7.4,<9` cap made the fixed release unreachable, so the
advisory could not be resolved without moving the ceiling.

pytest-asyncio moves with it: the 0.x line declares `pytest<9`, so
pinning pytest to 9.x alone leaves a conflicting requirement even though
the suite runs. 1.4.0 declares `pytest<10,>=8.4`.

Upgraded rather than suppressed — no ignore entry, no allowlist.

Verified: `pip check` reports no broken requirements, all 39 tests pass
at 91.95% coverage under pytest 9.1.1 with pytest-asyncio 1.4.0, and
`pip-audit -r requirements.txt` reports no known vulnerabilities.
