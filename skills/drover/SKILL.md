---
name: drover
description: Run subagents as visible Claude sessions in herdr panes, so the user can watch and message each one. Native Agent tool subagents are the default and are cheaper and faster, so use this only when the user asks for panes, visible agents, or drover (or invokes /drover), wants to watch or message an agent as it works, or when long work needs worktrees, handoffs, or resume. Do not use it for ordinary requests for subagents or parallel agents. Its first step checks whether the session is inside herdr (HERDR_ENV=1) and falls back to the Agent tool if not. Not for use inside a drover pane (DROVER_CHILD=1).
---

# Drover

You are the primary. Each subagent is a full interactive Claude session in its own herdr pane, which the user can watch and type into. You brief, steer, and collect.

Run everything through the helper:

```bash
H="${CLAUDE_SKILL_DIR}/drover"
$H run <name> "<brief>" [spawn options] [--keep] [--timeout ms] [--full]  # spawn, wait, print the result, close: one pane, one command
$H spawn <name> "<brief>" [--model sonnet] [--effort low|medium|high|xhigh|max] [--preset scout|build] [--tools lean|trim|full] [--mode manual] [--cwd <path>] [--tab "<label>"] [--label "<text>"] [--worktree [branch]] [--keep]
$H send <name> "<message>"     # steer a subagent, works mid-task
$H wrapup [names...] [--force] # ask subagents to commit and write a handoff, default all
$H wait <name> [name...] [--close] [--full] # blocks until all settle, or one is blocked, then prints each result or prompt
$H result <name>               # same output, without waiting. After a close, prints the saved report
$H status                      # window size, subagents per tab, and each subagent's state
$H rename <name> "<label>"     # rename the tab holding that subagent, refused in the primary tab
$H rename <name> --pane "<label>" # relabel its pane, which also works in the primary tab
$H keep <name> [name...] [--off] # pin panes so wait --close, run, and close --all leave them open
$H close <name> | --all        # skips working, blocked, or pinned (--all only) panes unless --force, never deletes unmerged work
$H resume [--from <pane-id>]   # after a restart: reconcile state and list the waits to start
$H doctor                      # check the setup and say how to fix what fails, works outside herdr too
```

The helper sits next to this file. Shell variables may not carry over between Bash calls, so set `H` in each command.

Pass `-` as the brief or message to read it from stdin, which is best for multi-line text. Put `--worktree` after the brief, since it takes an optional branch. `--preset scout` is haiku with low effort and `--preset build` is sonnet with medium effort, and an explicit `--model` or `--effort` overrides it. Give `rename` a tab label or `--pane`, not both.

**Tool sets.** A pane is trimmed by default: it drops Artifact, SendFeedback, ReportFindings, ScheduleWakeup, ListAgents, and Agent, which makes its first prompt smaller. Choose at spawn, in this order:
- The user's words first (for example "give it full tools", "it needs to publish").
- `--tools full` if the pane must publish an artifact, run /code-review or another skill that reports through ReportFindings, use /loop or wake itself later, or start its own native subagents.
- `--tools lean` for plain file, shell, and web work where cost matters most (no Skill, AskUserQuestion, Monitor, or MCP servers either).
- Otherwise keep the default.
A pane cannot gain tools after it starts. If it reports a missing tool, run `wrapup` on it, close it, and respawn with the same name and `--tools full` (handoff and worktree carry over).

## Keep the primary small

- Review a branch with `git diff --stat` before any full diff.
- Pipe test runs and logs through `tail`.
- Chain dependent steps into one background command, not one turn each.
- Check preconditions before acting, so failures do not cost retry turns.
- Use `wait --full` when reviewing a build pane's report. `result` always prints it in full.

## Workflow

