import unittest

from skyfish import render


class GateTests(unittest.TestCase):
    def setUp(self):
        self.root = render.templates_root()

    def test_unknown_template_names_the_alternatives(self):
        with self.assertRaises(SystemExit):
            render.template_entry(self.root, "no_such_template")

    def test_gate_lists_missing_fields(self):
        missing = render.gate(self.root, "email_invoice", {"preferred_name": "Dana"})
        self.assertIn("email", missing)
        self.assertIn("action_url", missing)
        self.assertNotIn("preferred_name", missing)

    def test_render_refuses_incomplete_dossier(self):
        with self.assertRaises(render.GateError) as ctx:
            render.render_text(self.root, "email_invoice", {"preferred_name": "Dana"})
        self.assertIn("action_url", ctx.exception.missing)

    def test_render_fills_every_placeholder(self):
        values = {
            "preferred_name": "Dana",
            "email": "dana@example.test",
            "invoice_ref": "4471",
            "reason_line": "The ledger line is waiting on you.",
            "deadline": "14:00",
            "system_name": "ledger migration",
            "action_url": "https://example.test/x",
            "sender_name": "M. Reyes",
            "sender_title": "Accounts Payable",
        }
        text = render.render_text(self.root, "email_invoice", values)
        self.assertIn("invoice 4471", text)
        self.assertIn("Dana", text)
        self.assertNotIn("{{", text)

    def test_pretext_tree_renders_nested_answers(self):
        values = {
            "preferred_name": "Dana",
            "title": "Support Analyst",
            "team": "Service Desk",
            "manager": "R. Okonjo",
            "tools": "Okta, Jira",
            "hours": "09:00-17:30",
            "sender_name": "M. Reyes",
            "sender_org": "Northwind",
            "system_name": "directory migration",
            "deadline": "14:00",
        }
        sheet = render.render_pretext(self.root, "it_support", values)
        self.assertEqual(sheet["answers"]["who_approved_this"][:10], "R. Okonjo ")
        self.assertNotIn("{{", str(sheet))

    def test_every_shipped_template_renders_from_a_full_dossier(self):
        full = {field: f"value-{field}" for field in (
            "name", "preferred_name", "email", "phone", "title", "tenure_months",
            "manager", "team", "tools", "timezone", "hours", "recent_activity",
            "comm_style", "employee_id", "office", "start_date",
        )}
        # extras the shipped templates ask for, supplied the way an operator would
        full.update({
            "sender_name": "M. Reyes", "sender_org": "Northwind",
            "sender_title": "Accounts Payable", "system_name": "migration",
            "deadline": "14:00", "action_url": "https://example.test/x",
            "invoice_ref": "4471", "reason_line": "Line waits on you.",
            "doc_name": "Q4 forecast", "carrier_name": "ParcelPost",
            "parcel_ref": "PP-8814", "depot_name": "Leeds",
            "extension": "4412", "vendor_name": "Vendor",
            "product_name": "Widget", "release_name": "4.2",
            "ticket_ref": "T-99", "affected_count": "4",
            "charge_amount": "184.00", "last4": "4412",
            "merchant_name": "Example Ltd", "charge_date": "02 Dec",
            "callback_number": "0800 000 000", "case_ref": "C-1",
            "contact_name": "R. Okonjo",
        })
        manifest = render.load_manifest(self.root)
        for name in manifest["templates"]:
            with self.subTest(template=name):
                if manifest["templates"][name].get("kind") == "pretext":
                    rendered = render.render_pretext(self.root, name, full)
                    self.assertNotIn("{{", str(rendered))
                else:
                    rendered = render.render_text(self.root, name, full)
                    self.assertNotIn("{{", rendered)


if __name__ == "__main__":
    unittest.main()
