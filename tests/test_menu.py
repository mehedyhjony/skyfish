import unittest

from skyfish import menu


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, argv):
        self.calls.append(argv)
        return 0


def scripted(answers):
    stream = iter(answers)
    return lambda _prompt: next(stream)


class MenuTests(unittest.TestCase):
    def test_quit_returns_zero(self):
        code = menu.run(ask=scripted(["0"]), dispatch=Recorder(), out=lambda _: None)
        self.assertEqual(code, 0)

    def test_unknown_choice_is_reported_then_loop_continues(self):
        lines = []
        code = menu.run(
            ask=scripted(["x", "0"]), dispatch=Recorder(), out=lines.append
        )
        self.assertEqual(code, 0)
        self.assertTrue(any("unknown choice" in line for line in lines))

    def test_campaign_builds_a_target_add_command(self):
        recorder = Recorder()
        answers = [
            "1", "acme", "Dana Whitfield", "dana@example.test", "",
            "Support Analyst", "", "", "", "",
            "0",
        ]
        menu.run(ask=scripted(answers), dispatch=recorder, out=lambda _: None)
        self.assertEqual(
            recorder.calls[0],
            ["target", "add", "--campaign", "acme", "--name", "Dana Whitfield",
             "--email", "dana@example.test", "--title", "Support Analyst"],
        )

    def test_constants_loop_stops_on_blank(self):
        recorder = Recorder()
        answers = ["2", "acme", "sender_name=M. Reyes", "sender_org=Northwind", "", "0"]
        menu.run(ask=scripted(answers), dispatch=recorder, out=lambda _: None)
        self.assertEqual(len(recorder.calls), 2)
        self.assertEqual(recorder.calls[0][-1], "M. Reyes")
        self.assertEqual(recorder.calls[1][-1], "Northwind")

    def test_touch_uses_defaults(self):
        recorder = Recorder()
        answers = ["5", "acme", "Dana", "", "", "", "0"]
        menu.run(ask=scripted(answers), dispatch=recorder, out=lambda _: None)
        argv = recorder.calls[0]
        self.assertEqual(argv[:2], ["touch", "add"])
        self.assertIn("email_invoice", argv)
        self.assertIn("urgency", argv)
        self.assertIn("http://127.0.0.1:8080", argv)

    def test_page_mode_adds_the_page_flag(self):
        recorder = Recorder()
        answers = ["7", "8080", "https://real.test/", "site", "0"]
        menu.run(ask=scripted(answers), dispatch=recorder, out=lambda _: None)
        argv = recorder.calls[0]
        self.assertEqual(argv[:2], ["serve", "--port"])
        self.assertIn("--page", argv)

    def test_eof_exits_cleanly(self):
        def ask(_prompt):
            raise EOFError

        self.assertEqual(menu.run(ask=ask, dispatch=Recorder(), out=lambda _: None), 0)


if __name__ == "__main__":
    unittest.main()
