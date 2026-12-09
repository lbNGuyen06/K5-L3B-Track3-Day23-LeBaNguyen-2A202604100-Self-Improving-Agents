# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A student lab (`t3d23`, docs in Vietnamese) on **safe self-improvement of a bugfix agent** for a toy library `minilib`. The agent is never retrained; the "improvement" is a single change to its instructions (`system_prompt.md`, `skills/*.md`, or `memory.jsonl`) that is only released if it beats v0 on a held-out `val` split under thresholds locked in advance (`PREREG`). A correct `REJECT` can still earn full marks. Core runs offline in `mock` mode at 0 USD.

## Commands

Run from repo root with the environment from `docs/SETUP.md` (Python >=3.11,<3.14; `uv.lock` / `requirements.lock`; only dep is pytest 8.4.2, `dspy`/`gepa` are optional `stretch`).

```text
python run.py preflight            # env + input check
python run.py test                 # infra tests only; tests marked `todo` fail until you implement starter/*
python run.py test --include-todo  # also run the student tests
python -m pytest tests/test_cp1_analyze.py   # single test file (pytest config: pyproject.toml, testpaths=tests)
python run.py check CP0..CP6       # per-checkpoint check (0 pass, 1 not yet, 2 error)
python run.py init-report | dev --version v0|v1 | analyze | propose | prereg lock|verify | lock | val --version v0|v1 | gate | release --approve | rollback-drill | freeze | export-cache | report-tables | submit-check | clean
python evaluate.py --profile core  # local public scorer -> results/score_public.json
```

Full exit-code table per command is in `docs/CONTRACTS.md`. Gate: 0 ACCEPT, 1 REJECT, 2 ERROR (bad evidence). While working, run one CP at a time (not `run.py all`) so commit history and release approval are correct. `clean` deletes `runs/` and caches; run `export-cache` first.

## Architecture

Three tiers (diagram in `docs/ARCHITECTURE.md`):

1. **Execution** (`harness/`): `agent.py` runs the agent on a task; `patch_policy.py` (AST policy) vets patches before `sandbox.py` runs tests; `llm.py`/`llm_client.py`/`llm_mock.py` provide mock/live/replay clients and write `results/llm_usage.jsonl`.
2. **Optimization**: T1 `analyze` clusters dev-trace failures → T3 `propose` sends reduced dev "cards" + v0 config to the proposer and gets JSON; the CLI (not the model) writes one diff into `candidates/`. Val data must never reach the proposer.
3. **Release**: guard checks the diff → `PREREG` verified → `tools/lock.py` locks the candidate (`results/lock.json`) → runner evaluates v0 and v1 on the same val tasks (paired, alternating `pair_order`) → gate (integrity check, McNemar exact, bootstrap CI, thresholds) → registry release/rollback with smoke tests (3/3) and `versions/ACTIVE`.

Checkpoints CP0–CP6 map to tasks T0–T6; student code lives in the five `starter/` modules: `analyze.py` (T1), `guard.py` (T2), `propose.py` (T3), `gate.py` (T4), `registry.py` (T5). Contracts (signatures, `TraceRow`, `Cluster`, `Proposal`, reason codes like `OUT_OF_SURFACE`/`MULTI_CHANGE`/`REF_FROZEN`/`LEAK_VAL_ID`/`TEST_EVASION`, JSON schemas) are in `docs/CONTRACTS.md`; stats formulas in `docs/STATS.md`.

Mutable surface of a candidate is defined by `MUTABLE.json` (prompt 2500 tokens, skill 800 each, memory 30 lines, total 3200; tokens = `len(text)//4`). Exactly one file may change per candidate.

## Hard rules (`docs/RULES.md`)

- Only edit the five `starter/*.py` files. Everything listed in `FROZEN.sha256` (harness, evaluator, tasks, tests, tools, templates, v0 config, `candidates/example_v1/`) is frozen; editing it, or `FROZEN.sha256` itself, is a fail condition.
- Don't take wording from `harness/llm_mock.py`, `patches.json`, `evaluator/`, `tasks/val*`, `tests/fixtures/`, or copy `candidates/example_v1/` (counts as using the example). No hard-coding of task ids/fixtures.
- Never hand-edit program-generated evidence (`results/` traces, usage, gate report). Report tables must be generated from JSON (`report-tables`).
- `versions/ACTIVE` is managed by commands and must be v0 again before submitting.
- PREREG must be committed (CP2) before the candidate, and the candidate locked (CP3) before val runs (CP4).
- AI assistance must be declared in question 4 of `submission/REFLECTION.md`. No API keys in the repo (`.env.example` only).
- Submission details: `docs/SUBMISSION.md`; rubric: `docs/RUBRIC.md`; pitfalls: `docs/TROUBLESHOOTING.md`. `guide/index.html` is an offline interactive map.
