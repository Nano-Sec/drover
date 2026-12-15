# Changing and releasing drover

Every change follows these steps, whether a person or an agent makes it. Small fixes skip nothing, with one exception: a change that touches no file under `skills/` or `tests/` (docs only) may skip the test runs.

## 1. Branch

- Never commit to `main` directly. Branch from an up-to-date `main` as `drover/<topic>`.
- Parallel work on this repo uses `drover spawn ... --worktree`, one branch per pane.

## 2. Test first for bugs

- Reproduce the bug in a fast test before fixing it. Tests run the real helper against `tests/fake_herdr.py`; see `tests/README.md`.
- Check the new test fails on the old helper. `DROVER_BIN` points the tests at another copy, for example the installed one:

  ```bash
  DROVER_BIN=~/.claude/skills/drover/drover python3 -m unittest tests.test_wait.ClosedDuringWait
  ```

- A known bug you are not fixing yet gets a test marked `expectedFailure`.

## 3. Change

- The helper is `skills/drover/drover`, one Python file with no dependencies. It must run on Python 3.9.
- If behaviour or a command changes, update `skills/drover/SKILL.md` (what the primary agent reads) and `README.md` in the same branch.
- No savings or speed claims in the docs without a measured number in `bench/README.md`.

## 4. Verify

- Run the full fast suite from the repo root. All tests must pass:

  ```bash
  python3 -m unittest
  ```

- Run the live tests when the change touches how drover talks to herdr or reads Claude's transcripts or screens. They spend tokens on haiku:

  ```bash
  DROVER_LIVE=1 python3 -m unittest tests.test_live
  ```

- Read the diff once more: `git diff --stat main`, then the full diff.

## 5. Merge

- Merge into `main` with a merge commit:

  ```bash
  git switch main && git merge --no-ff --no-autostash drover/<topic>
  ```

  If git stops with "stash failed", something else was touching the repo during the merge (a test run, another pane). Wait for it to finish and merge again.
- Run the fast suite again on `main` only after the merge has finished, never alongside it, then delete the branch.

## 6. Release

Only the maintainer decides when to push. Releases batch merged changes, or go out alone for a fix users are hitting.

1. Bump `version` in `.claude-plugin/plugin.json` using semver: patch for fixes, minor for new commands, flags or behaviour.
2. Commit as `Release X.Y.Z: <one-line summary>`.
3. Push `main` and watch CI until all four jobs are green (Linux and macOS, Python 3.9 and 3.13). A macOS job that sits queued and is cancelled without running a step can be re-run; a failing step cannot be waved through.
4. Reinstall the local copy so running sessions use it, then check it:

   ```bash
   ./install.sh
   ~/.claude/skills/drover/drover doctor
   ```

5. Live sanity check: run one real pane with `drover run` on a small task and confirm the result prints and the pane closes.
6. Clean up: no leftover panes, worktrees, `drover/*` branches, or test herdr sessions.

## Checklist

Copy into the PR description or the final report:

```
- [ ] Branch drover/<topic>, not main
- [ ] Bug reproduced by a test that fails on the old helper
- [ ] SKILL.md and README.md updated if behaviour changed
- [ ] python3 -m unittest passes (and live tests if herdr or transcript handling changed)
- [ ] Merged with --no-ff --no-autostash, suite rerun on main
- [ ] Release: version bumped, CI green on all 4 jobs, reinstalled, doctor passes, live sanity run
- [ ] No leftover panes, worktrees or branches
```
