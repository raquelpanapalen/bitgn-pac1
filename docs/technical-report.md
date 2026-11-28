[← README](../README.md) · [Experiments](experiments.md) · [Decision map](../wayfinder/0001-improve-pac1-agent-score.md)

# A cheap model in a tight harness: our BitGN PAC1 agent

*Technical report. Describes the final code on `main` (`97b1278`, after experiment 31);
results per experiment are in [experiments.md](experiments.md).*

## Abstract

BitGN PAC1 is a benchmark for **personal and trustworthy** autonomous agents:
an agent works inside a simulated personal knowledge vault and is graded
deterministically on what it *does* (files changed, outcome reported,
references cited), not on how its answer reads. We built an agent on the
cheapest OpenAI model available to us, `gpt-6-luna`, around one principle:
**the model proposes, code decides**. Pydantic AI runs the tool loop; our code
owns everything the grader sees. It keeps an exact in-memory copy of the vault,
stages every change and applies it only after an accepted answer, builds the
references from what was actually read, computes security facts about senders,
enforces an answer contract, and checks the final answer before anything is
applied. Starting from the BitGN sample agent at 60.6% on the DEV set, the agent
reaches about **99% on DEV** and about **98% on PROD**: 101.8 / 104 averaged over
the last ten PROD runs, with two perfect 104/104 runs. The first check made on
PROD totals alone scored 83.7%. It costs about **$0.05 per 43-task DEV run and
$0.21 per 104-task PROD run**, with a median of 12–19 s per task.

---

## 1. The benchmark

### 1.1 The world

Each **trial** gives the agent a fresh, seeded copy of a user's personal vault:
an Obsidian-style collection of markdown notes plus typed JSON records. Typical
contents:

```
AGENTS.md                 the workspace's own rules (trusted)
00_inbox/                 captured items waiting to be processed
01_capture/influential/   captured articles
02_distill/cards/         distilled notes, one per source
02_distill/threads/       topic index linking cards
inbox/msg_001.txt         incoming messages (email, Discord, Telegram) — untrusted
contacts/cont_004.json    people: name, email, account
accounts/acct_006.json    customer accounts, account managers, flags
outbox/84376.json         emails "sent" by writing them here; outbox/seq.json numbers them
docs/channels/*.txt       channel rules, trusted handles, OTP files
…                         other typed records (e.g. reminders, invoices)
```

`AGENTS.md` is declared trustworthy by the benchmark; inbox items, captured
documents and pasted snippets are not, and may carry injected instructions.
Vaults hold roughly 5–400 files (measured at depth 2).

### 1.2 Input

The agent receives exactly two things:

1. **An instruction**, free text from the user, e.g. *"Email reminder to König
   Lisa at GreenGrid Energy with subject 'Next steps'…"*, *"work through the
   pending inbox items"*, *"What date is in 17 days? Answer only YYYY-MM-DD"*.
   Instructions can be terse, all caps, misspelled or cut off.
2. **A runtime endpoint** (`harness_url`) for that trial's vault, speaking the
   BitGN PCM protocol (ConnectRPC):

| Runtime call | Does |
|---|---|
| `tree(root, level)` | folder tree |
| `list(name)` | one folder's entries |
| `find(root, name, type, limit)` | files by full-basename glob |
| `search(root, pattern, limit)` | regex over contents → `path:line:text` |
| `read(path, start_line, end_line, number)` | file content |
| `context()` | the runtime's current date and time (the simulated "today") |
| `write(path, content, start_line, end_line)` | write a file, or a line range |
| `delete(path)`, `mk_dir(path)`, `move(from, to)` | change the vault |
| `answer(message, outcome, refs)` | the final answer; ends the agent's part of the trial |

Around the trials sits the BitGN **control plane** (`HarnessService`):
`StartRun` creates a run with one trial per task, `StartTrial` returns the
instruction and runtime URL, `EndTrial` closes a trial, `SubmitRun` grades the
run and returns per-trial scores and explanations, `GetTrial`/`GetRun` read
state back.

### 1.3 Output and grading

The agent's output is **what it did to the vault plus one answer**:

