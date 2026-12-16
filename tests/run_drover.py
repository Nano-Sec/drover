#!/usr/bin/env python3
"""Run the helper with a clock of its own, so the fast tests are fast and never depend on timing.

The clock starts at the real time and moves only when the helper sleeps, by the time it asked to
sleep, or when the fake herdr ends an agent wait with a timeout, by
that wait's --timeout, which is how long real herdr would have blocked. Real time does not move it,
so a deadline or a patience is reached after the same number of looks on a fast machine and on a
slow, loaded one.

The helper file itself is loaded unchanged, then main() runs as it would from the shell.
"""
import importlib.machinery, importlib.util, os, subprocess, sys, time

path = os.environ["FAKE_DROVER_HELPER"]
now = [time.time()]
time.sleep = lambda seconds: now.__setitem__(0, now[0] + seconds)
time.time = lambda: now[0]
real_run = subprocess.run


def run(cmd, *args, **kw):
    p = real_run(cmd, *args, **kw)
    if (list(cmd[:3]) == ["herdr", "agent", "wait"] and "--timeout" in cmd and p.returncode != 0
            and '"code": "timeout"' in (p.stderr or "")):
        now[0] += int(cmd[cmd.index("--timeout") + 1]) / 1000
    return p


subprocess.run = run

loader = importlib.machinery.SourceFileLoader("drover_helper", path)
spec = importlib.util.spec_from_loader("drover_helper", loader)
helper = importlib.util.module_from_spec(spec)
loader.exec_module(helper)
if os.environ.get("FAKE_JOB_PATIENCE"):
    helper.JOB_PATIENCE = int(os.environ["FAKE_JOB_PATIENCE"])
if os.environ.get("FAKE_SEND_PATIENCE"):
    helper.SEND_PATIENCE = int(os.environ["FAKE_SEND_PATIENCE"])
sys.argv[0] = path
helper.main()