1. **No separate check.** The helper refuses in the two cases that matter. If it says `not running inside herdr`, use the Agent tool instead. If it says this pane is a drover subagent, do the work yourself.
2. **Brief fully.** Subagents do not see this conversation. Include the goal, paths, constraints, and what to report.
3. **One pane:** a single Bash call with `run_in_background: true` running `$H run <name> "<brief>"`. It spawns, waits, prints the result, and closes the pane. **Several panes:** spawn each (they take turns on a lock), then one background call `$H wait a b c --close`. Then end your turn: you are woken when it finishes, so never poll, never run `wait` in the foreground, and never loop on `status`. If a pane is blocked, `wait` returns early with its prompt and the names still running.
4. **Relay.** The output already contains the final message. Summarize it for the user, and do not read the full transcript or pane unless something looks wrong.
5. **Steer** when the user asks, with `$H send`. If the subagent had settled, start a new background `wait`. If a wait is still running, leave it. `wait` does not return until the pane has answered every message sent with `send` or `wrapup` (it finds each in the transcript, followed by a reply), even when Claude Code runs a message as a separate turn after the current one, but the model may answer a message in an earlier reply than the last, so after several sends check the final message covers everything. If an idle pane leaves a message unanswered for 5 minutes, `wait` reports anyway, says so, and the pane stays open. An idle pane with background jobs still running counts as paused, so `wait` keeps holding, for up to 30 minutes per pause. When it then reports `paused`, it names the jobs still running. A finished report may leave one running on purpose, such as a watcher: read the final message, and close the pane if it says it is done.
6. **Closing** is built into `run` and `wait --close`, because idle panes get costlier to resume once the prompt cache expires. If the user wants panes to persist for demos or reports, pass `--keep` to `run` or `spawn`, or run `$H keep <name>` later: pinned panes are skipped by `wait --close`, `run`, and `close --all` (`status` shows `pinned`), and only an explicit `close <name>` closes one. Leave off `--close` if the user has been talking to a pane. Only panes that settled normally are closed: blocked, held, incomplete, timed out, paused, and unanswered ones stay open and are reported. `wait` and `run` print only the first 1,500 characters of a final message and save the full text to `~/.claude/drover/results/<name>.md` as soon as the pane settles, so use `--full` to read it all. Closing saves each pane's last message to `~/.claude/drover/results/<name>.md` (older one to `.prev`, unchanged text is not rewritten), and `$H result <name>` still prints it, so a report alone is no reason to keep a pane.

## Stopping for now

When the user says they are stopping for now, hand off before closing anything:

1. Run `$H wrapup`, or name specific subagents. Each pane is told to commit to its task branch (never pushing, never on main), write a handoff to `~/.claude/drover/handoffs/<name>.md` (wrapup prints the path), and report its branch, worktree path, and handoff path. Working panes get the message too. The file sits outside the repo so it stays out of PRs and survives worktree removal.
2. Read the output. Gone, blocked, unsent-text, and no-input-box panes are skipped and listed. Tell the user about each. For unsent text, ask the user first. `--force` discards the draft before sending, because a message sent on top of a draft is read as pasted text and ignored. For a missing input box, `--force` sends anyway, so use it only if the user says so. `--force` never reaches a blocked pane: once its prompt is answered, run wrapup for it again.
3. Start one background `$H wait <names>` for the panes that were asked.
4. As each wait finishes, relay the branch, worktree path, and handoff path to the user.
5. Before closing a pane, run `test -f ~/.claude/drover/handoffs/<name>.md`. Wrapup moves any older handoff to `<name>.md.prev`, so the file existing means this wrapup wrote it. If missing, do not close that pane: say so, and see `$H result <name>`.

## Handling states

- **idle or done:** the pane settled normally. The two mean the same, `done` only says the user has not looked at that tab in herdr yet.
- **blocked:** the `run` or `wait` output shows the prompt, and the pane stays open. Tell the user which pane needs them and what it is asking. Do not approve on their behalf. `send` is refused while a pane is blocked, even with `--force`, because its Enter would answer the prompt, so the user responds in that pane. Once they have, start a new background `wait`.
- **held at the trust prompt:** spawn says so and shows `session pending`. Claude asks once per git root it does not trust yet. Tell the user which pane needs them. Never answer it, send keys to it, or edit `~/.claude.json`. Start the usual background `wait` anyway: drover stored the brief, and `wait` delivers it once the user accepts, then waits for the result. `send` is refused until then. If the user declines, the wait reports gone.
- **incomplete:** the pane settled but its final message says it stopped short. Each brief asks a subagent that does not finish to open its final message with `INCOMPLETE:` and what is left, and older `PARTIAL:` or `... IS PARTIAL:` openings count too, as does Claude Code's own `API Error:` text (for example after the machine slept mid-response). `run` and `wait --close` leave it open, and `status` shows `incomplete`. Tell the user what is left, then continue it with `$H send <name> "continue ..."` and a new background `wait`, or close it with `$H close <name>` if the user says to stop.
- **starting:** `status` lists a pane as soon as spawn opens it, as `starting` while Claude comes up in it, which takes a few seconds. It is not a failure. `send`, `wait`, `close`, `result` and a second `spawn` of the name wait for the start to finish first.
- **gone:** the pane or agent exited. Report it, with the last message if there is one.
- **closed by another drover command:** you ran `close` on a pane while a background `wait` was watching it. The wait prints the saved report and exits normally. This is expected, not a failure.
- **send refused for unsent text:** the user is probably typing in that pane. Tell them, and only use `--force` if they say so. It discards their text.
- **send refused because the input box cannot be found:** the pane may show a dialog or hold unsent text. Tell the user, and use `--force` only if they say so. It sends on top of whatever is there.
- **spawn fails, or no transcript was found:** run `$H doctor` and tell the user what it reports.

## Defaults

