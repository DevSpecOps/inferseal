# Contributing to InferSeal

Thank you for helping improve InferSeal.

## Project invariants

- Runtime code uses Python Standard Library only. Runtime dependencies are not accepted.
- Supported runtime is CPython 3.11–3.15 for the current candidate (`>=3.11,<3.16`); the exact range must be updated only with the full platform matrix.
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

Development setup (CPython 3.11–3.15 for the current 1.0.0 candidate): create a virtual environment and install the hash-locked test set with `python -m pip install --require-hashes -r requirements-test.lock`. For all development/quality/release tools, use `python -m pip install --require-hashes -r requirements-dev.lock`; this includes the pinned schema validator and `pip-audit`. Then run:

```console
python -m pytest -q
ruff check scripts src tests
ruff format --check scripts src tests
mypy --strict src/inferseal scripts
python scripts/validate_schemas.py
python scripts/validate_release_matrix.py
bandit -q -r scripts src
python -m compileall -q src scripts tests
pip-audit --requirement requirements-dev.lock --require-hashes --progress-spinner off
pip-audit --requirement requirements-test.lock --require-hashes --progress-spinner off
python -m build --no-isolation --wheel --sdist
python -m twine check dist/*
```

These tools are not runtime dependencies. Every pull request runs the complete test suite on Linux x86_64 / CPython 3.11, static quality/security checks and wheel/sdist clean-install validation. The exact first public tag `v0.5.0` uses the full single-platform gate; no other `0.x` tag is publishable. From `1.x` onward, stable fifth-patch milestones (`X.Y.5`, `X.Y.10`, ...) may be published after the same required checks; Apple Silicon testing is optional and non-blocking for this channel. Major releases (`X.0.0`) require 25 release-blocking platform/CPython combinations across Linux x86_64/ARM64, Windows x86_64/ARM64 and macOS Intel x86_64. Apple Silicon ARM64 remains an optional manual best-effort lane covering CPython 3.11–3.15 sequentially; its availability or result does not block merge or publication while the test-machine infrastructure is unstable. This temporary exception must be reviewed when that infrastructure normalizes. PyPI publication rejects tags outside these channels.

## Runtime dependency policy

Do not add a package to runtime dependencies. If a capability appears to require one, first propose a Standard Library implementation or a separately reviewed optional integration that does not alter the core runtime contract.

## Security and privacy

Never add real credentials, customer data, production payloads or private model inputs to issues, tests, fixtures or replay capsules. Report security issues privately as described in [SECURITY.md](SECURITY.md).

### Updating development tool locks

Direct development tool versions are recorded in `requirements-dev.in` and `requirements-test.in`; the corresponding `*.lock` files include all transitive pins and SHA-256 hashes. Do not edit lock files manually. To refresh after an approved toolchain update, use the reviewed `uv` version `0.14.0` and regenerate both universal locks:

```console
uv pip compile --universal --generate-hashes --no-emit-index-annotation --output-file requirements-dev.lock requirements-dev.in
uv pip compile --universal --generate-hashes --no-emit-index-annotation --output-file requirements-test.lock requirements-test.in
python -m pip install --require-hashes -r requirements-dev.lock
pip-audit --requirement requirements-dev.lock --require-hashes --progress-spinner off
pip-audit --requirement requirements-test.lock --require-hashes --progress-spinner off
```

Review the complete diff, platform/Python markers, wheel hashes and audit result before updating CI. `requirements-test.lock` is used independently on every OS/architecture × CPython combination, including each sequential Apple Silicon interpreter run; `requirements-dev.lock` is used by static/security, build/metadata and publish validation. Neither file changes the published runtime dependency list (`dependencies = []`).
