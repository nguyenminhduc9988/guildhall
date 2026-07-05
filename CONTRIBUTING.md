# Contributing to Guildhall

Thanks for your interest! Guildhall aims to stay small, cohesive, and fully
testable offline.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Before you open a PR

Everything must pass locally (and in CI):

```bash
ruff check src tests        # lint
ruff format src tests       # format
mypy                        # type check (strict-ish)
pytest --cov=guildhall      # tests + coverage
```

## Principles to preserve

- **Offline-first.** Any new feature must remain exercisable with
  `provider="echo"` and no network. Add deterministic behaviour to
  `EchoProvider` for new prompt kinds.
- **Determinism.** Avoid wall-clock/random behaviour in the core path; tests
  rely on reproducibility.
- **Typed and documented.** Public functions get type hints and docstrings.
- **Keep it inspectable.** Prefer plain, readable persistence over opaque stores.

## Good first issues

See the Roadmap in the README — resumable runs, per-member cost accounting, and
an optional vector-recall memory backend are all self-contained places to start.
