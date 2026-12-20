# Code Quality Tools

Black, ruff, mypy and pydeps are configured for this project but are **not** in
`requirements.txt`. Install them into the venv yourself:

```bash
.venv/Scripts/python.exe -m pip install black ruff mypy pydeps
```

All four are optional. CI does not run them; it only runs the test suite.

---

## Black - formatter

Configured in `pyproject.toml` (line length 100, target py313).

```bash
.venv/Scripts/black.exe . --check     # report only
.venv/Scripts/black.exe .             # format everything
.venv/Scripts/black.exe src/rsp/core/engine.py
```

## Ruff - linter

Configured in `pyproject.toml`. Enabled rule sets: E, F, W, I (import sorting),
N (naming) and UP (pyupgrade). Because UP is on, write modern syntax:
`list[str]` instead of `typing.List[str]`, and `X | None` instead of `Optional[X]`.

```bash
.venv/Scripts/ruff.exe check .
.venv/Scripts/ruff.exe check . --fix
.venv/Scripts/ruff.exe check src/rsp/core/engine.py
```

## Mypy - type checker

Configured in `pyproject.toml` in a lenient mode (`disallow_untyped_defs = false`)
with `no_implicit_optional` and `warn_unreachable` on.

```bash
.venv/Scripts/mypy.exe .
.venv/Scripts/mypy.exe src/rsp/core/engine.py
.venv/Scripts/mypy.exe . --show-error-codes
```

## Pydeps - dependency graph

`PYTHONPATH=src` is required so pydeps can resolve the `rsp` package
(`RogueSignalProtocol.py` only adds `src/` to `sys.path` at runtime). Without it
the whole `rsp` tree is silently left out.

```bash
# JSON dependency data
PYTHONPATH=src .venv/Scripts/pydeps.exe RogueSignalProtocol.py --show-deps --max-bacon 3 --no-output > docs/dependencies.json

# SVG graph (needs Graphviz installed: https://graphviz.org/download/)
PYTHONPATH=src .venv/Scripts/pydeps.exe RogueSignalProtocol.py -o docs/architecture_dependencies.svg --max-bacon 2
```

Output files: `docs/dependencies.json` and `docs/architecture_dependencies.svg`.

---

## Pre-commit hook

No pre-commit hook is tracked in git, so a fresh clone has none. If you write
your own `.git/hooks/pre-commit`, a reasonable setup is black, ruff and mypy as
warnings and pytest as the blocking step. Never commit with `--no-verify` to get
past failing tests.

## Suggested routine before committing

```bash
.venv/Scripts/black.exe .
.venv/Scripts/ruff.exe check . --fix
.venv/Scripts/mypy.exe .
.venv/Scripts/python.exe -m pytest
```

Fix lint and type issues in the files you touch rather than all at once.

---

## Documentation

- Black: https://black.readthedocs.io/
- Ruff: https://docs.astral.sh/ruff/
- Mypy: https://mypy.readthedocs.io/
- Pydeps: https://pydeps.readthedocs.io/
