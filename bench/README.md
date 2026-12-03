# Drover benchmark

Status: Part 1, Part 2, and Part 3 are done. Do not base guidance on the pilot numbers below, use the measured Part 2 section.

## Files

- `lib.py`: isolated herdr session, usage from transcripts, prices.
- `part1_startup.py`: first-turn cost per launch flag set, in real interactive panes.
- `run_part2.py`: the three arms. `score.py`: objective scoring. `check_scorers.py`: run this first.
- `tasks/`: sample projects, task text, and hidden tests.
- `results/`: raw rows. Pane screens were removed, because they held local paths.

Run with `env -u HERD_CHILD python3 bench/...`.

Harness caveat: when a skill named drover is installed at `~/.claude/skills/drover`, the bench primary loads it instead of the copy placed in the run folder's `.claude/skills`. Before rerunning bench, name the helper path in the brief (for example `$PWD/.claude/skills/drover/drover`) or reinstall the skill first.

## Prices

Sonnet 5.5, dollars per million tokens, from the live pricing page on 2026-11-07: input 2, 5m cache write 2.50, 1h cache write 4, cache read 0.10, output 10. Claude Code's own `cost-state` record for one session matched these rates exactly.

## Part 1: first turn of a real interactive pane, sonnet

One run per flag set and cache state, except that the haiku sweep repeated the baseline (39,538 and 39,559). Cold is a new folder, warm is a second session in the same folder straight after.

| Launch flags | Prompt tokens | Cold cost | Warm cost | Session id | Slash commands |
|---|---|---|---|---|---|
| default | 38,809 | $0.056 | $0.049 | yes | yes |
| `--disallowedTools Artifact` | 26,048 | $0.055 | $0.048 | yes | yes |
| `--disallowedTools` Artifact, SendFeedback, ReportFindings, ScheduleWakeup, ListAgents | 21,171 | $0.085 | $0.047 | yes | yes |
| `--strict-mcp-config` | 37,126 | $0.050 | $0.042 | yes | yes |
| `--disable-slash-commands` | 35,451 | $0.142 | $0.024 | yes | no |
| auto memory off, via `--settings` | 38,097 | $0.054 | $0.049 | yes | yes |
| `--tools` six tools | 13,283 | $0.053 | $0.011 | yes | yes |
| `--tools` six tools, `--strict-mcp-config` | 10,121 | $0.015 | $0.008 | yes | yes |
| same, plus ToolSearch, WebFetch, WebSearch (Arm C) | 9,438 | $0.016 | $0.009 | yes | yes |
| `--setting-sources project,local` | 35,439 | $0.043 | $0.035 | NO | yes |
| `--safe-mode` | 32,272 | $0.026 | $0.026 | NO | yes |
| `--bare` | none | none | none | NO | yes |

Six tools means Bash, Read, Edit, Write, Glob, Grep.

- Tokens and cost are different questions. About 25,000 tokens of the default prompt are cache reads even in a new folder, at $0.10 per million. Most of the cost is about 12,000 to 14,000 tokens written per session at the 1h rate: the skills listing, the deferred tool list, and MCP notes.
- So removing the Artifact tool cuts 12,800 tokens, about a third, but only about 2 percent of first-turn cost.
- A changed tool list can lose the shared cache. Some cold runs read nothing and cost more than the default, such as `--disable-slash-commands` at $0.142.
- `--tools` alone leaves the 8 MCP tools loaded up front, because there is no ToolSearch to defer them. It needs `--strict-mcp-config`.
- `/context` is not a reliable breakdown here: it estimated 28,400 tokens for a 39,500 token request.
- The brief wrapper costs about 135 to 155 tokens.
- `--setting-sources project,local` and `--safe-mode` drop the user-settings hook. herdr still showed status, but gave no session id, which drover needs for transcripts and which it treats as a held startup prompt. Do not use them for panes.
- `--bare` starts, then answers "Not logged in" on this OAuth account.
- Print mode is not a stand-in: a parallel study measured about 20,000 tokens for the default there, and no saving from `--strict-mcp-config`.

