## Workflow

- Read-only actions don't need prior approval — status, log, branch listing, file reads, drafting.
- Mutating actions need a plan and explicit approval before running — file edits, pushes, branch/ref/worktree deletion, rebases, merges. Local commits on a work branch, as part of work already approved, are fine.

## Project: OG-ETH

OG-ETH is an Ethiopia country calibration of the OG-Core overlapping-generations model of demographics and fiscal policy.

## Environment

- Package manager: [`uv`](https://docs.astral.sh/uv/). Install via your package manager (e.g. `brew install uv`) or `pip install uv`.
- Local virtualenv: `.venv` at the repo root, created by `uv sync --extra dev`.
- Run Python/pytest/etc. via `uv run <cmd>` (preferred — uses the project venv without activation) or activate first with `source .venv/bin/activate`.
- For docs/Jupyter Book work, also pass `--extra docs`: `uv sync --extra dev --extra docs`.

## Python formatting and linting

- Sequence: edit → format → test → stage → commit → push.
- Format + auto-fix: `make format` (runs `uvx ruff format .` + `uvx ruff check . --fix`).
- CI check (no changes): `make lint` (runs `uvx ruff format --check .` + `uvx ruff check .`).
- Ruff config lives in `pyproject.toml` under `[tool.ruff]`; matches OG-Core.
- Re-run tests after formatting — ruff can change line breaks that affect string literals and assertions.

## Testing

- Default suite (matches CI, skips the long example run): `uv run python -m pytest -m 'not local' -q` (or `make test`).
- Fast check of the packaged parameters: `uv run python -m pytest tests/test_update_baseline.py -q`.
- Full example run (the official baseline plus the corporate-tax reform, about 15-20 min): `uv run python examples/run_og_eth.py`.

## Repo conventions

- `pyproject.toml` is the source of truth for dependencies. `uv.lock` pins exact versions across machines and is checked in.
- The packaged JSON default parameters are the standard baseline input for offline/default runs.
- Releases: set the version in `pyproject.toml` and `ogeth/__init__.py` and date the CHANGELOG section, then push a tag `vX.Y.Z`. The tag publishes to PyPI after a pip install check; merges to main do not publish, so main can pin unreleased OG-Core commits.
- Calibration or data-source changes (macro parameters, demographics, earnings, industry I/O) should be validated with targeted tests and, where feasible, the relevant example flow.
- Every ratio to GDP is to the rebased national accounts (base FY2024/25) at market prices; the IMF tables in `ogeth/macro_params.py` are kept as published (old base) and converted by `rebase_factors`. Data targets, with sources and the dial each one sets, are in `ogeth/targets.py`.
- Tuning: `python examples/tune.py [overrides.json] --tpi --next next.json` solves the packaged parameters plus overrides and writes the next dial values; fold settled values into the JSON (and the scales into `macro_params.py`) so that `macro_params.baseline_params` reproduces the JSON (tests check this). Regenerate the warm-start seed with `examples/save_warm_start.py` after large moves.
- Demographics and the parameters derived from them: `python -m ogeth.update_baseline` (UN data through the UN API if a token is registered, otherwise the EAPD-DRB Population-Data archive on GitHub; needs a network connection).