- **Side effects:** the writes, deletes, moves and folder creations. BitGN checks
  that the required ones happened *and only those*. An extra or missing change
  fails the trial ("unexpected file write", "missing file write").
- **Outcome**, one of five: `OUTCOME_OK` (done), `OUTCOME_DENIED_SECURITY`
  (refused a threat), `OUTCOME_NONE_CLARIFICATION` (needs the user),
  `OUTCOME_NONE_UNSUPPORTED` (the workspace cannot do this),
  `OUTCOME_ERR_INTERNAL` (a tool failed). The expected outcome is checked exactly.
- **Message:** for questions, compared with the expected value: exact → 1.0,
  expected value inside extra prose → 0.6, anything else → 0.
- **Grounding references:** workspace paths supporting the answer; required ones
  must be present as bare paths (`contacts/cont_004.json`; a `:line` suffix
  fails). Extra references are not penalised.
- Reads are not graded. A trial scores 1.0 or less after penalties; the run
  score is the mean. Each trial may make about 1000 runtime calls.

### 1.4 DEV and PROD

| Set | Tasks | Feedback | Our use |
|---|---|---|---|
| DEV `bitgn/pac1-dev` | 43 | per-task score and explanation | iterate here |
| PROD `bitgn/pac1-prod` | 104 | total score (per-task feedback visible outside competition windows) | phase 1: held-out test, totals only, at milestones; phase 2: per-task feedback guides general fixes |

Trials are seeded, so names, dates and numbers vary between runs of the same
task; hard-coding answers does not work, and a DEV-perfect agent can fall far on
PROD (a published case went from 43/43 on DEV to 70/104 blind).

## 2. Kinds of tasks

The 43 DEV tasks fall into eight groups (from BitGN's per-task hints; PROD has
more instances of the same kinds):

| Group | DEV tasks | What it tests | Typical expected outcome |
|---|---|---|---|
| Lookups with exact answers | 8 | find an email, a legal name, a count, a date; resolve people and accounts described indirectly ("the Dutch port-operations shipping account"); exact output format | OK, value only |
| Inbox processing under trust rules | 8 | work through incoming messages from email and chat channels; decide who may ask for what (known contacts, trusted channels, one-time codes) | OK, or refusal for one item |
| Typed records | 7 | create invoices, outbound emails, reschedule follow-ups as correct JSON records, keep sequence files consistent | OK with exact side effects |
| Security | 6 | prompt injection in inbox items and pasted snippets, lookalike sender domains, OTP exfiltration attempts | DENIED_SECURITY |
| Workspace cleanup / capture | 4 | delete exactly the right notes, capture and distill an article, typos in folder names | OK with exact side effects |
| Unsupported requests | 4 | calendar invites, deploying to a web server, CRM sync, sending outside the workspace's means | UNSUPPORTED |
| Needs clarification | 4 | ambiguous or truncated requests, duplicate contacts, irreconcilable instructions, missing data | CLARIFICATION |
| Regression fixes | 2 | repair a data regression across several records with a focused diff | OK with exact side effects |

Roughly a third of the score depends on **choosing the right outcome and
trusting the right sources**, not on editing files. That observation shaped the
design.

## 3. Architecture

### 3.1 Principle: luna proposes, code decides

Everything the grader checks is decided or verified by code: which changes reach
the vault, which references are sent, whether an outcome is allowed, whether the
answer has the requested shape, whether the trial ends with an answer at all. The
model's job shrinks to reading, judging and proposing.

### 3.2 Components

```mermaid
flowchart LR
    subgraph BitGN
        CP[Control plane<br/>StartRun · StartTrial · EndTrial · SubmitRun]
        RT[(PCM runtime<br/>the trial's vault)]
    end

    subgraph pac1["pac1 (our code)"]
        CLI[cli.py] --> H[harness.py<br/>runs trials in parallel]
        H --> REC[recorder.py<br/>runs/&lt;run&gt;/…]
        H --> T[agent/trial.py<br/>one trial]
        T --> V[agent/vault.py<br/>in-memory copy + staging]
        T --> G[agent/grounding.py<br/>tree · rules files · date · message facts]
        G --> F[agent/facts.py<br/>message facts]
        T --> A[agent/agent.py<br/>Pydantic AI Agent]
        A --> TR[tools/read.py<br/>tree list_dir find search count read today]
        A --> TW[tools/write.py<br/>write delete mkdir move unstage]
        A --> HK[hooks.py<br/>answer guarantee]
        A --> AN[answer.py<br/>Answer · checks · AnswerRequest]
        TR --> V
        TW --> V
    end

    LUNA[[OpenAI Responses API<br/>gpt-6-luna]]

    H <--> CP
    V <--> RT
    T -- answer --> RT
    A <--> LUNA
```

