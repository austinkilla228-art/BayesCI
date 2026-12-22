import unittest
from gcc_clang import Diagnostic, parse_line
from extract_features import extract_features, extract_for_commit


def diff(path, old, new):
    return (f'diff --git a/{path} b/{path}\n'
            f'--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-{old}\n+{new}\n')


class ExtractFeaturesTests(unittest.TestCase):
    def test_file_match(self):
        d = Diagnostic('syntax', 'error', 'expected ;', file='src/main.c')
        self.assertEqual(extract_for_commit([d], diff('src/main.c', 'x', 'y')).file, 1)
        self.assertEqual(extract_for_commit([d], diff('src/other.c', 'x', 'y')).file, 0)

    def test_symbol_only_changed_lines(self):
        d = Diagnostic('symbol', 'error', 'undeclared', symbol='parse_config')
        self.assertEqual(extract_for_commit([d], diff('src/p.c', 'parse_config();', 'run();')).symbol, 1)
        self.assertEqual(extract_for_commit([d], diff('src/p.c', 'parse_configuration();', 'run();')).symbol, 0)
        self.assertEqual(extract_for_commit([d], 'diff --git a/x.c b/x.c\n@@ -1 +1 @@\n context parse_config\n-old\n+new\n').symbol, 0)

    def test_missing_is_not_negative(self):
        d = Diagnostic('other', 'error', 'unknown failure')
        self.assertEqual(extract_for_commit([d], diff('x.c', 'a', 'b')).to_dict(),
                         {'file': None, 'symbol': None, 'build': None, 'line': None})

    def test_line_match_uses_new_line_and_file(self):
        patch = ('diff --git a/src/main.c b/src/main.c\n'
                 '--- a/src/main.c\n+++ b/src/main.c\n'
                 '@@ -7,2 +11,3 @@\n before();\n+added();\n after();\n')
        for path, line, expected in (
            ('src/main.c', 12, 1),
            ('src/main.c', 11, 0),  # Context before the addition.
            ('src/main.c', 13, 0),  # Context after the addition.
            ('src/other.c', 12, 0),
            ('src/main.c', None, None),
        ):
            with self.subTest(path=path, line=line):
                d = Diagnostic('syntax', 'error', 'expected ;', file=path, line=line)
                self.assertEqual(extract_for_commit([d], patch).line, expected)

    def test_line_match_includes_removal_anchor(self):
        patch = ('diff --git a/src/main.c b/src/main.c\n'
                 '--- a/src/main.c\n+++ b/src/main.c\n'
                 '@@ -4,3 +4,2 @@\n before();\n-removed();\n after();\n')
        d = Diagnostic('syntax', 'error', 'expected ;', file='src/main.c', line=5)
        self.assertEqual(extract_for_commit([d], patch).line, 1)

    def test_hunk_lines_that_resemble_file_headers(self):
        patch = diff('src/main.c', '-- count;', '++ count;')
        d = Diagnostic('symbol', 'error', 'undeclared', file='src/main.c',
                       line=1, symbol='count')
        self.assertEqual(extract_for_commit([d], patch).to_dict(),
                         {'file': 1, 'symbol': 1, 'build': None, 'line': 1})

    def test_build_relevant(self):
        d = Diagnostic('linker', 'error', 'undefined reference', symbol='foo')
        self.assertEqual(extract_for_commit([d], diff('CMakeLists.txt', 'a', 'b')).build, 1)
        self.assertEqual(extract_for_commit([d], diff('README.md', 'a', 'b')).build, 0)
        d2 = Diagnostic('syntax', 'error', 'expected ;', file='x.c')
        self.assertIsNone(extract_for_commit([d2], diff('CMakeLists.txt', 'a', 'b')).build)

    def test_rename(self):
        patch = 'diff --git a/old.c b/new.c\nrename from old.c\nrename to new.c\n'
        d = Diagnostic('other', 'error', 'fail', file='new.c')
        self.assertEqual(extract_for_commit([d], patch).file, 1)

    def test_compiler_integration(self):
        d = parse_line("src/main.c:12:5: error: use of undeclared identifier 'foo'")
        result = extract_features([d], {'abc': diff('src/main.c', 'int x;', 'foo();')})
        self.assertEqual(result['abc'], {'file': 1, 'symbol': 1, 'build': None, 'line': 0})

    def test_multiple_commits(self):
        d = Diagnostic('linker', 'error', 'undefined reference', symbol='parse_config')
        result = extract_features([d], {
            'a1': diff('src/parser.c', 'parse_config()', 'parse_cfg()'),
            'b2': diff('CMakeLists.txt', 'target_link_libraries(a parser)', 'target_link_libraries(a utils)'),
            'c3': diff('README.md', 'old', 'new'),
        })
        self.assertEqual(result['a1'], {'file': None, 'symbol': 1, 'build': 0, 'line': None})
        self.assertEqual(result['b2'], {'file': None, 'symbol': 0, 'build': 1, 'line': None})
        self.assertEqual(result['c3'], {'file': None, 'symbol': 0, 'build': 0, 'line': None})

    def test_empty_diagnostics(self):
        self.assertEqual(extract_for_commit([], diff('x.c', 'a', 'b')).to_dict(),
                         {'file': None, 'symbol': None, 'build': None, 'line': None})


if __name__ == '__main__':
    unittest.main()
