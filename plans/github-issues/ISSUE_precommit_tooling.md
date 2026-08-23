## Summary

Six pre-commit hooks fail on pristine `main`, independently of any
change. Two of them cannot even install or start, which means the checks
they represent have not been running at all.

Found while running Gate 2 for #9. Filed separately to keep that PR
scoped to the security fix.

## Failures, and why

| Hook | Cause |
|---|---|
| `vulture` | Configured with `args: [start_green_stay_green/]` — a directory this repository does not contain. Errors out every run. |
| `mypy` | `additional_dependencies: [types-all]`, which depends on `types-pkg-resources`. That package was yanked from PyPI, so the hook environment cannot be built. |
| `black` | `pyproject.toml` sets `target-version = ["py311", "py312", "py313"]`, but the pinned `black` 24.1.0 does not accept `py313`. Exits 2 before formatting anything. |
| `interrogate` | The pinned 1.5.0 crashes on import under Python 3.13. |
| `bandit` | `check_setup.py`: B404/B603/B607 (subprocess) and B110 (`except Exception: pass`). |
| `tryceratops` | `check_setup.py:106` — same bare `except: pass`. |

`vulture` and `mypy` are the notable ones: a hook that cannot start looks
identical to a hook with nothing to report.

## Reproduce

```bash
git stash -u                     # if you have local changes
pre-commit run --all-files
```

Note that `pre-commit run --all-files` also rewrites 123 files via
`end-of-file-fixer` (essays, SVGs, a workflow) that have never had
trailing newlines. Worth landing as its own mechanical commit so it does
not contaminate unrelated diffs.

## Suggested fix

1. Point `vulture` at real paths (`backend/`, `buddhist_list_bud/`) or
   drop the hook.
2. Replace `types-all` with the stubs actually used (`types-PyYAML`).
   Expect `mypy --strict` to surface real findings once it runs.
3. Bump `black` to a release that knows `py313`, or drop `py313` from
   `target-version`.
4. Bump `interrogate`. Repo docstring coverage is ~79% against a
   `--fail-under=95` threshold, so this will need docstrings, not just a
   version bump.
5. Fix `check_setup.py`'s bare `except Exception: pass` so the bandit and
   tryceratops findings go away on their merits rather than via `nosec`.
6. Land the `end-of-file-fixer` sweep on its own.

## Acceptance criteria

- [ ] `pre-commit run --all-files` exits 0 on a clean checkout of `main`
- [ ] No hook is skipped, ignored, or suppressed to achieve that
- [ ] CI runs the same checks, so a green local run means a green CI run
