import unittest

from skyfish import wizard


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, argv):
        self.calls.append(argv)
        return 0


def scripted(answers):
    stream = iter(answers)
    return lambda _prompt: next(stream)


ANSWERS = [
    "acme",              # campaign
    "Wizard User",       # target name
    "Wiz",               # preferred name
    "w@example.test",    # email
    "",                  # phone
    "Analyst",           # title
    "IT",                # team
    "Boss",              # manager
    "Leeds",             # office
    "E1",                # employee id
    "M. Reyes",          # sender_name
    "Northwind",         # sender_org
    "Accounts Payable",  # sender_title
    "migration",         # system_name
    "14:00",             # deadline
    "https://x.test/y",  # action_url
    "email_invoice",     # template
    "urgency",           # lever
    "4471",              # invoice_ref  (gate gap)
    "Line waits.",       # reason_line  (gate gap)
    "",                  # clone url (skip)
    "",                  # base url (default)
]


class WizardTests(unittest.TestCase):
    def setUp(self):
        self.recorder = Recorder()
        self.lines = []
        code = wizard.run(
            ask=scripted(ANSWERS), dispatch=self.recorder, out=self.lines.append
        )
        self.assertEqual(code, 0)

    def test_target_add_carries_the_dossier(self):
        argv = self.recorder.calls[0]
        self.assertEqual(argv[:4], ["target", "add", "--campaign", "acme"])
        self.assertIn("--preferred-name", argv)
        self.assertIn("Wiz", argv)
        self.assertIn("--employee-id", argv)

    def test_constants_are_written_once_each(self):
        writes = [c for c in self.recorder.calls if c[:2] == ["constant", "set"]]
        keys = [c[c.index("--key") + 1] for c in writes]
        self.assertEqual(keys.count("sender_org"), 1)
        self.assertIn("invoice_ref", keys)
        self.assertIn("reason_line", keys)

    def test_gate_gaps_are_prompted_before_the_touch(self):
        names = [c[0] for c in self.recorder.calls]
        self.assertLess(names.index("target"), names.index("touch"))
        self.assertIn("constant", names)

    def test_touch_is_the_last_command_and_complete(self):
        argv = self.recorder.calls[-1]
        self.assertEqual(argv[:2], ["touch", "add"])
        for flag in ("--campaign", "--target", "--template", "--lever", "--base-url"):
            self.assertIn(flag, argv)
        self.assertIn("email_invoice", argv)

    def test_next_steps_are_printed(self):
        text = "\n".join(self.lines)
        self.assertIn("skyfish serve", text)
        self.assertIn("skyfish report", text)


if __name__ == "__main__":
    unittest.main()
