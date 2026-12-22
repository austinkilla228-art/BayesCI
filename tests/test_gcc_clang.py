"""Regression tests for parsing invented GCC, Clang, and linker output."""

import unittest

from gcc_clang import Diagnostic, parse_line, parse_log


class CompilerDiagnosticTests(unittest.TestCase):
    def test_colored_timestamped_compiler_diagnostic(self):
        message = "expected ';' before '}' token"
        line = f"2026-01-01T00:00:00.123Z src/widget.c:8:4: \x1b[01;31merror:\x1b[0m {message}"
        self.assertEqual(
            parse_line(line),
            Diagnostic("syntax", "error", message, file="src/widget.c", line=8, column=4),
        )

    def test_clang_diagnostic_with_windows_drive_and_line_only(self):
        file = r"C:\example\chooser.c"
        message = "unknown type name 'Widget'"
        self.assertEqual(
            parse_line(f"{file}:19: error: {message}"),
            Diagnostic("type", "error", message, file=file, line=19, symbol="Widget"),
        )

    def test_compiler_driver_diagnostic_without_source_location(self):
        message = "unrecognized command-line option '-fwidget-mode'"
        self.assertEqual(
            parse_line(f"aarch64-linux-gnu-gcc-14: error: {message}"),
            Diagnostic("build", "error", message),
        )

    def test_log_filters_warnings_and_notes_but_keeps_error_order(self):
        lines = [
            "[1/2] Building widget.c",
            "src/widget.c:3:1: warning: unused variable 'sample'",
            "src/widget.c:4:1: note: in expansion of macro 'WIDGET'",
            "src/widget.c:8:4: error: expected ';' before '}' token",
            "src/main.c:1:1: fatal error: widget.h: No such file or directory",
        ]

        errors = parse_log(iter(lines))
        self.assertEqual([(d.severity, d.line) for d in errors], [("error", 8), ("fatal error", 1)])
        diagnostics = parse_log(iter(lines), include_warnings=True)
        self.assertEqual(
            [(d.severity, d.line) for d in diagnostics],
            [("warning", 3), ("note", 4), ("error", 8), ("fatal error", 1)],
        )

    def test_linker_extracts_undefined_symbol_and_missing_library(self):
        cases = [
            ("ld.lld: error: undefined symbol: build_widget", "build_widget"),
            ("ld: cannot find -lwidget: No such file or directory", "widget"),
        ]
        for line, symbol in cases:
            with self.subTest(line=line):
                self.assertEqual(parse_line(line), Diagnostic("linker", "error", line, symbol=symbol))


if __name__ == "__main__":
    unittest.main()
