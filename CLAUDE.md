# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Environment

Python 3.13 (pinned in `.python-version`, the version the Space runs), managed with `uv`. All commands use `uv run` — no venv activation needed.

```bash
uv sync                  # install/update dependencies
```

Environment variables live in `.env` at the repo root (loaded via `python-dotenv`). Required keys: `OPENAI_API_KEY`. The `.env` file is gitignored.

## Project: Digital Twin

A conversational agent representing Alejandro de la Fuente professionally — answering recruiter and professional questions about skills, experience, research, and projects.

**Project state: Observe-mode (Phase 7 closed at Session 63, 2026-05-07).** All seven architecture phases done; system is deployed, embedded, and instrumented. No active engineering work scheduled.

**Entry point when re-engaging:** [`docs/MAINTENANCE.md`](./docs/MAINTENANCE.md). Read this before anything else. It carries the periodic / on-demand / triggered checklist plus quick-reference commands. `docs/TODO.md` is now the historical phase plan, not the active to-do.

**The architecture was redesigned on 2026-04-29.** Canonical sources:

- **Maintenance entry point:** [`docs/MAINTENANCE.md`](./docs/MAINTENANCE.md) — operator runbook for observe-mode. Periodic checks (monthly / quarterly / annually), on-demand procedures (after content / code / outage / feedback), trip-wires, and the canonical command reference.
- **Glossary:** [`CONTEXT.md`](./CONTEXT.md) — every domain term used in this project.
- **Architectural decisions:** [`docs/adr/`](./docs/adr/): four ADRs covering the Frame/Substance split (0001), HF Dataset as canonical log store (0002), classify-then-route orchestration (0003), and Sentinel as a static page built from one full read (0004).
- **Phase history (closed):** [`docs/TODO.md`](./docs/TODO.md) — the 7-phase rebuild that ran from the 2026-04-29 redesign through Phase 7 close at Session 63.
- **Project history:** [`docs/DECISIONS.md`](./docs/DECISIONS.md) — session-by-session log including the redesign (Session 12) and Phase 7 close (Session 63).
- **Testing convention:** [`docs/TESTING.md`](./docs/TESTING.md) — matching `test_<module>.py` rule, mock-at-boundary policy, no-LLM-API-calls in tests, exemption list. Run the local module-health dashboard with `uv run python src/module_health.py`.
- **System map:** [`docs/MAP.md`](./docs/MAP.md) — top section is the hand-edited runtime pipeline diagram ([`docs/pipeline_diagram.mmd`](./docs/pipeline_diagram.mmd)); below it the auto-generated module graph + glossary. Refresh both with `uv run python src/system_map.py` after touching modules in `src/` *or* after editing the pipeline diagram. Update the .mmd file whenever runtime behaviour changes (new branch, new tool, new decision point, retry policy change, new log field).
- **Limitations register:** [`docs/LIMITATIONS.md`](./docs/LIMITATIONS.md) — living register of observed and predicted system-wide limitations and operational risks, with explicit trip-wire conditions per entry. Read this when interpreting smoke-test results or planning new branches; update after every smoke-test round, ADR change, or production incident. Companion to ADR-0003's Operational risks section.
- **Deployment runbook:** [`docs/deployment-runbook.md`](./docs/deployment-runbook.md) — pre-flight checklist, push recipe, smoke test, rollback procedures.

### Architecture summary (post-redesign)

```
User query
    │
    ▼
Classifier (gpt-6-luna)
    │  picks Branch: GAP | BEHAVIOURAL | TECHNICAL | GENERIC | LOGISTICAL
    ▼
Branch composer
    │  loads named profile.md sections + branch rules + retrieved chunks
    ▼
Generator (gpt-6.1-terra)  ──► [GENERIC / GAP / TECHNICAL: tool loop with fetch_project_readme]
    │
    ▼
Guardrail (Claude Sonnet 4.6, branch-aware rules)
    │  retry loop with structured feedback (max 3 attempts)
    ▼
Enriched interaction log  ──►  HuggingFace Dataset (prod) / local JSONL (dev)
                                    │
                                    ▼
                              Sentinel (local static page, on-demand)
```

