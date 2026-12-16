"""wait and messages sent with drover send or wrapup. Claude Code queues a message sent to a
working pane. It either takes it up mid-turn, next to a tool result, or runs it as a new turn
once the current one ends, and herdr can call the pane idle between those two turns. So a wait
must not return until the pane has answered every message sent to it."""
import json

from tests.harness import DroverCase, assistant_line

STEER = "Also end your reply with the word STEERED."


def user_line(text):
    return json.dumps({"type": "user", "isSidechain": False, "message": {"role": "user", "content": text}})


def absorbed_line(text):
    """How Claude Code records a message it took up mid-turn."""
    return json.dumps({"type": "attachment", "isSidechain": False,
                       "attachment": {"type": "queued_command", "prompt": text, "commandMode": "prompt"}})


class Steered(DroverCase):
    def setUp(self):
        super().setUp()
        self.spawn("a")
        self.say("a", user_line("Do the task."), assistant_line("FIRST"))
        self.path = self.transcript("a")
        self.pid = self.entry("a")["pane"]
        self.set_status("a", "working")

    def send(self, text=STEER):
        self.assertIn("sent to a", self.ok("send", "a", text))

    def looks(self):
        return self.calls("agent", "wait", self.pid, "--until")

    def test_wait_holds_through_the_gap_before_a_queued_turn(self):
        self.send()
        self.change_pane("a", steps=[{"status": "idle"},
                                     {"status": "working", "append": [[self.path, user_line(STEER)],
                                                                      [self.path, assistant_line("STEERED")]]}])
        out = self.ok("wait", "a")
        self.assertIn("STEERED", out)
        self.assertNotIn("FIRST", out)

    def test_message_taken_up_mid_turn_counts_as_answered(self):
        self.send()
        self.change_pane("a", steps=[{"status": "idle", "append": [[self.path, absorbed_line(STEER)],
                                                                   [self.path, assistant_line("STEERED")]]}])
        self.assertIn("STEERED", self.ok("wait", "a"))
        self.assertEqual(self.looks(), [])

    def test_message_without_a_reply_yet_holds(self):
        self.send()
        self.change_pane("a", steps=[{"status": "idle", "append": [[self.path, user_line(STEER)]]},
                                     {"status": "working", "append": [[self.path, assistant_line("STEERED")]]}])
        self.assertIn("STEERED", self.ok("wait", "a"))

    def test_the_same_text_from_before_the_send_does_not_count(self):
        self.say("a", user_line(STEER), assistant_line("OLD ANSWER"))
        self.send()
        self.change_pane("a", steps=[{"status": "idle"},
                                     {"status": "working", "append": [[self.path, user_line(STEER)],
                                                                      [self.path, assistant_line("NEW ANSWER")]]}])
        self.assertIn("NEW ANSWER", self.ok("wait", "a"))

    def test_every_message_must_be_answered(self):
        self.send("first steer")
        self.send("second steer")
        self.change_pane("a", steps=[
            {"status": "idle", "append": [[self.path, user_line("first steer")], [self.path, assistant_line("ONE")]]},
            {"status": "working", "append": [[self.path, user_line("second steer")], [self.path, assistant_line("TWO")]]}])
        self.assertIn("TWO", self.ok("wait", "a"))

    def test_long_message_is_matched_with_its_whitespace_changed(self):
        text = "line one of a long steer\n\n   with spaces " + "x" * 400
        self.send(text)
        self.change_pane("a", steps=[{"status": "idle", "append": [
            [self.path, user_line(f'<pasted_content id="p1">\n{" ".join(text.split())}\n</pasted_content id="p1">')],
            [self.path, assistant_line("STEERED")]]}])
        self.assertIn("STEERED", self.ok("wait", "a"))
        self.assertEqual(self.looks(), [])

    def test_answered_messages_are_forgotten(self):
        self.send()
        self.say("a", user_line(STEER), assistant_line("STEERED"))
        self.ok("wait", "a")
        self.assertEqual(self.entry("a").get("sent", []), [])

    def test_gives_up_on_a_message_never_taken_up_and_says_so(self):
        self.send()
        out = self.ok("wait", "a", "--close", env={"FAKE_SEND_PATIENCE": "3"})
        self.assertIn("a: has not answered 1 message(s) sent to it", out)
        self.assertIn("FIRST", out)
        self.assertIn("a: left open", out)
        self.assertIn("a", self.reg())

    def test_deadline_ends_the_hold(self):
        self.send()
        out = self.ok("wait", "a", "--timeout", "3000")
        self.assertIn("a: has not answered 1 message(s) sent to it", out)

    def test_no_transcript_does_not_hold(self):
        import os
        os.remove(self.path)
        self.send()
        out = self.ok("wait", "a")
        self.assertIn("no transcript found", out)
        self.assertEqual(self.looks(), [])

    def test_wait_on_several_panes_holds_too(self):
        self.spawn("b")
        self.say("b", assistant_line("B DONE"))
        self.send()
        self.change_pane("a", steps=[{"status": "idle"},
                                     {"status": "working", "append": [[self.path, user_line(STEER)],
                                                                      [self.path, assistant_line("STEERED")]]}])
        out = self.ok("wait", "a", "b", "--timeout", "600000")
        self.assertIn("STEERED", out)
        self.assertIn("B DONE", out)

    def test_wrapup_is_tracked_like_a_send(self):
        self.set_status("a", "idle")
        self.assertIn("a: asked", self.ok("wrapup", "a"))
        sent = self.entry("a")["sent"]
        self.assertEqual(len(sent), 1)
        self.assertTrue(sent[0]["text"].startswith("The session is ending for now"))