What an Arm C pane cannot do: use Agent, Skill, AskUserQuestion, Artifact, Monitor, TaskStop, ScheduleWakeup, cron or worktree tools, or any MCP server. It keeps Bash, file tools, web tools through ToolSearch, typed slash commands, and CLAUDE.md. Only the tool lists and the slash probe were checked, and only on trivial tasks.

## Part 2 pilots

Single runs on a trivial sample, kept only to size the budget. `pilot1.jsonl` rows for B and C are invalid: the primary blocked on a harness fault, since fixed. Arm A was not piloted on the parallel task.

| Run | Tokens | Cost | Primary turns | Primary tokens | Subagent first prompt |
|---|---|---|---|---|---|
| T1 lookup, A | 282,182 | $0.182 | 4 | 160,392 | 27,993 |
| T1 lookup, B | 509,164 | $0.197 | 8 | 350,123 | 39,195 |
| T1 lookup, C | 392,639 | $0.156 | 8 | 351,245 | 9,545 |
| T4 parallel, B | 949,151 | $0.393 | 12 | 549,104 | about 39,100 |
| T4 parallel, C | 549,862 | $0.244 | 10 | 456,646 | about 9,500 |

## Part 2: drover panes vs native subagents (measured)

Arms: A = native Agent tool subagent, B = drover pane with default flags, C = drover pane with trimmed flags
(`--tools Bash,Read,Edit,Write,Glob,Grep,ToolSearch,WebFetch,WebSearch --strict-mcp-config`). Primary is an interactive
sonnet session in auto mode in every arm. 5 tasks, **2 repeats per cell (30 runs)**, cut from 3 before launch to fit the budget. All 30 ran.
Total about 16.8M tokens counting cache reads and 3.8M of earlier work, about 1M past the 15.8M cap, because the last runs were already in flight.
Raw rows: `results/part2.jsonl`, log `results/part2_run.log`, outputs `results/outputs/part2/`.
Tokens include cache reads. With n=2 the ranges are just the two values, so only gaps far larger than the ranges are claimed.

Median tokens [min-max] / median cost USD / quality (mean score, all runs):

| task | A native | B drover default | C drover trimmed |
|---|---|---|---|
| t1 lookup | 296k [281-312] / 0.133 / 1.0 | 510k [508-512] / 0.197 / 1.0 | 392k [392-393] / 0.156 / 1.0 |
| t2 review | 237k [221-253] / 0.134 / 1.0 | 473k [473-473] / 0.203 / 1.0 | 384k [384-384] / 0.163 / 1.0 |
| t3 fix | 285k [285-286] / 0.145 / 1.0 | 472k [472-472] / 0.205 / 1.0 | 396k [384-408] / 0.173 / 1.0 |
| t4 parallel x3 | 549k [528-571] / 0.271 / 1.0 | 839k [815-862] / 0.377 / 1.0 | 530k [501-558] / 0.233 / 1.0 |
| t5 rule | 255k [254-256] / 0.162 / 1.0 | 475k [474-477] / 0.213 / 1.0 | 395k [388-401] / 0.176 / 1.0 |

Primary vs subagent tokens (medians per cell, summed share): primary is 57% of tokens in A, 67% in B, 88% in C. In C the
subagent pane costs only about 32k to 98k tokens, but the primary still costs 350k+ on single-task runs (8 turns of a roughly
39k-token interactive prompt) against about 160k in A.

Checks: every run used only claude-sonnet-5-5; every run finished; A always used the Agent tool (n_native 1, or 3 on T4) and
no panes; B and C always used drover panes (1, or 3 on T4) and no native agents; T5 subagents saw the rule in all 6 runs.
Quality was 1.0 in all 30 runs, so quality does not separate the arms (the tasks are easy ceiling tasks).

Conclusions:
- Native subagents were cheaper than default drover panes on every task, by roughly 1.5x to 2x in tokens and 1.3x to 1.5x in
  cost. The gaps exceed the spread. Wall time was also shorter (14 to 24 s vs 28 to 43 s).