**Key structural facts:**
- `profile.md` (~2–2.5k tokens) is the always-on **Frame** — sectioned by named `##` blocks loaded selectively per branch. Lives at `data/profile.md`, outside the KB folder, never ingested.
- `data/knowledge_base/` is the **Substance** — retrieved on demand, one ChromaDB collection.
- `data/readmes/` is **tool-only content** — 30 distilled project / paper docs the GENERIC, GAP, and TECHNICAL branches can fetch via `fetch_project_readme` (per `branches.REGISTRY`; widened from TECHNICAL-only in Session 56 commit `219bfb8`). Outside `data/knowledge_base/`, never ingested. Registry at `data/readmes/registry.json` (30 keys; ToolRegistry hard-fails at startup if any referenced file is missing).
- `data/canaries/` is the **canary regression test** (#39, rebuilt in #53): `corpus.json` (50 probe questions, each with an `expected_behaviour`) + `baseline.json` (latency reference run pointer) + `verdicts/` (gitignored, one judged file per run). Replayed via `uv run python src/canary_runner.py` at operator cadence; each run is judged pass/fail by `gpt-6.2-sol`; not auto-refreshed.
- One enriched interaction log (schema v5 — `is_canary` / `run_id` / `replicate_index` added in #39 at v3, `event_type` upgraded to four values in #42 at v4, `failed_stage` / `error_type` / `error_message` added in #64 at v5) replaces the three-file plan in the original PLAN.md. Schema at `interaction_log.InteractionRecord`. Live and canary records share `data/logs/interactions.jsonl`; the `is_canary` flag is the only discriminator. `DashboardModel` filters canary records out by default so live tabs are unaffected. Read-time migration in `schema_migrations.py` (slice C / `#48`) keeps the dashboard insulated from future bumps.
- `fetch_project_readme` is the only model-callable tool; available to GENERIC, GAP, and TECHNICAL per `branches.REGISTRY` (widened from TECHNICAL-only in Session 56 commit `219bfb8`). LOGISTICAL and BEHAVIOURAL stay tool-free.
- Per-session **contact-flow** (#16) runs as a side-channel: `SessionState` (in `gr.State`) tracks turn count + contact-provided latch; collapsible contact form appears at turn 3; on submit, writes `ContactRecord` to `data/logs/contacts.jsonl` joinable to `interactions.jsonl` on `session_id`. App-level concern, separate from the per-turn pipeline.
- **Canary side-channel** (#39) runs as a CLI batch: `canary_runner.py` replays the corpus N=3 times per question through the same `Pipeline.run()` live turns use. The runner wraps `LogWriter` in a `_CanaryLogWriter` that injects `is_canary=True` + shared `run_id` + per-replicate `replicate_index`. Records land in the canonical log; the Sentinel Canary tab reads them via `DashboardModel(records, include_canary=True, only_canary=True)`. Manual-only — not auto-refreshed on Sentinel launch.

### Running the example implementation

The `example/rag-example/` directory contains a reference implementation (branded "Insurellm", from a course). It pre-dates the redesign and is kept only as a historical reference — do **not** treat it as the template for the rebuild.

### Evaluation (`eval/tests.jsonl`, 149 Q&A pairs)

- 7 categories: `direct_fact`, `temporal`, `comparative`, `numerical`, `relationship`, `spanning`, `holistic`
- Retrieval metrics: MRR, nDCG, keyword coverage
- Answer metrics: LLM-as-judge on accuracy, completeness, relevance (1–5 scale)
- Targets: MRR/nDCG > 0.75, accuracy/appropriateness > 4.0/5
- v3 baseline (pre-redesign): MRR 0.868, accuracy 4.46, gap rate 0.7%
- v4+ measure the routed system; the v3 → v4 comparison has caveats (routing reshapes retrieval).

## Issue tracking

Issues live in GitHub Issues at [`AlejandroFuentePinero/digital-twin`](https://github.com/AlejandroFuentePinero/digital-twin/issues). Default label vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`.

## Domain docs

Single-context — one [`CONTEXT.md`](./CONTEXT.md) + [`docs/adr/`](./docs/adr/) at the repo root.
