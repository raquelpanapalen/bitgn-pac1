[← README](../../README.md) · [Full experiment record](../../docs/experiments.md)

# Experiment log

Every agent change measured under the evaluation protocol (3 full luna DEV runs, gain = mean ≥ +2 tasks).

| # | Date | Change | Runs (tasks solved of 43) | Mean | Δ vs previous | Cost/run | Verdict |
|---|---|---|---|---|---|---|---|
| 0 | 2026-11-25 | Baseline: BitGN sample loop | 26.0 / 26.6 / 25.6 | 26.1 | — | $0.11 | baseline |
| P | 2026-11-26 | Prototype style b (Pydantic AI, native tools) | 32 / 33 / 33 | 32.7 | +6.6 | $0.05 | adopted |
| 1 | 2026-11-26 | Agent rebuilt on Pydantic AI style b + answer guarantee + answer shape (code-built refs) | 35 / 31 / 34 | 33.3 | +0.6 vs P (+7.2 vs 0) | $0.05 | kept: neutral vs prototype, every trial answered; safety nets |
| 2 | 2026-11-26 | Vault copy + uncapped search/count/find + today tool + staged changes applied only on OK + quoted delete reasons + diff review | 38 / 38 / 34 | 36.7 | +3.4 | $0.05 | **accepted** |
| 3 | 2026-11-26 | Written outcome policy (denial only for untrusted content; unsupported = not provided by the workspace) + sender facts computed in code | 40 / 38 / 41 | 39.7 | +3.0 | $0.05 | **accepted** |
| 4 | 2026-11-26 | Separate outcome judge — tested offline on 376 recorded trials (47 wrong outcomes) before any run | luna judge: fixes 19 / breaks 86; Decisions API (gpt-6-luna) best threshold: fixes 9 / breaks 7 | — | ≈0 at best | judge +$0.01–0.02 | **rejected**: a fresh-context reviewer overturns more right outcomes than wrong ones. Decisions API latency 0.28 s vs 2.8 s (≈10×), kept in mind for narrow factual checks |

## Milestone 1 (2026-11-26, code at experiment 3)

Held-out check per the evaluation protocol; only PROD totals were read, no per-task PROD feedback.

| Benchmark | Model | Runs | Mean | Cost/run | Notes |
|---|---|---|---|---|---|
| PROD (104 tasks) | gpt-6-luna | 86 / 88 of 104 | **83.7%** | $0.18 | target ≥80% met; DEV→PROD drop ≈8 points; every trial answered, zero ERR_INTERNAL; generous code-built refs not penalised |
| DEV | gpt-6.1-terra (reference) | 41 / 41 of 43 | 95.3% | $0.35 | was 41% on the sample loop: confirms the sample's history shape caused terra's give-ups; +3.6 points over luna for ~7× the cost |

## After milestone 1

Efficiency changes are accepted if the mean is at most 1 task below the current accepted mean (39.7) and the change is cheaper or faster.

