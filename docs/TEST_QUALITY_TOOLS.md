# Test Quality Tools

Two helper scripts live in `scripts/`. Neither runs in CI; both are run by hand.

1. `scripts/check_test_isolation.py` - finds tests that pass alone but fail in the full suite
2. `scripts/enforce_hooks.py` - scans recent commit messages for signs of `--no-verify`

---

## 1. Test isolation checker

### What it does

1. Runs `python -m pytest <target> -v --tb=no` and collects every `FAILED` line.
2. Re-runs each failed test on its own.
3. Reports tests that passed alone (likely test pollution: shared state, class-level
   caches, order dependence) separately from tests that fail both ways.

It exits with code 1 if any isolation issue is found.

### Known limitation: pytest.ini options

The script does not override the `addopts` in `pytest.ini`, so both runs also get
`--maxfail=3`, `-n auto` and `--cov-fail-under=70`. In practice:

- The full-suite run stops after 3 failures, so most failures are never seen.
- A single test run alone fails the 70% coverage gate, so it is reported as
  "still fails" even when the test itself passed.

The results are not reliable until the script is fixed. Until then, run the same
steps by hand with the ini options cleared:

```bash
# Full suite without pytest.ini addopts
.venv/Scripts/python.exe -m pytest tests/ -o addopts="" -v --tb=no

# Then each failing test alone
.venv/Scripts/python.exe -m pytest "tests/unit/test_foo.py::test_bar" -o addopts="" -v --tb=no
```

### Usage

```bash
python scripts/check_test_isolation.py                   # all of tests/
python scripts/check_test_isolation.py tests/unit/       # one directory
python scripts/check_test_isolation.py tests/unit/test_game_config.py
```

### Output

The script prints a header, then `[1/2] Running full test suite...` and
`[2/2] Re-running failed tests in isolation...`, with one line per re-run test
ending in `PASSES (isolation issue!)` or `still fails`. The RESULTS section lists
"ISOLATION ISSUES DETECTED" and "LEGITIMATE FAILURES". Some of these lines start
with Unicode symbols, which can fail to print in a Windows console that is not
set to UTF-8.

---

## 2. Hook bypass check

### What it does

For each of the last N commits (default 5), it flags the commit if:

- the message contains `--no-verify`, or
- the message mentions both "bypass" and "hook", or
- `git show --stat` shows `.git/hooks/pre-commit` emptied

It exits with code 1 if anything is flagged. It only reads commit messages and
stats, so a bypass that was not mentioned in the message is not caught.

Note that `.git/hooks/pre-commit` is not tracked in git, so the third check will
not normally match anything.

### Usage

```bash
python scripts/enforce_hooks.py        # last 5 commits
python scripts/enforce_hooks.py 20     # last 20 commits
```

Like the isolation checker, its output includes Unicode symbols.

---

## Practices

- Run the test suite before every commit. A fresh clone has no pre-commit hook.
- Do not use `--no-verify` to get past failing tests. Fix the failures.
- Keep fixtures free of shared mutable state, and reset class-level caches
  (for example `GameConfig` data) between tests.
- If a test fails only in the full suite, treat it as pollution and find the
  shared state rather than marking it flaky.