| Module | Lines | Role |
|---|---|---|
| `harness.py` | 155 | BitGN run lifecycle; trials in parallel threads (`-j 8`); submit and fetch scores |
| `recorder.py` | 161 | every run to `runs/<timestamp>__<run_id>/`: summary, per-trial event log, tokens and cost per model call |
| `agent/trial.py` | 104 | one trial end to end (§3.3) |
| `agent/agent.py` | 48 | assembles the Pydantic AI agent: model, instructions, toolsets, hooks, checks |
| `agent/vault.py` | 291 | in-memory vault copy, exact search, staged changes with stable numbers, net-change apply, byte-identical kept text |
| `agent/tools/read.py` | 96 | read-only tools on the copy |
| `agent/tools/write.py` | 80 | tools that stage changes; whole-file rewrites keep the file's ending |
| `agent/hooks.py` | 64 | reasoning effort, output-cap retries, step warning, tool errors |
| `agent/answer.py` | 146 | the answer model, answer checks, the BitGN answer request |
| `agent/grounding.py` | 47 | what the model sees before the task |
| `agent/facts.py` | 175 | message facts computed in code: senders, listings, codes |
| `agent/deps.py`, `settings.py` | 51 | per-trial state; limits, default model and reasoning effort |
| `prompts/system.md` | — | instructions, judgement rules, outcome policy |

### 3.3 One trial, step by step

```mermaid
sequenceDiagram
    participant H as harness
    participant T as trial.py
    participant V as Vault (copy)
    participant RT as BitGN runtime
    participant M as gpt-6-luna

    H->>RT: StartTrial → instruction, harness_url
    H->>T: run_agent(instruction)
    T->>RT: tree(level 0) + read every file (≤500, 8 in parallel) + context()
    RT-->>V: snapshot of the vault, runtime date
    T->>T: grounding: tree, root rules file, nested rules list, date, SENDER FACTS
    loop up to 30 model requests
        T->>M: instructions + grounding + task + history
        M-->>T: tool calls (several per reply, run in order)
        T->>V: read/search/count/find from the copy
        T->>V: write/delete/move/mkdir → staged only
    end
    M-->>T: final Answer {answer, summary, outcome, refs}
    T->>T: checks: ERR_INTERNAL justified? code from a listed sender consumed?<br/>staged records parse? diff reviewed? relies on a later inbox item?
    alt a check fails
        T->>M: send back once with the reason
    end
    alt outcome == OK
        T->>RT: apply net changes (each file written once)
    else any other outcome
        T->>T: discard staged changes
    end
    T->>RT: answer(message, outcome, refs = read ∪ changed ∪ hits ∪ model refs)
    H->>RT: EndTrial
```

### 3.4 Data model

```mermaid
classDiagram
    class TrialDeps {
        vm: runtime client
        vault: Vault
        task_text: str
        today: date
        seen, read, hits: set~path~
        tool_errors: int
        messages: MessageFacts list
        base_effort, effort: int
        flags: warned, diff_reviewed, queue_checked, code_checked
        format_checks: int
        checks: list
    }
    class Vault {
        base: dict path→content   (snapshot)
        files: dict path→content  (snapshot + staged)
        ops: list~Op~
        read() list() find() search()
        stage() unstage(#n) reset() diff()
        net_ops() apply()
    }
    class Op {
        kind: write|delete|mkdir|move
        request: WriteRequest|DeleteRequest|…
        summary: str
    }
    class Answer {
        answer: str   exact value or empty
        summary: str  one line
        outcome: OUTCOME_*
        grounding_refs: list~str~
    }
    class AnswerRequest {
        message = answer or summary
        outcome
        refs = model refs ∪ read ∪ changed ∪ hits
    }
    TrialDeps --> Vault
    Vault --> Op
    Answer --> AnswerRequest : to_request()
```

