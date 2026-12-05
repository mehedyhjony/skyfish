import unittest

from skyfish import __version__, banner, cli


class BannerTests(unittest.TestCase):
    def test_every_letter_in_the_word_has_a_glyph(self):
        for char in "SKYFISH":
            self.assertIn(char, banner.FONT)

    def test_rows_are_five_and_equal_width(self):
        rows = banner.render_word("SKYFISH")
        self.assertEqual(len(rows), 5)
        self.assertEqual(len({len(row) for row in rows}), 1)

    def test_unknown_glyph_is_an_error_not_a_gap(self):
        with self.assertRaises(KeyError):
            banner.render_word("SKYFISHZ")

    def test_banner_is_ascii_and_names_the_version(self):
        text = banner.render_banner(color=False)
        text.encode("ascii")
        self.assertIn(f"skyfish {__version__}", text)
        self.assertIn("authorized engagements only", text)

    def test_menu_lists_every_registered_command(self):
        parser = cli.build_parser()
        text = cli.menu(parser)
        for name in cli.command_help(parser):
            self.assertIn(name, text)
        self.assertIn("usage: skyfish <command>", text)


if __name__ == "__main__":
    unittest.main()
