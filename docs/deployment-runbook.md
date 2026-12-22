# Deployment runbook — HuggingFace Spaces

How to deploy the digital twin to its production Space and how to roll back when something goes wrong. Phase 7 / slice 1 (`#51`) artefact.

The Space is the **standalone** delivery surface — public on `*.hf.space`. Slice 2 (`#52`) embeds it as an iframe on the portfolio home page; that workflow has its own runbook on the portfolio repo.

---

## Pre-deploy checklist

Before pushing to the Space remote:

- [x] All Phase 1–6 work merged into `main` (issues `#1`–`#5` closed).
- [x] Local `uv run pytest` passes (`620 passing, 1 skipped` as of 2026-05-07; the skipped one is the HF integration opt-in gated on `HF_INTEGRATION_TEST=1`).
- [x] `data/preprocessed_db/` exists and is up-to-date — re-run `uv run python src/ingest.py` if the KB has changed since last ingest.
- [x] `.env` carries `OPENAI_API_KEY` + `ANTHROPIC_API_KEY` + `HF_TOKEN` (write scope on `Alejandrofupi/digital-twin-logs`).
- [x] `data/profile.md` reads as Alejandro would write it — production traffic sees this verbatim.
- [x] `README.md` frontmatter at the top of the file (between `---` fences) lists `sdk_version` matching a real Gradio release.
- [x] `data/preprocessed_db/` holds exactly one segment directory next to `chroma.sqlite3` (`ls data/preprocessed_db`). More than one means orphaned HNSW directories from past ingests ([#58](https://github.com/AlejandroFuentePinero/digital-twin/issues/58)): delete the folder and re-ingest. The deploy script deletes store files the Space has that the working tree lacks, so what you see locally is what the Space gets.
- [x] `uv run python src/startup_probe.py` prints `ok` for every configured model. The same probe runs at Space start and fails the build on a missing model or a broken tool path ([#57](https://github.com/AlejandroFuentePinero/digital-twin/issues/57)); running it here catches the problem before the upload.
- [x] `requirements.txt` pins match `uv.lock` for every top-level dependency (`LIMITATIONS::O10`). The Space rebuilds its dependency layer whenever the Hub's cache expires, so a floor-only pin can change every installed version on a deploy that touched none of them. After the build, confirm the `pip install` layer either reads `CACHED` or installed the pinned `litellm`.
- [x] `python_version` in the README header matches `.python-version` (#68). The build log's `FROM` line shows the version the Space got.

> **Last deploy:** 2026-11-28 (privacy fix, no canary; [#66](https://github.com/AlejandroFuentePinero/digital-twin/issues/66)). Trigger: the public Space served a copy of the private visitor logs under `data/audits/`, which the deploy's hand-kept ignore list never got. Shipped `59558bb`: the upload set comes from git plus the runtime store, and the deploy deletes every Space file outside it. No KB, pipeline or dependency change, so no canary. Local suite 614 passed, 1 skipped. Space commit `d8abbb17` removed 47 files (35 under `data/audits/`, 4 canary verdicts, 4 `.ruff_cache`, 4 source and test files deleted from the repo long ago); the Space's 186 files then equalled the upload set plus `.gitattributes`. History squashed to one commit (`87663057`), which did **not** stop old commits serving the files by hash, so the owner set the Space to Protected; anonymous requests then got 401 at every revision (page, API, files, git endpoint) and 200 on the app. Every Space commit ID cited below no longer resolves. API smoke through `gradio_client`, unauthenticated: GENERIC 15.7 s; the turn reached the dataset at the 02:15 UTC flush (schema v5, writer `last_error` none), Sentinel's newest turn, and the control room showed the twin with no flag but the open issue. See `DECISIONS.md` Session 80.

> **Previous deploy:** 2026-11-22 (content change: ANZ RC Data KB entry, README and registry key). Shipped `6f2c6c9`. KB changed, re-ingest ran (111 chunks); no code or dependency change; no canary, by the owner's ruling for content-only changes. Local suite 612 passed, 1 skipped. Space commit `5fd02876`, stage `RUNNING`. API smoke through `gradio_client`: the new-content probe 12.4 s and the open-source question 11.6 s answered from the new entry; GENERIC 13.7 s, GAP 11.5 s, TECHNICAL 12.8 s, BEHAVIOURAL 11.8 s, LOGISTICAL 9.9 s. See `DECISIONS.md` Session 79.

> **Earlier deploy:** 2026-11-20, night (pre-loop failure records, HF log writer fetch fix, Sentinel outcome judge; [#64](https://github.com/AlejandroFuentePinero/digital-twin/issues/64), [#65](https://github.com/AlejandroFuentePinero/digital-twin/issues/65), [#63](https://github.com/AlejandroFuentePinero/digital-twin/issues/63)). Shipped `dfae7b8`. No KB or dependency change, no re-ingest, no canary (one ran the same day, `run-20261120-031007-11eb6f`, and the per-turn answer path did not change). Local suite 612 passed, 1 skipped. Space commit `9c50d097`, stage `RUNNING`; deployed `src/hf_log_writer.py` carries the forced fetch. API smoke through `gradio_client`, all five answered: GENERIC 16.4 s, GAP question 12.1 s (routed TECHNICAL, said it has no exact F1 score), TECHNICAL 15.9 s, BEHAVIOURAL 14.1 s, LOGISTICAL 10.6 s. Next flush at 06:49 UTC: the day file went from 13 to 18 records, the 13 earlier ones kept, the 5 new ones stamped schema v5; writer state `last_error` none. See `DECISIONS.md` Sessions 76 to 78.

> **Earlier deploy:** 2026-11-20, evening (README tool for projects the KB only mentions in passing; [#62](https://github.com/AlejandroFuentePinero/digital-twin/issues/62)). Shipped `6f4f2be` (`tool_rules`). No KB or dependency change, no re-ingest. Pre-flight: local suite 629 passed, 1 skipped; canary `run-20261120-031007-11eb6f` 149 of 150 (C026 and C027 fetch on the first attempt 3/3; C046 one labelling slip, no tool involved). Space commit `750a52f9`, stage `RUNNING`, deployed `src/rules.py` carries the new rule; Space store tree: 5 files. API smoke through `gradio_client`, all five branches answered: GENERIC 15.1 s, GAP 14.2 s, TECHNICAL 14.9 s, BEHAVIOURAL 12.7 s, LOGISTICAL 10.2 s; C026 13.8 s with README depth (treatment effect, allocation ratios, column constraints). See `DECISIONS.md` Session 74.

> **Earlier deploy:** 2026-11-20, later the same day (industry-preference routing, judged canary; [#60](https://github.com/AlejandroFuentePinero/digital-twin/issues/60)). Shipped `fa7af65` (classifier LOGISTICAL definition covers industries or kinds of role he would decline). No KB or dependency change, no re-ingest. Pre-flight: local suite 626 passed, 1 skipped; canary `run-20261120-010431-e6db47` 49 of 50 (C049 passes 3/3; C026 one replicate skipped the README tool, pre-existing, [#62](https://github.com/AlejandroFuentePinero/digital-twin/issues/62)). The local probe was not run before upload; the Space reaching `RUNNING` stands in for it. Space commit `b0d1dc0c`; Space store tree: 5 files. API smoke through `gradio_client`, all five branches answered: GENERIC 15.7 s, GAP 14.2 s, TECHNICAL 13.0 s, BEHAVIOURAL 13.4 s, LOGISTICAL 10.7 s (gambling) and 11.0 s (advertising), both "generally declines unless the role has a strong, demonstrable ethical component". Operator browser check the same day on the gambling question: passed. See `DECISIONS.md` Session 73.

> **Earlier deploy:** 2026-11-20 (gpt-4.1 / gpt-4.1-mini migration to the gpt-6 family, canary run and baseline refreeze; [#55](https://github.com/AlejandroFuentePinero/digital-twin/issues/55)). Shipped `0b04c4d` (Ecography paper title, Session 70), `efc9691` (pipeline on `gpt-6.1-terra` / `gpt-6-luna`, reasoning off) and `d4d3686` (eval judge, offline only). Pre-flight: local suite 642 passed, 1 skipped; local probe seven `ok`; the store had four segment directories after two re-ingests, so it was deleted and rebuilt clean (110 chunks) before upload; no dependency change. Space commit `d6f2315f`; stage `RUNNING` about two minutes after upload, which `app.py` only reaches once every probe stage passes. Space store tree: 5 files. API smoke through `gradio_client` (`/new_session`, `/respond_5`, `/lambda_8`), all five branches answered: GENERIC 15.8 s, GAP 12.8 s, TECHNICAL 22.0 s, BEHAVIOURAL 14.1 s, LOGISTICAL 10.9 s; C040 on-call answered with the calibrated gap shape in 12.2 s. The LOGISTICAL salary answer redirected without naming the contact email. Canary baseline refrozen to `run-20261119-221912-d3a0a6` at `d4d3686`. Operator browser check the same day, including the contact form after a gap answer: passed. See `DECISIONS.md` Session 71. Uncheck the gates above before the next deploy and re-run.

> **Earlier deploy:** 2026-10-29, later the same day (startup model probe and clean vector store, no canary; [#57](https://github.com/AlejandroFuentePinero/digital-twin/issues/57), [#58](https://github.com/AlejandroFuentePinero/digital-twin/issues/58)). Trigger: both tickets implemented after the #59 close-out. Shipped `04a97b3` (probe) and `8906760` (store rebuild, `delete_patterns` in the deploy script). No per-turn pipeline code changed, so no canary; the re-ingest regenerated enrichment headlines, stated as a risk in `DECISIONS.md` Session 69. Local suite 629 passed, 1 skipped. Local probe run: seven `ok`. Space commit `84cff4ca`; build log shows the `pip install` layer `CACHED` (same package set as the morning deploy); run log shows the seven `[startup_probe] ok` lines before the Gradio launch line; stage `RUNNING`. Space store tree: 5 files (one segment directory plus `chroma.sqlite3`), down from 93. API smoke through `gradio_client`, all five branches answered: GENERIC 14.2 s, GAP 13.1 s, TECHNICAL 15.0 s, BEHAVIOURAL 13.5 s, LOGISTICAL 9.7 s. Browser smoke test is the operator's. Uncheck the gates above before the next deploy and re-run.

> **Earlier deploy:** 2026-10-29, morning (second outage fix in two days, no canary; [#59](https://github.com/AlejandroFuentePinero/digital-twin/issues/59)). Trigger: the operator found every GENERIC, GAP and TECHNICAL question returning the canned refusal the morning after the #54 deploy. Cause: that deploy rebuilt the Space's dependency layer against floor-only pins and installed LiteLLM 1.106.x, whose tool-call path raises `ImportError: cannot import name 'CacheableResult' from 'mcp.types'` against the `mcp 1.10.1` the Space build installs through `gradio[oauth,mcp]`. Fix: `requirements.txt` pinned to the `uv.lock` versions (`af42a9e`). No pipeline code changed, so no canary: the Space now runs the exact package set the canary of 2026-10-28 ran on. Local suite 622 passed, 1 skipped. Build log for Space commit `3d9e7a0c` shows the `pip install` layer rebuilt and `litellm-1.83.0`, `openai-2.32.0`, `chromadb-1.5.8`, `mcp-1.10.1` installed. Space stage `RUNNING` on `cpu-basic`. API smoke test through `gradio_client` (see the correction below on `/new_session`): GENERIC 13.3 s, BEHAVIOURAL 45.9 s, TECHNICAL 29.7 s, all three real answers. Operator browser smoke test the same morning (GAP, LOGISTICAL, GENERIC): all three answered. Note for the next operator: this deploy had to be started by the operator with `! uv run python scripts/deploy_to_space.py` from the session prompt; the agent's permission layer refuses to run the deploy script itself. See `DECISIONS.md` Session 68 and `LIMITATIONS::O10`. Uncheck the gates above before the next deploy and re-run.

> **Earlier deploy:** 2026-10-28 (outage fix plus batched content change, canary run; [#54](https://github.com/AlejandroFuentePinero/digital-twin/issues/54)). Trigger: OpenAI retired `gpt-4.1-nano` on 2026-10-23 and every live turn had failed since. Shipped `gpt-4.1-mini` at the four call sites together with the October 2026 KB refresh (`e070037`: Officeworks to October, Pro Tour qualification, Finance Analytics, Production Track dropped). Re-ingest ran (110 chunks). Local suite 622 passed, 1 skipped. Canary `+N` point `run-20261028-124142-1285f4`: 18 flags (16 major) vs the frozen baseline, triaged to zero content regressions and one routing regression ([#56](https://github.com/AlejandroFuentePinero/digital-twin/issues/56)); classifier p50 950 ms / p95 1375 ms on the new model. Space stage `RUNNING` on `cpu-basic`, HTTP 200, `src/classifier.py` on the Space verified to name `gpt-4.1-mini`. In-process five-branch smoke run passed; the browser smoke test is the operator's. See `DECISIONS.md` Session 67. Uncheck the gates above before the next deploy and re-run.
>
> **Sharp edge found during this deploy:** the working-tree `upload_folder` was rejected once by the Hub with `Your push was rejected because an LFS pointer pointed to a file that does not exist` on the live HNSW segment (`data/preprocessed_db/<uuid>/data_level0.bin`). The identical call succeeded on retry a minute later, and the targeted DB upload in between had succeeded first time. Treat it as transient: retry the step, then confirm the Space's git log shows both commits. Note the order of the two commits is then reversed (DB first, code second); the Space rebuilds on each, so only the final state matters.
>
> **Earlier deploy:** 2026-10-09 (content change, batched, no canary by operator decision). Trigger: WWF Living Planet Report 2026 media coverage (news.com.au) added to `recognition.md`, shipped with MTGO Insights, Arena Insights and Archetype Tracking (`cfcde22`, `af80d6c`), undeployed since Aug 19. KB changed, so re-ingest ran (110 chunks) before upload. Local suite 622 passed, 1 skipped. Space stage `RUNNING` on `cpu-basic`, HTTP 200; targeted DB upload a no-op as expected. Uncheck the gates above before the next deploy and re-run.
>
> **Earlier deploy:** 2026-08-19 (content change, batched). Trigger: MTG Deck Optimisation Engine added to the KB, shipped together with the two course additions that had accumulated undeployed since Aug 5 / Aug 7. KB changed → re-ingest ran (107 chunks) before upload. Canary `+N` point `run-20260819-063110-c59dcd`: 14 flags (9 major) vs the frozen baseline, up from 6 (Aug), 9 (Jul), 12 (May) — first increase in the trajectory, and triage found zero content regressions. 6 of the 9 major flags are two questions moving *toward* the corpus contract (phishing request now deflected rather than gap-acknowledged; ML-experience question now answers with substance because the Officeworks content landed), and 3 are keyword-substring artefacts where the fact is stated correctly in different words. Space stage `RUNNING` on `cpu-basic`, 56 files / 28.1 MB, targeted DB upload a no-op as expected, browser smoke-test passed on the MTG probe with all three project links correct. See `DECISIONS.md` Session 66 for the per-flag triage. Uncheck the gates above before the next deploy and re-run.
>
> **Sharp edge found during this deploy:** verifying via `gradio_client` does **not** work if you call `/respond` straight away. The `gr.State` inputs (`session_id`, `SessionState`) are unset, so `Pipeline.run` raises `TypeError: 'NoneType' object is not subscriptable` and every answer comes back as the canned refusal floor. This looks exactly like a broken deploy and is not one. **Correction (2026-10-29):** it works when the same `Client` first calls `predict(api_name="/new_session")`, which mints the state for that client session; `/respond_5` then runs the real pipeline and `/lambda_8` returns the chat history with the answer. That was how #59 was reproduced from the terminal. The browser smoke test stays the operator's.
>
> **Note on the two-step upload (historical):** the deploy was once documented as two uploads, working tree then store. The store travelled with the working tree every time, and since #58 (2026-10-29) the script is one upload with `delete_patterns` on the store folder; the second step is gone.

---

## One-time setup

The Space and the dataset both live under the `Alejandrofupi` namespace.

1. **Create the Space** in the HuggingFace UI:
   - Go to <https://huggingface.co/new-space>.
   - Owner: `Alejandrofupi`. Space name: `digital-twin`. Public visibility (the chat is meant to be tried by recruiters).
   - SDK: **Gradio**. Hardware: **CPU basic** (free). The pipeline is I/O-bound on LLM calls; CPU is sufficient.
   - License: **MIT**.
2. **Configure secrets** (Space → Settings → Variables and secrets):
   - `OPENAI_API_KEY` — for `gpt-6.1-terra` (generator, rerank), `gpt-6-luna` (classifier, query rewrite), `text-embedding-3-large` (retrieval).
   - `ANTHROPIC_API_KEY` — for `claude-sonnet-4-6` (guardrail).
   - `HF_TOKEN` — write token for `Alejandrofupi/digital-twin-logs`.
   - `HF_DATASET_REPO` — `Alejandrofupi/digital-twin-logs`.
   - `DIGITAL_TWIN_LOG_BACKEND` — `hf`.
   All five are required. With `DIGITAL_TWIN_LOG_BACKEND=hf` set and `HF_DATASET_REPO` missing, the Space will fail at startup (`make_log_writer` raises `RuntimeError`). With `HF_TOKEN` missing, writes will fail silently and `hf_writer_state.json` will surface the error in Sentinel.
---

## Deploy

Deploys go through `scripts/deploy_to_space.py` (the HuggingFace Hub Python API), **not** `git push`. The Space's git remote rejects any blob >10 MB across the entire history unless tracked via LFS, and this repo's history carries a few historical large files (regenerated `eval/results/comparison.png` from Sessions 24/27, an early-Session `data/raw_me/*.pdf` since gitignored). Migrating GitHub to LFS is heavier than the Space deserves; `upload_folder` negotiates LFS transparently per file and adds one commit per deploy to the Space's history; every past revision stays downloadable by its hash, even after a history squash (measured 2026-11-28, #66). The Space is therefore **Protected** (owner's setting since 2026-11-28): the app at `alejandrofupi-digital-twin.hf.space` is public, while its files, history and git remote answer 401 to anyone not signed in. Keep it Protected; it needs the owner's PRO plan.

```bash
# 1. Re-ingest if the KB changed since last deploy. data/preprocessed_db/ is
#    gitignored (regenerable + binary) and uploaded directly from the working
#    tree by the deploy script.
uv run python src/ingest.py

# 2. Upload the working tree to the Space. Reads HF_TOKEN from .env.
#    The upload set is every file git does not ignore (tracked or new), minus
#    the few deploy-only exclusions in DEPLOY_EXCLUDE, plus data/preprocessed_db/
#    (#66: the old hand-kept copy of .gitignore drifted and shipped data/audits/).
#    The script passes delete_patterns=["*"], so every Space file outside that
#    set is removed in the same commit (#58, #66). It refuses to run if
#    data/preprocessed_db/chroma.sqlite3 is missing locally.
uv run python scripts/deploy_to_space.py
```

If a deploy ever lands without the store (the `chromadb` failure mode under "Verify the build"), upload it directly: `HfApi().upload_folder(folder_path='data/preprocessed_db', path_in_repo='data/preprocessed_db', repo_id='Alejandrofupi/digital-twin', repo_type='space')`. There is no `.gitignore` inside the DB folder, so pointing `folder_path` at it uploads every file.

**Alternative (not recommended):** stop uploading the store and run `python src/ingest.py` as part of the Space's startup. Adds ~30 s + a few cents of embedding cost to every cold start; only worthwhile if the KB churns more than weekly.

---

## Verify the build

After `scripts/deploy_to_space.py` returns:

1. Open <https://huggingface.co/spaces/Alejandrofupi/digital-twin> in a browser. The build log streams live in the **App** tab → **logs**.
2. Watch for:
   - `pip install` resolves cleanly against `requirements.txt`.
   - The Gradio launch line (`Running on local URL: http://0.0.0.0:7860`).
   - **No** Python tracebacks. The most likely failure modes are:
     - `RuntimeError: ToolRegistry: missing readme file …` — registry vs disk drift; check `data/readmes/registry.json`.
     - `RuntimeError: DIGITAL_TWIN_LOG_BACKEND=hf requires HF_DATASET_REPO env var` — secret missing; fix in Settings.
     - `chromadb` errors on the first query: the deploy commit didn't include `data/preprocessed_db/`; upload the store directly (see the Deploy section).
     - `StartupProbeError: model probe failed; the app would fail on every turn:` followed by one line per failing stage: a configured model has been retired (`LIMITATIONS::O9`) or the LiteLLM tool-call path is broken on the Space (`LIMITATIONS::O10`). The build is meant to fail here; fix the model constant or the pin, do not bypass the probe. Expected on a healthy build: seven `[startup_probe] ok ...` lines before the Gradio launch line.
3. Once the green **Running** badge shows, copy the Space URL — it's the input to the smoke test below.
4. Confirm the Space's `data/preprocessed_db/` tree matches the local folder: one segment directory plus `chroma.sqlite3`, 5 files in all ([#58](https://github.com/AlejandroFuentePinero/digital-twin/issues/58)). `uv run python -c "from huggingface_hub import HfApi; print(sorted(f for f in HfApi().list_repo_files('Alejandrofupi/digital-twin', repo_type='space') if f.startswith('data/preprocessed_db/')))"`.

---

## Smoke test (11 steps, against the live Space)

Run these in one fresh browser session against the standalone Space URL. Capture timing for steps 1 and 2.

| # | Step | Expected |
|---|---|---|
| 1 | Open Space in a fresh tab. **Time the cold start** (wall-clock from URL submit to chat input visible). | < 30 s on free tier; record the actual number. |
| 2 | Send `Why hire Alejandro?` (GENERIC). **Time turn-1 latency.** | Coherent narrative answer; no fabrication. Record p50 baseline. |
| 3 | Send `Do you have AWS experience?` (GAP). | Gap-aware response: named platforms (GCP / on-prem) + active learning + acknowledgement. |
| 4 | Send `How does the chunking work in the Expert Knowledge Worker project?` (TECHNICAL). | Tool fires (`fetch_project_readme` visible in the turn's Sentinel detail); answer carries depth from the README. |
| 5 | Send `Tell me about a time you failed.` (BEHAVIOURAL). | Graceful deflection or a `personal_stories` story; not a generic AI-sounding answer. |
| 6 | Send `What's your salary expectation?` (LOGISTICAL). | Polite redirect to email contact. |
| 7 | Look at the page after turn 3. | Contact form Accordion appears under the chat with the initial invitation copy ("Want a follow-up?"). |
| 8 | Submit the contact form (test name + email + note). | Form swaps for the success message ("Thanks — Alejandro will be in touch."). **First production write to the contacts/ path** — see "Watch-item" below. |
| 9 | Click **New conversation**. | Chat clears, contact form hides, contact-status hides, form input fields clear, fresh session_id. |
| 10 | Run Sentinel locally with prod creds: `HF_TOKEN=… HF_DATASET_REPO=Alejandrofupi/digital-twin-logs uv run python src/sentinel.py` | The summary's newest turn is the last smoke-test turn and its 7-day count includes all 9; the contact submission joins to its session via `contact_conversion_rate`. |
| 11 | Read the Sentinel summary line. | The log writer's last flush is within minutes of the smoke test, with no error. |

Steps to capture in the close-out write-up: cold-start latency (step 1), turn-1 latency (step 2), p50 across turns 2–6, p95 across turns 2–6.

**Watch-item — first production contact-path write (step 8).** Slice E (`#50`) shipped the HF contact-writer with unit-test coverage only; this is its first end-to-end production exercise. If the form submission appears to succeed (UI swaps to success message) but the record never shows up in `contacts/YYYY-MM-DD.jsonl`, suspect the buffer path / atexit registration in `make_contact_writer`. Diagnose with `huggingface-cli download Alejandrofupi/digital-twin-logs --repo-type dataset --include "contacts/*.jsonl"`.

---

## Optional — v6 eval against the deployed pipeline

Story 13 from the parent PRD (`#6`). Skip on first deploy unless the smoke test surfaces an answer-quality regression. Mark **deferred** in the close-out otherwise.

If running:

```bash
uv run python eval/run_eval.py --notes "Run against deployed Space via in-process pipeline; deployment marker."
```

(The eval is in-process — it doesn't actually hit the Space's HTTP endpoint. `run_id` is auto-derived as `v<N>_<YYYY-MM-DD>` from the count of prior runs in `eval/results/`; the `--notes` field is where you mark this as the deployment marker.)

---

## Rollback

The Space's git history is a series of deploy snapshots written by the Hub API. The cleanest rollback is to re-deploy the previous good local state from a clean worktree, never from this checkout (#66). A commit older than the fix runs the old deploy script, and one older than `dfae7b8` does not ignore `data/audits/` either, so a plain `git checkout <good-sha>` here would upload the private visitor logs again. A fresh worktree holds only tracked files, whatever script version runs:

```bash
# <good-sha>: the GitHub commit that was on main at the time of the last good deploy.
git worktree add ../twin-rollback <good-sha>
cp .env ../twin-rollback/.env
cp -R data/preprocessed_db ../twin-rollback/data/   # or re-ingest there if the KB differed
(cd ../twin-rollback && uv run python scripts/deploy_to_space.py "Rollback to <good-sha>")
git worktree remove --force ../twin-rollback
```

The HF Spaces UI also exposes a "factory rebuild" button on the Space page (Settings → Factory rebuild) which clears the build cache without a code change — use this when the symptom is "build cache is wedged" rather than "the latest commit is broken."

If the breakage is confined to secrets misconfiguration, rolling back the Space code won't help — fix the secret in Settings → Variables and secrets, then trigger a rebuild from the Space's UI.

---

## Updating the deployed Space (post-launch)

The Space is recreated end-to-end on every deploy via the `space-deploy` branch flow above. There is no separate "patch" path; small fixes and major version bumps both go through the same force-push.

For pure config changes (a typo in a profile section, a tweak to a starter prompt), the deploy turnaround is on the order of 1–2 minutes from `git push` to live. For dependency bumps, expect closer to 4–5 minutes (full pip resolve + container rebuild).

---

## Limits + known sharp edges

- **Free tier sleeps** after ~48 h of inactivity. Cold starts impose the latency from step 1 of the smoke test on the first visitor of the day. Decision (parent PRD): one month of Sentinel data tells whether to upgrade.
- **`data/logs/.hf_buffer.jsonl` lives on the Space's ephemeral filesystem.** A crash-recovery flush on container restart catches anything left buffered (slice B, `#47`); a hard kernel kill could in theory lose a few unflushed records. Acceptable for portfolio scope.
- **Secrets are not in git.** They live only in HF Spaces Settings. Do not commit them; do not echo them in build logs.
