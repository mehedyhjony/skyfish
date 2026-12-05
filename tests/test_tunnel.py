import unittest

from skyfish import tunnel


class TunnelTests(unittest.TestCase):
    def test_cloudflared_url_is_found(self):
        line = "2026-12-05T10:00:00Z INF |  https://quiet-river-1234.trycloudflare.com  |"
        self.assertEqual(tunnel.find_url([line]), "https://quiet-river-1234.trycloudflare.com")

    def test_ngrok_url_is_found(self):
        line = "Forwarding    https://1a2b-3c4d.ngrok-free.app -> http://localhost:8080"
        self.assertEqual(tunnel.find_url([line]), "https://1a2b-3c4d.ngrok-free.app")

    def test_bore_url_is_found(self):
        line = "listening at bore.pub:41234"
        self.assertEqual(tunnel.find_url([line]), "http://bore.pub:41234")

    def test_no_url_returns_none(self):
        self.assertIsNone(tunnel.find_url(["starting tunnel", "waiting for connection"]))

    def test_command_substitutes_the_port(self):
        self.assertEqual(
            tunnel.command("cloudflared", 9000),
            ["cloudflared", "tunnel", "--url", "http://127.0.0.1:9000"],
        )
        self.assertEqual(tunnel.command("ngrok", 9000), ["ngrok", "http", "9000"])

    def test_unknown_tool_is_refused(self):
        with self.assertRaises(SystemExit):
            tunnel.command("nope", 8080)

    def test_available_is_a_subset_of_known_tools(self):
        found = tunnel.available()
        self.assertTrue(set(found) <= set(tunnel.TOOLS))
        for name in found:
            self.assertIn(name, tunnel.HINTS)


if __name__ == "__main__":
    unittest.main()