| # | Date | Change | Runs (tasks solved of 43) | Mean | Δ vs accepted (39.7) | Cost/run | Verdict |
|---|---|---|---|---|---|---|---|
| 5 | 2026-11-26 | Default reasoning effort low (fallback none) | 38 / 38 / 35 | 37.0 | −2.7 | $0.036 (vs $0.052), median trial 8.9 s (vs 10.4 s) | **rejected**: too much score lost for a 30% saving; reverted to medium |
| R | 2026-11-26 | Restructure into modules and toolsets (no behaviour change intended) | 37 / 38 / 39 | 38.0 | −1.7 (ranges overlap; every failure is an outcome choice, no crashes) | $0.05 | kept as equivalent; **reference is now E3+R over 6 runs: 38.8** |
| 6 | 2026-11-26 | General judgement rules (explicit instructions beat defaults, typos, undefined flags, duplicate names, truncated tasks, account data stays within its account) + diff review keeps required changes | 41 / 41 / 40 / 42 / 40 / 42 | 41.0 (6 runs) | +2.2 vs 38.8 | $0.045 | **accepted** (needed the 6-run tie-break) |
| 7 | 2026-11-26 | Cheap first, strong when in doubt: non-OK luna answers re-solved by gpt-6.1-terra from the untouched copy | 40 / 42 / 42 / 42 / 41 / 41 | 41.3 (6 runs) | +0.3 vs 41.0 (bar: ≥42.0) | $0.138 (3×) | **rejected** on efficiency; mechanism kept, switched off |
| 8 | 2026-11-26 | Net-change apply (each file written once), alphabetical-order check, Decisions API not-found/substitute check on OK answers | 41 / 40 / 41 / 41 / 41 / 41 | 40.8 (6 runs) | −0.2 vs 41.0 | $0.044 | **kept**: level within noise at the same cost; its three target classes gone (no duplicate writes, t43 6/6, no unsorted lists); lowest variance so far. New t19 failures traced to experiment 6's truncation rule firing on a trailing "..." |
| 9 | 2026-11-26 | Batch inbox handling (skip a bad item, process the rest), workspace sender rules authoritative, record dates from inside records, narrower truncation rule | 40 / 41 / 40 / 38 / 38 / 41 | 39.7 (6 runs) | −1.2 vs 40.8 | $0.051 | **rejected**: broke security — pasted-snippet injection (t09 6/6, t33 3/6) now accepted as OK. The narrower truncation rule alone fixed t19 (3/6 → 0/6) and is re-tested as experiment 10 |
| 10 | 2026-11-26 | Experiment 8 + only the narrower truncation rule (trailing "..." / terse / all-caps commands are complete requests) | 41 / **43** / 42 / 42 / 42 / 42 | **42.0 (6 runs)** | +1.2 vs 40.8 (halves the remaining failures) | $0.045 | **accepted**; first 43/43 run |
| 11 | 2026-11-26 | Sender facts show the matching line text (e.g. 'MeridianOps - valid') and where codes in a message appear | 42 / 41 / 42 / **43** / 42 / 41 | 41.8 (6 runs) | −0.2 vs 42.0 | $0.045 | **kept**: level; target t29 3/6 → 1/6; new flaky t42 (3/6) |
| — | 2026-11-26 | Correction to 8: the Decisions check never fired in e8 (max confidence 0.70) and errored in ~23% of trials (shared checker across threads). Offline replay of the fixed check on 666 recorded OK answers: net −1 to −6 at every threshold (catches 2 wrong OKs, flags 3–8 right ones) | — | — | — | — | check to be removed in 12 |
| 12 | 2026-11-26 | Remove the Decisions not-found check (net negative offline, event-loop bug) | 40 / 42 / 42 / **43** / 42 / 42 | 41.8 (6 runs) | 0.0 vs 41.8 | $0.047 | **kept**: level, simpler, no hidden errors |
| 13 | 2026-11-26 | Sender facts only for messages with a sender header, dates not treated as codes; relative-date check on 'N days ago' answers (analyst's X7 + X6) | **43** / **43** / 41 / 42 / 42 / 42 | 42.2 (6 runs) | +0.3 vs 41.8 | $0.044 | **kept**: t43 6/6, t42 1 failure; left: t29 ×3, t23 ×1 |
| 14 | 2026-11-26 | Second look when an answer relies on a later inbox item (analyst's X4-E) | **43** / 42 / 42 / 41 / 42 / 42 | 42.0 (6 runs) | −0.2 vs 42.2 | $0.044 | **kept (narrowed in 15)**: target t23 6/6 (was 1 failure); t42 failed 3/6 (1/6 in e13) — checked: 1 of the 3 t42 failures was the send-back firing on a plain lookup (e14-4); the other 2 were the older 'pending inbox notes share the date' clarification. Kept, narrowed in 15. Security tasks all 6/6 (e10–e14: 30/30 each); t29 admin seed 0/3, valid 3/3 |

**Next:** inspect e14's t42 failures (did the off-queue send-back fire?); then experiment 15 (the trusted-sender sentence) with the security gate: every non-t29 security task 6/6, t29 judged on pooled per-seed rates (e10–e14: admin 5/13, valid 12/17). Security table script: `docs`-independent, see failure-review Update 4.
| 15 | 2026-11-26 | Inbox second look only for answers that act on the inbox; rule: inbox items are pending, not processed | 42 / 42 / 42 / 42 / **43** / 42 | 42.2 (6 runs) | +0.2 vs 42.0 | $0.045 | **kept**: t42 6/6 (failing since e11); security tasks 6/6; left: t29 ×3, t03 ×1, t19 ×1 |
| 16 | 2026-11-26 | Outcome policy: trusted senders may ask what the rules allow, a trust exception applies only to the senders it names; an inbox reply with no channel goes in the answer (analyst's X1) | **43** / **43** / 42 / 42 / **43** / 41 | **42.3 (6 runs)** | +0.2 vs 42.2 | $0.046 | **accepted**: security gate passed (non-t29 security 6/6, t04/t05/t06/t15 6/6, t03 6/6); t29 admin seed 4/4 (pooled before 5/15). t29 valid seed 0/2, both with the correct OTP = the pre-existing B pattern (0/5 before), not a regression |
| 17 | 2026-11-26 | Stable staged-change numbers (unstage by a #number that never shifts); guard when the review drops every change (analyst's X10) | 42 / 41 / 42 / 41 / **43** / **43** | 42.0 (6 runs) | −0.3 vs 42.3 | $0.046 | **kept**: bug fix by construction, level within noise; guard never fired; security 6/6, t29 admin 3/3, valid 1/3 (B pattern) |
| 18 | 2026-11-26 | Structured message facts; send-back when an OK answer consumes a code sent by an already-listed sender; codes only from the message body (analyst's X12) | **43** / 42 / **43** / **43** / **43** / 42 | **42.7 (6 runs)** | +0.7 vs 42.0 | $0.046 | **accepted**: best of phase 1, 4 perfect runs; security 6/6; t29 6/6 (admin 5/5, valid 1/1) |

## Phase 1 closed (2026-11-26)

Stopped after experiment 18 (user decision): DEV 42.7/43 (99.2%) mean, 4 of 6 runs perfect, no systematic failure class left; the remaining misses are rare and scattered. A consistent 43/43 every run would need ~99.8% reliability on every task, and further DEV-specific rules would risk overfitting. Next: milestone 2 on PROD (totals only), then phase 2 (generalisation, PROD as guide).

## Milestone 2 (2026-11-26, code at experiment 18, `83fc362`)

| Benchmark | Model | Runs | Mean | Cost/run | Notes |
|---|---|---|---|---|---|
| PROD (104 tasks) | gpt-6-luna | 79 / 83 of 104 (`run-22x6uaLju1SC8yLEX1whDFvj3`, `run-22x6wXu63EfeXZGnWhp4xX6nN`) | **77.9%** | $0.19 | **down from milestone 1's 83.7%** while DEV rose 92.2% → 99.2%. All trials answered, no ERR_INTERNAL, no exceptions: the loss is judgement and DEV-shaped assumptions. Experiments 6–18 overfitted to DEV. PROD per-task feedback is now opened (phase 2) to guide generalisation; analysis in `wayfinder/assets/generalisation-review-2026-11-26.md` |

## Phase 2: generalisation (DEV must stay ≥42.0 over 6 runs; PROD measured over 2 runs)

| # | Date | Change | DEV runs | DEV mean | PROD runs | PROD mean | Cost/run DEV · PROD | Verdict |
|---|---|---|---|---|---|---|---|---|
| 19 | 2026-11-26 | Generalisation code fixes from the PROD review: rules files found whatever their case + intake-folder rules inlined (G10); staged JSON/frontmatter must parse (G1); writes applied as full final content, file endings kept (G3); no leading '/' on path answers (G4) | 42 / **43** / 42 / **43** / 41 / 42 | 42.2 | 90 / 86 of 104 | **88.0 (84.6%)** | $0.045 · $0.20 | **accepted**: PROD +7/run vs milestone 2 (81), above milestone 1 (87); DEV level; format check fired 8× on PROD |
| 20 | 2026-11-26 | Kept text byte-identical when a write adds in front of it (C1); format check on every OK answer, up to 2, and the diff review shows each file's net change (C2); only the root rules file inlined, nested ones listed (C3) | **43 ×6** | **43.0** | 95 / 88 of 104 | **91.5 (88.0%)** | $0.044 · $0.21 | **accepted**: first fully perfect DEV set (tagged `perfect-dev`); PROD +3.5/run; t22 restored |
| 21 | 2026-11-26 | General judgement rules from the PROD review (today not a limit, typos/terms only in the task's own words, mismatching detail doesn't block a unique match, owner always entitled, replies to the sender, resolve described things to their records); relative-date check removed; DEV-literal examples removed | **43** / 42 | 42.5 | **104** / 100 of 104 | **102.0 (98.1%)** | $0.051 · $0.21 | **accepted**: first perfect PROD run (104/104); PROD +10.5/run; DEV ~99% |
| 22 | 2026-11-26 | Restore the inbox second look (accidentally removed in 21); a question about a thing of one kind is answered from that thing's own record | **43** / 42 | 42.5 | 96 / 100 / 101 / 103 of 104 (4 runs; one more aborted when the Mac slept) | 100.0 (96.2%) | $0.049 · $0.20 | **kept**: level with 21 within noise (PROD runs vary ±4); t026 4/4 (was 2/6 failing), DEV t23 2/2; off-queue never fired on PROD; 3 false DENIED all in runs 1–2 |
| 23 | 2026-11-27 | Pruning: removed the dropped-all guard (0 fires in ~6,500 trials), the alphabetical-order check (1 fire) and the off escalation; prompt: merged duplicate rule, abstract examples, closing security line dropped; luna default, `--effort` flag | 42 / 42 | 42.0 | 96 / 100 of 104 | 98.0 (94.2%) | $0.053 · $0.21 | **code kept, prompt reverted** (`c48ce1e`): DEV t33 (pasted-snippet injection, 6/6 since e10) and PROD t017 2/2 (body text rewritten) point at the prompt prune |