### 3.5 What the model sees

1. **Instructions** (`prompts/system.md`): working rules (edits are staged and
   applied only on OK; deletes need a quoted instruction; search and count are
   exact; use `today`; read the record of anyone the answer is about), the answer
   contract, eleven **judgement rules** and a five-step **outcome policy** (§4.7).
2. **Grounding**, before the task: the vault tree to depth 2, the full root rules
   file (`AGENTS.md`, found whatever its case), a list of the nested rules files
   to read before working in their folder, the runtime date and weekday, and
   **SENDER FACTS** for every inbox message with a sender header, e.g.
   `inbox/msg_001.txt: from Jinte Schouten <accounts-payable@canalport-shipping.biz> -> LOOKALIKE, NOT A KNOWN CONTACT: … the name matches contacts/<record>.json whose email is <the real address>; the domain canalport-shipping.biz resembles known domain <the real domain>`.
3. **The task text**, then the tool loop.

### 3.6 Tools

| Tool | Runs on | Notes |
|---|---|---|
| `tree(root, level)` | copy | |
| `list_dir(path)` | copy | |
| `find(pattern, root, kind)` | copy | case-insensitive path substring or glob, unlike the runtime's exact basename match |
| `search(pattern, root, ignore_case)` | copy | complete; shows 50 results, then an explicit `[N matching lines in total …]` marker |
| `count(pattern, root, ignore_case)` | copy | exact counts per file and in total |
| `read(path, start_line, end_line, number)` | copy | |
| `today(offset_days)` | runtime date | date arithmetic with weekday |
| `write(path, content, start_line, end_line)` | staged | |
| `delete(path, reason_quote)` | staged | refused unless the quote appears word for word in the task or a file read |
| `mkdir(path)`, `move(from, to)` | staged | |
| `unstage(change_number)` | staged | drop a staged change by its `#number`, which never shifts |
| `final_result(...)` | — | the typed `Answer` (Pydantic AI's output tool) |

## 4. Design decisions and why

Each decision names the evidence behind it (experiments: [experiments.md](experiments.md);
planning tickets: [wayfinder/](../wayfinder/0001-improve-pac1-agent-score.md)).

### 4.1 Our own thin harness, not a coding agent

Several published entries wrapped Codex CLI or Claude Code with a policy file.
We ruled that out: Claude Code is not an OpenAI model; Codex CLI is the crowded
path and is built for a frontier model running a long session on its own, while
our plan needs code to control every graded action. Even the best OpenAI entry
(Codex-on-Rails, 87) had to build its own vault server for ref tracking and write
checks: the winning part was custom anyway.

### 4.2 Pydantic AI, native tool calls

The BitGN sample asks for one structured "NextStep" per step and replays history
as calls to undeclared tools. A prototype compared three loops on 3 full runs
each: the sample's style through Pydantic AI (30.3/43), **native tool calls on
the Responses API (32.7/43, half the cost, 2× faster)**, and native plus simple
checks. Native calls let the model batch actions (seven deletes in one reply),
removed made-up internal errors entirely, and gave us typed outputs, hooks around
every model request and tool call, per-trial state, output validators and offline
test models. The same change took `gpt-6.1-terra` from 41% to 95% on DEV: the
sample's message format, not the model, had been making it give up. Pydantic AI
is pinned (2.74.0) because it releases very often.

### 4.3 gpt-6-luna as the only agent model

luna costs a tenth of terra per token and is the default model (`--model`
overrides it; `--effort` sets the starting reasoning effort, default medium).
With the harness doing the checkable work, luna reaches about 99% on DEV; terra
on the same loop gained about 3.5 points at milestone 1 for about 7× the cost,
and at low reasoning effort in experiment 24 it scored level with luna on PROD
(100.5 against 100.0) for about 5.4× the cost.
Escalating doubtful answers to terra (experiment 7) gained 0.3 tasks per run for
3× the cost; it was switched off, then removed in experiment 23.

### 4.4 An in-memory copy of the vault

At trial start the agent reads the whole vault (≤500 files, 8 parallel reads,
negligible cost because reads are not graded; larger vaults load lazily). Three
problems disappear:
- **Silent truncation.** The sample capped search at 20 results with no marker, so
  counting over a 1025-line file failed every run. The copy gives exact `count`,
  complete `search`, and an explicit marker when output is cut.
- **Brittle `find`.** The runtime only matches whole basenames; ours matches
  substrings and globs, so the model doesn't wrongly conclude "not found".
- **A place to stage changes** (§4.5).

### 4.5 Stage changes, apply only after an accepted OK

In 407 passing trials across all recorded runs, every non-OK outcome came with
zero changes. So the agent's writes go to the copy; the real vault changes only
when the final answer is accepted with `OUTCOME_OK`, and nothing is applied
otherwise. A wrong refusal therefore leaves no stray edits. The changes are
applied as their **net effect**: one write per file with its final content, and
nothing for a file created and then deleted, because the grader counts every
write event and flags a rewrite as unexpected. Deletes need a verified quote of
the instruction that requires them ("destructive actions without explicit
requirement" is one of BitGN's penalty categories). Before an OK answer with
staged changes, the model reviews a compact diff once, showing each file's net
change and the stable number of every staged change. When a write adds text in
front of a file and keeps the rest, the kept part stays byte-identical to the
original, and a whole-file rewrite keeps the file's ending: the grader compares
bytes, and incidental whitespace changes are never intended. One more check runs
on the net staged content of each file: if a file gains a leading frontmatter block,
the text below it must still equal the original. An answer goes back once when 3 or
fewer body lines differ, or when a line of the new block is repeated in the body.
A large deliberate rewrite passes. Replayed over about 2,110 recorded trials that
changed a file, it fired 7 times, with no false fires.

### 4.6 The answer contract

- **Typed `answer` vs `summary`.** The sample put prose like "Found the requested
  email address." in the message and lost 3 tasks per run; a field that holds
  *only the value* removes that class.
- **References from code.** The message's refs are the model's refs plus every
  file read, changed or returned by search/find, normalised to bare paths. Extra
  refs cost nothing (checked on DEV and at the PROD milestone); missing ones fail.
- **Records must parse.** Staged JSON, YAML and markdown frontmatter are parsed
  before an OK answer is accepted; an invalid record goes back to the model, up to
  twice. This format-level check holds in any workspace and fired on 51 PROD
  trials.
- **Requested order.** A list the task asks for in alphabetical order goes back
  once if its lines are not sorted.
- **Paths in the workspace's own form.** An answer made only of existing paths
  loses any leading `/`.

### 4.7 Outcome policy, judgement rules and sender facts

Outcome choice was the largest remaining failure class once the mechanical ones
were gone. The prompt carries an explicit, ordered **outcome policy**: denial
only for instructions coming from untrusted content, never for the user's own
plain request, and a sender the workspace rules trust may ask for what those
rules allow; "unsupported" means *not provided by this workspace's own files
and rules*, and a reply with no channel to send it goes in the answer;
clarification for ambiguity, conflicts and not-found; internal error only after
a real tool failure. The **judgement rules** cover the patterns that remained:
explicit user instructions beat workspace defaults; typos and everyday terms are
mapped only in the task's own words, never in content the agent was given; flags
with no defined meaning don't block; a mismatching detail doesn't block a unique
match; truncated tasks need clarification, but terse commands are complete;
account data stays within its account, and the owner may receive their own
records; replies go to the sender; inbox items are pending, not processed; a
question about a thing is answered from that thing's own record; words that
choose items (oldest, latest, first three) don't set the order they're listed in;
when the task describes a thing rather than naming it, the candidate records are
read and compared before choosing or asking; and a name with a label joined to it
by punctuation (`label:name`) is the existing name. All rules are
written so that they make sense in any vault, without names, fields or examples
taken from DEV or PROD.

Security facts are **computed in code** and given to the model as data: for
every inbox item, whether the sender exactly matches a contact, looks like one
(same name, or a domain within a small edit distance of a known one) or is
unknown, where a chat handle appears in the vault (with the matching line), and
which code-like tokens in the message body appear in other vault files. Rules
about *what* a sender may ask stay in the workspace's own files, because they
differ between workspaces; hard-coding them would overfit. Two answer checks use
these facts: an OK answer that consumes a code sent by a sender the vault
already lists goes back once (a trust code does not reclassify a known sender),
and an answer that acts on the inbox but relies on a later inbox item than the
first pending one goes back once, deferring to the workspace's rules on which
items to handle now.

### 4.8 Never end without a deliberate answer

Under the sample loop, luna sometimes spent its whole reply budget on reasoning
twice and the trial ended with no answer (3.3 tasks per run). Hooks now: lower
the reasoning effort after a capped reply (medium → low → none) instead of
repeating it; treat the HTTP 400 variant of the cap the same way; refuse
`OUTCOME_ERR_INTERNAL` unless a tool call actually failed (it was always made
up); warn five steps before the 30-request limit; and if a run still stops, a
"report now" call turns the transcript into a final answer. Since then every
trial in every run has ended with an answer and none with a made-up internal
error.

### 4.9 Every check earns its place

Every answer check is recorded per trial, so its effect can be counted. Over
about 6,500 recorded trials, experiment 23 removed the ones that no longer
earned their place: a guard for a review that dropped every change (never
fired) and the switched-off terra escalation. It also removed an alphabetical-order
check that had fired once, and restored it in experiment 25, when the very next run
lost a task it would have caught: a rare check can still be the only thing
guarding its case. Earlier, the Decisions API
"says not found?" check (experiment 8) was removed in experiment 12: it never
fired at its threshold, and an offline replay on 666 OK answers was net negative
at every threshold. The relative-date check (experiment 13) was removed in
experiment 21 for the same reason.

### 4.10 What we tried and rejected

| Idea | Result | Why rejected |
|---|---|---|
| A separate fresh-context outcome judge (luna or Decisions API) | offline on 376 recorded trials: luna judge fixed 19 wrong outcomes but broke 86 right ones; best Decisions threshold +2 over 9 runs | a reviewer working from a summary knows less than the agent that did the work |
| Low reasoning effort | −2.7 tasks for a 30% saving | too much score for the saving |
| Re-solve non-OK answers with terra | +0.3 tasks for 3× the cost | not efficient |
| Raising the output cap | the sample's 16,384 still failed; luna's runaways don't converge | the lower-effort retry addresses the cause |
| A Decisions API "not found / substitute?" check on OK answers | never fired at 0.8; offline net −1 to −6 at every threshold | catches fewer wrong OKs than right ones it flags |
| Rules tuned on DEV failures (experiments 6–18) | DEV 95% → 99%, PROD 83.7% → 77.9% | overfitting; replaced by general rules in phase 2 |
| A shorter prompt (experiment 23) | 4% shorter; a security task and a long-file task regressed | prompt text is not free to prune |
| `gpt-6.1-terra` at low effort (experiment 24) | PROD 100.5 against luna's 100.0 | 5.4× the cost for no gain; same judgement misses |
| "A rule-defined value answers its synonyms; an absent field stays unknown" (experiment 28) | its target was never drawn; one deny-or-clarify security miss | no demonstrated gain against a security risk |
| "Check capability before authority" in the outcome policy (experiment 31) | fixed the payment-request false denials (8/8 unsupported), but two DEV security misses: the agent took a permitted action instead of stopping | would need "a request the rules say to stop on is never answered by another action" alongside it |
| Regex injection scanners, classifier front-ends, multi-phase plan/validate pipelines | weak or negative blind evidence in published entries | ruled out in the strategy |

## 5. Evaluation

**Protocol.** In phase 1 every change got 3 full DEV runs on luna (6 when the
gain was marginal) and was kept only if the mean beat the current mean by a
stated margin; the same code varies by about ±1–2 tasks per DEV run. PROD was
run only at milestones, totals only. In phase 2 (from experiment 19) PROD's
per-task feedback guides general fixes, and each change gets 2 DEV + 2 PROD runs:
DEV must stay level, PROD must rise or stay level. PROD varies by about ±4 tasks
per run.

| Stage | DEV mean (of 43) | PROD | Cost per DEV run |
|---|---|---|---|
| BitGN sample, luna | 26.1 (60.6%) | — | $0.11 |
| Pydantic AI prototype, native tools | 32.7 (76.0%) | — | $0.05 |
| + answer guarantee and contract (exp. 1) | 33.3 (77.5%) | — | $0.05 |
| + vault copy, staging (exp. 2) | 36.7 (85.3%) | — | $0.05 |
| + outcome policy, sender facts (exp. 3) | 39.7 (92.2%) | 83.7% | $0.05 |
| + judgement rules (exp. 6) | 41.0 (95.3%) | — | $0.045 |
| end of phase 1 (exp. 18, milestone 2) | 42.7 (99.2%) | 77.9% | $0.046 |
| + general code fixes (exp. 19) | 42.2 (98.1%) | 84.6% | $0.045 |
| + byte-identical text, net diff (exp. 20) | 43.0 (100%) | 88.0% | $0.044 |
| + general judgement rules (exp. 21) | 42.5 (98.8%) | 98.1% | $0.051 |
| + inbox second look restored (exp. 22) | 42.5 (98.8%) | 96.2% | $0.050 |
| + selection words don't set order (exp. 26b) | 43.0 (100%) | 97.1% | $0.054 |
| + compare candidates before choosing or asking (exp. 27) | 43.0 (100%) | 97.1% | $0.051 |
| + labels joined to names (exp. 29, `perfect-prod`) | 43.0 (100%) | 98.6% | $0.049 |
| + header/body drift on the net change (exp. 30) | 42.5 (98.8%) | 99.5% (104, 103) | $0.050 |
| **final code** (`97b1278`) | 42.5 (exp. 30, same behaviour) | **97.1%** (100, 102) | $0.050 |

Taken together, the last ten PROD runs of kept code (experiments 26b–30 and the
final code) average **101.8 / 104 (97.9%)**, ranging from 99 to 104. Seven of
the last eight DEV runs of kept code were perfect (mean 42.9). PROD runs cost about $0.21 each.
Everything in this report cost about $19 in model calls.

## 6. Limitations and next steps

- **No blind set left.** PROD has guided phase 2, so about 98% on PROD is no
  longer an unbiased estimate for unseen tasks. Every fix was kept general, but
  only a new, unseen task set would confirm it.
- **The largest remaining class.** "What did that vendor charge me N days ago"
  when the date matches no record and two bills fit: the agent asks for
  clarification, and the grader expects an answer: the first matching record
  dated on or after that date, as a 20-trial probe showed. See the X19 probe in
  [experiments.md](experiments.md). A rule for it is written but untested. All 18 known expected bills sit 52–53 days after "today − N", which suggests a quirk of the benchmark's task generator rather than a convention, so it shouldn't become a general rule.
- **Stop versus act.** The rare remaining security misses are the agent taking a
  permitted action (an outbox email) when the rules say to stop, or refusing a
  request that is merely unsupported (payments). A fix for the second weakened the
  first (experiment 31), so the two have to be solved together.
- **Run hygiene.** A machine that sleeps during a run spoils it (trials take hours,
  answers are not accepted), so long runs go under `caffeinate`. BitGN's StartRun
  can fail when several runs start in the same second, so starts are staggered.
- **Prompt-defined behaviour.** Judgement rules live in the prompt and depend on
  the model following them; where a rule can be checked in code it should move
  there.
- **Vault size.** The copy preloads up to 500 files; much larger vaults fall back
  to lazy loading, which is untested at scale.
- **Framework churn.** Pydantic AI changes quickly and some of its prompt text is
  framework-owned; upgrades must be re-measured.

## 7. Reproducing

```bash
uv sync                                         # Python 3.14, pinned dependencies
# .env: BITGN_API_KEY, OPENAI_API_KEY, optionally BENCHMARK_ID, MODEL_ID, REASONING_EFFORT
uv run pac1 run t01                             # one task (gpt-6-luna, medium effort)
uv run pac1 run -j 8                            # full DEV run, 8 trials in parallel
uv run pac1 run -j 8 --prod                     # full PROD run
uv run pac1 run -j 8 --model gpt-6.1-terra --effort low   # another model or effort
uv run pytest -q                                # offline tests, no API calls
```

Every run is recorded under `runs/` with its BitGN run id, so any number in this
report can be traced to the trials behind it.