- Trimmed flags recover part of the gap: C is below B on every task. C is still above A on the four single-pane-or-small tasks
  (about 1.3x to 1.6x tokens, 1.1x to 1.2x cost). On T4 (3 parallel subagents) C is about equal to A in tokens (530k vs 549k)
  and below it in cost (0.233 vs 0.271); token ranges overlap and cost ranges do not (0.227-0.239 vs 0.266-0.276), but with n=2 this is at most a small cost edge, not an established win.
- No quality difference was measurable. Drover's benefit here is visibility and user control, not token savings.

Limits: 2 repeats; easy tasks; 3 runs in parallel shared rate limits and cache, which may affect wall time; auto-mode
classifier calls may be missing from transcripts (unchecked); a drover capability test of Arm C on harder work was not done;
one sonnet native subagent first prompt was about 28k tokens (single sample type, not the 3.5k quoted for small Haiku ones).

## Part 3: drover with `run` and `wait a b c` (measured)

Arm B only, tasks t1 and t4, **1 repeat (2 runs)**, sonnet primary in auto mode, with the helper and SKILL.md from this branch copied into each run folder as a project skill (not an installed copy). The only change to the primary's instructions was "every spawn or run" in place of "every spawn". Same scorers. Total 1,138,007 tokens including cache reads, under the 1.5M cap. Raw rows: `results/part3.jsonl`, log `results/part3_run.log`. Part 2 numbers are the median (mean of two) of its two B runs, from `results/part2.jsonl`.

| task | Part 2 B turns | Part 3 turns | Part 2 primary tokens | Part 3 primary tokens | Part 2 total tokens | Part 3 total tokens | Part 2 cost | Part 3 cost | Score | Wall |
|---|---|---|---|---|---|---|---|---|---|---|
| t1 lookup | 8 | 7 | 350k | 307k | 510k | 467k | $0.197 | $0.196 | 1.0 / 1.0 | 29.6 s / 34.1 s |
| t4 parallel x3 | 10.5 | 7 | 480k | 311k | 839k | 671k | $0.377 | $0.345 | 1.0 / 1.0 | 43.0 s / 42.3 s |

Native subagents (Arm A) for reference: t1 296k tokens, $0.133, 4 primary turns (pilot); t4 549k, $0.271. Part 3 is still 1.6x tokens and 1.5x cost on t1, and 1.2x tokens and 1.3x cost on t4.

What the primaries did: t1 loaded the skill, ran a separate `HERDR_ENV` check, made one `run ... &` call in the background, read its output, then ran `touch .bench_done`. t4 loaded the skill, checked and read the files, ran one `spawn` call for the three panes, ran one background `wait slug roman wrap --close`, read its output, then touched `.bench_done`. Both used the new commands as the skill describes, with no polling.

Findings:
- Turns dropped on t4 (10.5 to 7), where `wait a b c --close` replaced three waits and three closes. On t1 they dropped only from 8 to 7, not to the 4 of native. The turns that remain are not spawn, wait, or close: the skill load, the separate environment check (step 1 of the skill), reading the background output file, the `touch .bench_done` the harness requires, and the final summary. I did not change the skill to remove the check and re-measure, because the budget allowed no second run and tuning against two runs would prove nothing. The helper already refuses outside herdr and inside a pane, so the check could be dropped or merged into the run command.
- Cost did not follow tokens on t1: tokens fell 8 percent, cost stayed at $0.196, since most cost is cache writes of the primary's startup and the pane's own session. t4 fell 20 percent in tokens and 8 percent in cost.
- Quality was 1.0 in both runs, so it separates nothing.
- Limits: one run per task, so the differences on t1 (7 against 8 turns, +4 s wall) are within what one run can show. Wall time is not better. This does not show drover matching native subagents.

## Part 4: compact reports and output rules (INVALID, 2026-11-22)

