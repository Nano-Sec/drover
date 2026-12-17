"""Progress notes: panes keep one, a new pane with the same name gets it, and wrapup or a normal close retires it."""
import os, time, unittest

from tests.harness import DroverCase, assistant_line


class Progress(DroverCase):
    def setUp(self):
        super().setUp()
        self.handoffs = os.path.join(self.state_dir, "handoffs")

    def note(self, name):
        return os.path.join(self.handoffs, name + ".progress.md")

    def handoff(self, name):
        return os.path.join(self.handoffs, name + ".md")

    def age(self, path, seconds):
        when = time.time() - seconds
        os.utime(path, (when, when))

    def settled(self, name, text="All done."):
        self.spawn(name)
        self.say(name, assistant_line(text))
        self.ok("wait", name)

    def died(self, name):
        """A pane that wrote a note and then died, the case the note is for."""
        self.spawn(name)
        self.write(self.note(name), "Done: step 1 of 3, draft.md half written.\n")
        self.close_pane_outside(name)


class Asking(Progress):
    def test_brief_names_the_path(self):
        self.spawn("a")
        brief = self.brief("a")
        self.assertIn(f"Keep a short progress note at {self.note('a')}", brief)
        self.assertIn("not the Write tool", brief)
        self.assertTrue(os.path.isdir(self.handoffs), "the folder exists before the pane writes to it")

    def test_manual_mode_is_not_asked(self):
        """Each write would stop at an approval prompt."""
        self.spawn("a", "--mode", "manual")
        self.assertNotIn("progress note", self.brief("a"))


class Pasting(Progress):
    def test_note_is_pasted_and_spawn_says_so(self):
        self.write(self.note("a"), "Done: PERSIMMON step.\n")
        out = self.spawn("a", brief="Do the task.")
        brief = self.brief("a")
        self.assertIn("previous pane", out)
        self.assertIn(f"progress: brief includes the previous pane's progress note from {self.note('a')}", out)
        self.assertIn(f"progress note, also saved at {self.note('a')}", brief)
        self.assertLess(brief.index("PERSIMMON"), brief.index("Do the task."))

    def test_no_note_no_paste(self):
        out = self.spawn("a")
        self.assertNotIn("progress:", out)
        self.assertNotIn("stopped before it could hand off", self.brief("a"))

    def test_other_names_do_not_get_it(self):
        self.write(self.note("other"), "NOT FOR YOU\n")
        self.spawn("a")
        self.assertNotIn("NOT FOR YOU", self.brief("a"))

    def test_newer_handoff_wins(self):
        self.write(self.note("a"), "OLD PROGRESS\n")
        self.age(self.note("a"), 60)
        self.write(self.handoff("a"), "HANDOFF TEXT\n")
        out = self.spawn("a")
        self.assertNotIn("OLD PROGRESS", self.brief("a"))
        self.assertIn("HANDOFF TEXT", self.brief("a"))
        self.assertNotIn("progress:", out)

    def test_note_newer_than_handoff_comes_after_it(self):
        """A pane resumed from a handoff, then died: both matter, the note is the later state."""
        self.write(self.handoff("a"), "HANDOFF TEXT\n")
        self.age(self.handoff("a"), 60)
        self.write(self.note("a"), "LATER PROGRESS\n")
        self.spawn("a", brief="Do the task.")
        brief = self.brief("a")
        self.assertLess(brief.index("HANDOFF TEXT"), brief.index("LATER PROGRESS"))
        self.assertLess(brief.index("LATER PROGRESS"), brief.index("Do the task."))

    def test_prev_note_is_not_pasted(self):
        self.write(self.note("a") + ".prev", "RETIRED\n")
        self.spawn("a")
        self.assertNotIn("RETIRED", self.brief("a"))


class Retiring(Progress):
    def test_wrapup_moves_it_aside(self):
        self.settled("a")
        self.write(self.note("a"), "MID TASK\n")
        self.ok("wrapup", "a")
        self.assertFalse(os.path.exists(self.note("a")))
        with open(self.note("a") + ".prev") as f:
            self.assertEqual(f.read(), "MID TASK\n")

    def test_wrapup_tells_the_pane_to_stop_updating_it(self):
        self.settled("a")
        self.ok("wrapup", "a")
        told = [p for p in self.pane("a")["prompts"] if "wrap up and hand off" in p][0]
        self.assertIn("replaces your progress note", told)

    def test_close_after_a_normal_finish_moves_it_aside(self):
        self.settled("a")
        self.write(self.note("a"), "FINISHED WORK\n")
        self.ok("close", "a")
        self.assertFalse(os.path.exists(self.note("a")))
        self.assertTrue(os.path.exists(self.note("a") + ".prev"))
        self.spawn("a")
        self.assertNotIn("FINISHED WORK", self.brief("a"))

    def test_wait_close_moves_it_aside(self):
        self.spawn("a")
        self.write(self.note("a"), "FINISHED WORK\n")
        self.say("a", assistant_line("All done."))
        self.ok("wait", "a", "--close")
        self.assertFalse(os.path.exists(self.note("a")))

    def test_close_of_an_incomplete_pane_keeps_it(self):
        self.settled("a", "INCOMPLETE: 2 of 5 files left.")
        self.write(self.note("a"), "STOPPED SHORT\n")
        self.ok("close", "a")
        self.assertTrue(os.path.exists(self.note("a")))

    def test_forced_close_of_a_working_pane_keeps_it(self):
        self.spawn("a")
        self.write(self.note("a"), "MID TASK\n")
        self.ok("close", "a", "--force")
        self.assertTrue(os.path.exists(self.note("a")))

    def test_close_of_a_gone_pane_keeps_it(self):
        self.died("a")
        self.ok("close", "a")
        self.assertTrue(os.path.exists(self.note("a")))
        self.spawn("a")
        self.assertIn("step 1 of 3", self.brief("a"))


class Reporting(Progress):
    def test_status_flags_a_gone_pane_with_a_note(self):
        self.died("a")
        line = [l for l in self.ok("status").splitlines() if l.startswith("a ")][0]
        self.assertIn("gone", line)
        self.assertIn("progress note", line)

    def test_status_says_nothing_for_a_live_pane(self):
        self.spawn("a")
        self.write(self.note("a"), "MID TASK\n")
        line = [l for l in self.ok("status").splitlines() if l.startswith("a ")][0]
        self.assertNotIn("progress note", line)

    def test_result_of_a_gone_pane(self):
        self.died("a")
        self.assertIn(f"progress note: {self.note('a')}, which a new spawn of a pastes", self.ok("result", "a"))

    def test_result_after_close_of_a_gone_pane(self):
        self.died("a")
        self.say("a", assistant_line("Half way."))
        self.ok("close", "a")
        self.assertIn(f"progress note: {self.note('a')}", self.ok("result", "a"))

    def test_resume_lists_it(self):
        self.died("a")
        self.assertIn(f"  progress note: {self.note('a')}", self.ok("resume"))

    def test_handoff_newer_than_note_is_not_reported(self):
        self.died("a")
        self.age(self.note("a"), 60)
        self.write(self.handoff("a"), "HANDOFF\n")
        self.assertNotIn("progress note", self.ok("result", "a"))


if __name__ == "__main__":
    unittest.main()
