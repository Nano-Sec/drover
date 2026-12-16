"""Incomplete reports: a pane that stops short says so, and wait, run and status show it and keep it open."""
import os
import unittest

from tests.harness import DroverCase, assistant_line

STOPPED = "INCOMPLETE: finished 5 of the 38 senders, 33 are left.\n\nDetails follow."


class Marker(DroverCase):
    def test_brief_asks_for_the_marker(self):
        self.spawn("a")
        self.assertIn("INCOMPLETE:", self.brief("a"))


class Detection(DroverCase):
    def setUp(self):
        super().setUp()
        self.spawn("a")

    def state_after(self, text):
        self.say("a", assistant_line(text))
        out = self.ok("wait", "a")
        return "incomplete" if "a: incomplete" in out else "idle" if "a: idle" in out else out

    def test_marker(self):
        self.assertEqual(self.state_after(STOPPED), "incomplete")

    def test_marker_under_markdown(self):
        for text in ("**INCOMPLETE:** 33 senders left", "# Incomplete: 33 senders left",
                     "\n\n  **Incomplete**: 33 senders left", "> INCOMPLETE: the rest"):
            with self.subTest(text=text):
                self.assertEqual(self.state_after(text), "incomplete")

    def test_older_partial_openings(self):
        """Final messages seen from briefs that predate the marker."""
        for text in ("PARTIAL: I tallied 550 unread threads. I did not page through all of them.",
                     "SURVEY IS PARTIAL: I tallied 300 threads and stopped there."):
            with self.subTest(text=text):
                self.assertEqual(self.state_after(text), "incomplete")

    def test_claude_code_api_error(self):
        """Claude Code's own error text, not the agent's report, for example after the machine slept."""
        text = ("API Error: Your computer went to sleep mid-response. "
                "The response above may be incomplete.")
        self.assertEqual(self.state_after(text), "incomplete")

    def test_api_error_later_in_a_report_is_not_incomplete(self):
        self.assertEqual(self.state_after("All done.\n\nOne call hit API Error: overloaded, retried fine."), "idle")

    def test_finished_reports_that_mention_partial_are_not_incomplete(self):
        for text in ("Done: all 38 senders handled.\n\nINCOMPLETE: none.\nThe survey is partial in one bucket.",
                     "All tests pass. Partial matches are now ignored.",
                     "Partially applied patches were reverted, everything else is done.",
                     "Summary: fixed the partial-read bug in the parser.",
                     "The incomplete-fix branch is ready."):
            with self.subTest(text=text):
                self.assertEqual(self.state_after(text), "idle")

    def test_done_status_is_also_incomplete(self):
        self.set_status("a", "done")
        self.assertEqual(self.state_after(STOPPED), "incomplete")


class Closing(DroverCase):
    def test_wait_close_leaves_an_incomplete_pane_open(self):
        self.spawn("a")
        self.say("a", assistant_line(STOPPED))
        out = self.ok("wait", "a", "--close")
        self.assertIn("a: incomplete", out)
        self.assertIn("33 are left", out)
        self.assertIn("a: left open, it stopped short", out)
        self.assertIn('drover send a "continue', out)
        self.assertIn("drover close a", out)
        self.assertIn("a", self.reg())
        self.assertEqual(self.calls("pane", "close"), [])
        with open(os.path.join(self.state_dir, "results", "a.md")) as f:
            self.assertIn("33 are left", f.read())

    def test_wait_on_several_closes_only_the_finished_one(self):
        self.spawn("a")
        self.spawn("b")
        self.say("a", assistant_line(STOPPED))
        self.say("b", assistant_line("All done."))
        out = self.ok("wait", "a", "b", "--close")
        self.assertIn("a: incomplete", out)
        self.assertIn("b: idle", out)
        self.assertIn("a: left open, it stopped short", out)
        self.assertEqual(list(self.reg()), ["a"])

    def test_run_leaves_an_incomplete_pane_open(self):
        self.write(f"{self.projects}/-sandbox/session-1.jsonl", assistant_line(STOPPED) + "\n")
        out = self.ok("run", "a", "Do the task.")
        self.assertIn("a: incomplete", out)
        self.assertIn("a: left open, it stopped short", out)
        self.assertIn("a", self.reg())
        self.assertIn("w1:p2", self.fake()["panes"])


    def test_run_keep_still_gives_the_continue_hint(self):
        self.write(f"{self.projects}/-sandbox/session-1.jsonl", assistant_line(STOPPED) + "\n")
        out = self.ok("run", "a", "Do the task.", "--keep")
        self.assertIn("a: left open (--keep)", out)
        self.assertIn('drover send a "continue', out)


class Status(DroverCase):
    def test_status_and_result_show_incomplete(self):
        self.spawn("a")
        self.spawn("b")
        self.say("a", assistant_line(STOPPED))
        self.say("b", assistant_line("All done."))
        self.set_status("a", "idle")
        self.set_status("b", "idle")
        rows = {l.split()[0]: l.split()[1] for l in self.ok("status").splitlines()[1:]}
        self.assertEqual(rows, {"a": "incomplete", "b": "idle"})
        self.assertIn("a: incomplete", self.ok("result", "a"))


if __name__ == "__main__":
    unittest.main()