INVALID: this run used the globally installed skill at `~/.claude/skills/drover`, which was the 0.2.0 helper, not the 0.3.0 changes described below (see the harness caveat under Files). The comparison does not test those changes. Numbers are kept for the record only.

Arm B, task t4 only, 1 run, sonnet primary, helper and SKILL.md from main after the 0.3.0 changes: `wait` and `run` cut reports to 1,500 characters, every brief asks for short command output and a summary first, and SKILL.md has a "Keep the primary small" block. Raw row: `results/part4.jsonl`. The run was started by calling `run_one` directly, because the `run_part2.py` entry point stopped with an unexplained FileNotFoundError before starting Claude.

| task | Part 3 turns | Part 4 turns | Part 3 primary tokens | Part 4 primary tokens | Part 3 total | Part 4 total | Part 3 cost | Part 4 cost | Score | Wall |
|---|---|---|---|---|---|---|---|---|---|---|
| t4 parallel x3 | 7 | 8 | 311k | 347k | 671k | 733k | $0.345 | $0.389 | 1.0 / 1.0 | 42.3 s / 38.5 s |

Findings: no gain on this task, and the difference is within what one run can show. t4's pane reports are short, so nothing is cut, and each pane takes 3 or 4 turns, so short-output rules have little to act on. The longer SKILL.md adds to the primary's prompt. These changes target long sessions with long reports and noisy test runs, which this benchmark does not contain. Do not claim savings from them. Pane first prompts were 37.8k, against 39.1k in Part 3.

Also measured on 2026-11-22, Haiku, first prompt of an interactive pane: default 39.2k, `--strict-mcp-config` 36.9k, lean 11.5k. Dropping only MCP servers saves too little to offer as a flag.

## Part 5: trimming unused tools (measured, 2026-12-03)

Claude Code 2.1.335, Haiku, real interactive pane, first prompt tokens, one pane per row. Raw rows: `results/part5_haiku.jsonl`.

| tool set | first prompt tokens |
|---|---|
| default (full) | 38.3k |
| `--disallowedTools Artifact` | 30.2k |
| plus SendFeedback, ReportFindings, ScheduleWakeup, ListAgents | 25.0k |
| plus Agent (this is `--tools trim`) | 22.1k |

Caveat: a trimmed pane's cold cost can be higher than the default's (for example $0.0045 against $0.0039), because a different tool list cannot reuse the cache that other sessions built. Warm, it is lower ($0.0027 against $0.0033).

### Sonnet live check

First prompt of a real pane, Sonnet. Raw rows: `results/part5_sonnet.jsonl`.

| tool set | first prompt tokens | cold cost | warm cost |
|---|---|---|---|
| base (full) | 37,831 (warm 37,829) | $0.0720 | $0.0634 |
| trim | 21,583 (warm 21,635) | $0.0606 | $0.0523 |

About 16.2k tokens saved (43%). First-turn cost is down 16% cold and 18% warm.

### t4 rerun with trimmed panes

Task t4, one run each, compared with `results/part4.jsonl`. Raw rows: `results/part5_t4.jsonl`. The primary was told to use `$PWD/.claude/skills/drover/drover` to avoid the harness caveat. Part 4 here is the (invalid) 0.2.0 run, so this helper includes both the 0.3.0 and 0.4.0 changes against it.

| measure | Part 4 | Part 5 |
|---|---|---|
| score | 1.0 | 1.0 |
| wall | 38.5 s | 57.0 s |
| primary turns | 8 | 7 |
| primary tokens | 347,180 | 305,057 |
| primary cost | $0.1405 | $0.1356 |
| total tokens | 733,129 | 504,705 |
| total cost | $0.3890 | $0.3629 |
| pane first prompts | 37,752 / 37,751 / 37,756 | 19,257 / 21,541 / 21,496 |
| pane turns | 3 / 3 / 4 | 3 / 3 / 3 |

One run each, so the cost difference is not reliable. The prompt-size drop is consistent. No trimmed pane tried a removed tool, and there were no tool errors.