- **Permissions:** auto mode. Use `--mode manual` only if the user asks for approval prompts or the task is risky. If auto mode is unavailable, spawn warns and the pane runs in manual mode. Tell the user, and expect blocked states at approval prompts.
- **Model:** the user's default. For simple work use `--preset scout` or `--preset build`.
- **Project context:** a pane loads `CLAUDE.md` from its own folder and parents. If it starts outside the primary's folder, as every worktree does, spawn pastes the primary's project `CLAUDE.md` files into the brief (20,000 characters each). The primary's folder is the one its session started in, as herdr reports it, not wherever its shell has since changed to. Memory is not passed on, so put anything needed from it in the brief.
- **Parallel edits:** subagents share a directory unless told otherwise. If two may edit the same repo, pass `--worktree` to each.
- **Panes or tabs:** if the user asks for panes, use the primary's tab, which is what you get without `--tab`. If they ask for tabs, pass `--tab "<label>"`. Otherwise panes suit work the user will watch or steer, and tabs suit long or unattended work. Tab labels name the work (`Auth audit`, never `drover`), and agents sharing a label share a tab. Anything over a tab's capacity overflows to a new tab.
- **Pane labels:** pass `--label "<text>"` with a short label naming the work, as for tabs, such as `Login flake`. The default is the agent's name. Change it with `$H rename <name> --pane`. It cannot start with a dash.
- **Limits:** a tab holds 1 to 8 subagents depending on window size, checked at each spawn (`$H status` shows it). Past that, a group opens a numbered tab (`Auth audit 2`), and a subagent without `--tab` gets its own. Focus stays on the primary, and drover never renames its tab.
- **Locations:** `DROVER_STATE_DIR` replaces `~/.claude/drover`, so registries, worktrees, and handoffs all move, and the paths in this file move with them. `DROVER_PROJECTS_DIR` replaces `~/.claude/projects`, where drover reads transcripts. Set it if Claude keeps its files elsewhere.

## Worktrees

`--worktree` gives a subagent its own checkout, so parallel subagents on one repo cannot collide. The base repo is `--cwd`, or the current directory. Spawn fails before opening a pane if that is not a git repo. The default branch is `drover/<name>`, and the worktree lives at `~/.claude/drover/worktrees/<repo>/<name>`. It starts from the base repo's last commit, so uncommitted changes and ignored files such as `.env` are not in it. The subagent is told to commit there and not to merge or push. Merging is yours or the user's.

- **Reattaching:** if the branch exists or a closed subagent left a worktree, spawn reuses it and prints `reattached`. Use the same name with `--worktree` to carry on kept work. Spawn refuses if a live agent is in that worktree, if the branch is checked out in the main working copy, or if the name has a worktree on record and you pass another branch or omit `--worktree`.
- **Closing:** `close` always closes the pane, then removes the worktree and the branch only if nothing would be lost. Uncommitted changes, ignored files, commits not on the base branch, or a failed check all keep the worktree and branch, and it prints where they are. `--force` does not change this. It only overrides the working or blocked check. drover only deletes branches it created, so a branch that already existed always stays. A `git stash` does not count as unsaved, so have subagents commit instead.
- **Kept work:** the entry stays in `status` as `kept`. Tell the user the branch and path. After the work is merged, run `close` again to clean up. Discard unmerged work only if the user asks: `git -C <repo> worktree remove --force <path>`, then `git -C <repo> branch -D <branch>`, then `close`.

## Handoffs

If `~/.claude/drover/handoffs/<name>.md` exists, spawn pastes it into the brief, up to 20,000 characters, and prints `handoff:`. Reuse the same name to continue earlier work. If a longer handoff was cut off, the subagent reads the rest from that file, which may show a permission prompt under `blockReadsOutsideWorkingDirectories`. That is an ordinary **blocked** state.

**Progress notes.** Each pane in auto mode is asked to keep a short note at `~/.claude/drover/handoffs/<name>.progress.md`, overwritten at milestones with a shell redirect, so a pane that dies before wrapup still leaves its state. If a note exists and no newer handoff does, spawn pastes it into the brief as the previous pane's progress and prints `progress:`. `status` marks gone panes that left one, and `result` and `resume` print its path. To carry on after a pane died, spawn the same name (with `--worktree` if it had one). Wrapup, and closing a pane that settled normally, move the note to `.progress.md.prev`. Closing a gone, incomplete, or force-closed pane keeps it.

## After a restart

Background waits die with the primary session. If you restart in a herdr pane, or the user mentions subagents you have no record of, run `$H resume` before anything else.

- It reports each subagent as running, settled, blocked, starting, gone, or kept, and follows panes that moved to another workspace.
- It prints the `wait` commands to start with Bash `run_in_background: true`, and the `result` commands to read now.
- Gone and kept entries stay listed until you `close` them, and `result` still gives a gone subagent's last message.
- Registries are per primary pane. If this pane has none, `resume` lists the others. Confirm with the user which is yours, then run `$H resume --from <pane-id>`. It refuses a pane with a live agent unless `--force`, which is right only if that agent is not their primary.

Spawn only what the task needs: each pane is a full session and costs more than a native subagent.
