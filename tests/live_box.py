"""A throwaway herdr session in a fake terminal, for the opt-in live tests.

Everything here protects the user's real session: the session has its own name, the
environment drops every HERDR_, DROVER_ and CLAUDE variable, so no pane inherits the user's
own Claude or drover session, sound is off, and the registry goes to a temp folder.
"""
import fcntl, json, os, pty, shutil, signal, struct, subprocess, tempfile, termios, threading, time

DROP = ("HERDR_", "DROVER_", "CLAUDE")


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(DROP)}


def until(condition, what, guard=300, every=0.5):
    """Poll until condition() returns something true, and return it. The guard only stops a run
    that is truly stuck, never a slow machine."""
    end = time.monotonic() + guard
    while True:
        got = condition()
        if got:
            return got
        if time.monotonic() > end:
            raise RuntimeError(f"gave up after {guard}s waiting for {what}")
        time.sleep(every)


class Box:
    def __init__(self, helper, name=None, cols=200, rows=60, cwd=None, extra_env=None, drover_env=None):
        self.helper = helper
        self.name = name or f"droverlive{os.getpid()}"
        if self.name == "default":
            raise ValueError("refusing to use the default herdr session")
        self.cwd = cwd or os.getcwd()
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="drover-live-"))
        self.state = os.path.join(self.tmp, "state")
        config = os.path.join(self.tmp, "herdr.toml")
        with open(config, "w") as f:
            f.write("[ui.sound]\nenabled = false\n")
        self.base = {**clean_env(), **(extra_env or {}), "HERDR_CONFIG_PATH": config}
        self.extra_drover_env = drover_env or {}  # for the helper only, never for the panes
        self.pid = None
        try:
            self._launch(cols, rows)
        except BaseException:
            self.stop()
            raise

    def _launch(self, cols, rows):
        if any(s.get("name") == self.name for s in self._sessions()):
            raise RuntimeError(f"herdr session {self.name} already exists")
        pid, fd = pty.fork()
        if pid == 0:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            os.chdir(self.cwd)
            os.execvpe("herdr", ["herdr", "--session", self.name], {**self.base, "TERM": "xterm-256color"})
        self.pid = pid

        def drain():
            try:
                while os.read(fd, 65536):
                    pass
            except OSError:
                pass
        threading.Thread(target=drain, daemon=True).start()
        sock = until(lambda: next((s.get("socket_path") for s in self._sessions()
                                   if s.get("name") == self.name and s.get("running")), None), "the herdr session to start")
        self.env = {**self.base, "HERDR_SOCKET_PATH": sock}

        def workspaces():  # None until the server answers, then the list, which may be empty
            r = self.run("workspace", "list")
            return [json.loads(r.stdout)["result"]["workspaces"]] if r.returncode == 0 else None
        spaces = until(workspaces, "the herdr server to answer")[0]
        self.workspace = (spaces[0]["workspace_id"] if spaces else
                          self.j("workspace", "create", "--cwd", self.cwd)["workspace"]["workspace_id"])
        root = self.j("pane", "list", "--workspace", self.workspace)["panes"][0]
        self.primary, self.tab = root["pane_id"], root["tab_id"]
        self.drover_env = {**self.env, **self.extra_drover_env, "HERDR_ENV": "1", "HERDR_PANE_ID": self.primary, "HERDR_TAB_ID": self.tab,
                         "HERDR_WORKSPACE_ID": self.workspace, "DROVER_STATE_DIR": self.state}

    def _sessions(self):
        r = subprocess.run(["herdr", "session", "list", "--json"], env=self.base, capture_output=True, text=True)
        return json.loads(r.stdout or "{}").get("sessions", [])

    def run(self, *args):
        return subprocess.run(["herdr", *args], env=self.env, capture_output=True, text=True)

    def j(self, *args):
        r = self.run(*args)
        if r.returncode != 0:
            raise RuntimeError(f"herdr {' '.join(args[:3])}: {r.stderr.strip()[:300]}")
        return json.loads(r.stdout)["result"]

    def h(self, *args, cwd=None, stdin=None, timeout=300, primary=None):
        """Run the helper as the primary, or as another pane, returning (exit code, stdout plus stderr)."""
        env = {**self.drover_env, "HERDR_PANE_ID": primary or self.primary}
        r = subprocess.run([self.helper, *args], env=env, capture_output=True, text=True,
                           cwd=cwd or self.cwd, input=stdin, timeout=timeout)
        return r.returncode, r.stdout + r.stderr

    def registry(self, primary=None):
        path = os.path.join(self.state, (primary or self.primary).replace(":", "_") + ".json")
        try:
            with open(path) as f:
                return json.load(f)
        except OSError:
            return {}

    def stop(self):
        subprocess.run(["herdr", "session", "stop", self.name], env=self.base, capture_output=True, text=True)
        try:
            until(lambda: not any(s.get("name") == self.name and s.get("running") for s in self._sessions()),
                  "the herdr session to stop", guard=120)
        except RuntimeError:
            pass  # delete it anyway, and the kill below ends the process
        subprocess.run(["herdr", "session", "delete", self.name], env=self.base, capture_output=True, text=True)
        if self.pid:
            try:
                os.kill(self.pid, signal.SIGKILL)
                os.waitpid(self.pid, 0)
            except OSError:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)
