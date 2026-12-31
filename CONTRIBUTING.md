# Contributing to InferSeal

Thank you for helping improve InferSeal.

## Project invariants

- Runtime code uses Python Standard Library only. Runtime dependencies are not accepted.
- Supported Python floor is 3.11.
- The initial serving protocol is KServe / Open Inference Protocol V2 over HTTP/REST.
- InferSeal must never load, deserialize or execute model artifacts or user-supplied Python code.
- Required release checks must fail closed. A skipped or incomplete required check must never produce a PASS.
- Public schemas, CLI behavior and Python API changes require tests and documentation updates.

## Development workflow

1. Open an issue or discussion for substantial changes.
2. Create a focused branch and submit a pull request.
3. Include tests for behavior changes and regression cases for bug fixes.
4. Update the relevant specification, architecture decision record or user documentation.
5. Keep changes scoped; do not combine unrelated refactors with feature work.

## Quality expectations

Development setup (Python 3.11+): create a virtual environment, install `pytest`, `ruff`, `mypy`, `bandit` and `build` as development tools, then run `python -m pytest -q`, `ruff check scripts src tests`, `ruff format --check scripts src tests`, `mypy --strict src/inferseal scripts`, `bandit -q -r scripts src`, `python -m compileall -q src scripts tests` and `python -m build --wheel --sdist`. These tools are not runtime dependencies. The hosted Python-version matrix and packaging gate run only for a PR with the `major-release` label or an explicitly requested `workflow_dispatch` full gate. Routine development PRs use the complete local/internal validation sequence; they do not trigger the hosted Python-version matrix. Before the first `X.0.0` release, the major-release gate must additionally cover every declared OS and CPU architecture; the current bootstrap workflow is Linux-only and is not a substitute for that matrix. PyPI publication is restricted to stable `vX.0.0` tags.

## Runtime dependency policy

Do not add a package to runtime dependencies. If a capability appears to require one, first propose a Standard Library implementation or a separately reviewed optional integration that does not alter the core runtime contract.

## Security and privacy

Never add real credentials, customer data, production payloads or private model inputs to issues, tests, fixtures or replay capsules. Report security issues privately as described in [SECURITY.md](SECURITY.md).
