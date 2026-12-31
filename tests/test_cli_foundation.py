"""Tests for the honest initial CLI contract."""

from __future__ import annotations

import contextlib
import io
import unittest

from inferseal import __version__
from inferseal.cli import main


class CliFoundationTests(unittest.TestCase):
    def test_no_arguments_print_help_and_succeed(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main([])
        self.assertEqual(result, 0)
        self.assertIn("usage: inferseal", output.getvalue())

    def test_version_option_prints_current_version(self) -> None:
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            self.assertRaises(SystemExit) as raised,
        ):
            main(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn(__version__, output.getvalue())

    def test_unknown_option_is_an_argument_error(self) -> None:
        with (
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as raised,
        ):
            main(["--not-a-command"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
