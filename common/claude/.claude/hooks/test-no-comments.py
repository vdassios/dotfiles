#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-comments.py")


class NoComments(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_hook(self, tool, rel, **tool_input):
        payload = {"tool_name": tool, "cwd": self.root,
                   "tool_input": {"file_path": os.path.join(self.root, rel), **tool_input}}
        out = subprocess.run([sys.executable, HOOK], input=json.dumps(payload),
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)["hookSpecificOutput"] if out else None

    def write(self, rel, content):
        return self.run_hook("Write", rel, content=content)

    def assertDenied(self, result, *phrases):
        self.assertIsNotNone(result)
        self.assertEqual(result.get("permissionDecision"), "deny")
        for phrase in phrases:
            self.assertIn(phrase, result["permissionDecisionReason"])

    def test_line_comment_is_denied_with_its_line(self):
        self.assertDenied(self.write("a.ts", "const a = 1;\n// load the user\nload();\n"), "line 2", "load the user")

    def test_trailing_comment_is_denied(self):
        self.assertDenied(self.write("a.js", "const a = 1; // one\n"), "line 1")

    def test_block_comment_is_denied(self):
        self.assertDenied(self.write("a.ts", "/*\n  Explains the module.\n*/\nexport const a = 1;\n"))

    def test_short_docstring_on_function_passes(self):
        self.assertIsNone(self.write("a.ts", "/** Sums the cart lines after discounts. */\nexport function total() {}\n"))

    def test_three_line_docstring_on_arrow_function_passes(self):
        doc = "/**\n * One.\n * Two.\n * Three.\n */\n"
        self.assertIsNone(self.write("a.ts", doc + "export const total = (lines: Line[]) => 0;\n"))

    def test_four_line_docstring_is_denied(self):
        doc = "/**\n * One.\n * Two.\n * Three.\n * Four.\n */\n"
        self.assertDenied(self.write("a.ts", doc + "export function total() {}\n"))

    def test_docstring_above_a_constant_is_denied(self):
        self.assertDenied(self.write("a.ts", "/** The rate. */\nexport const rate = 0.2;\n"))

    def test_docstring_separated_by_a_blank_line_is_denied(self):
        self.assertDenied(self.write("a.ts", "/** Sums. */\n\nfunction total() {}\n"))

    def test_docstring_above_an_annotated_java_method_passes(self):
        code = "class A {\n  /** Returns the price in cents. */\n  @Override\n  public int price(Item item) {\n    return 0;\n  }\n}\n"
        self.assertIsNone(self.write("A.java", code))

    def test_tool_directives_pass(self):
        code = ("// eslint-disable-next-line no-console\nconsole.log(1);\n"
                "// @ts-expect-error untyped\nf(1);\nconst x = /* @__PURE__ */ g();\n")
        self.assertIsNone(self.write("a.ts", code))

    def test_go_build_directive_passes(self):
        self.assertIsNone(self.write("a.go", "//go:build linux\n\npackage a\n"))

    def test_comment_markers_inside_strings_pass(self):
        code = 'const u = "http://x/*y*/";\nconst t = `// ${a /* b */} #c`;\nconst s = \'--\';\n'
        self.assertIsNone(self.write("a.ts", code))

    def test_regex_literal_with_comment_markers_passes(self):
        self.assertIsNone(self.write("a.js", "const r = /[/*]+/g;\nconst s = x.split(/\\/\\//);\n"))

    def test_division_does_not_hide_a_comment(self):
        self.assertDenied(self.write("a.js", "const a = b / c; // halves\n"), "halves")

    def test_edit_keeping_an_existing_comment_passes(self):
        self.put("a.ts", "// legacy note\nconst a = 1;\n")
        self.assertIsNone(self.run_hook("Edit", "a.ts", old_string="const a = 1;", new_string="const a = 2;"))

    def test_edit_adding_a_comment_is_denied(self):
        self.put("a.ts", "// legacy note\nconst a = 1;\n")
        result = self.run_hook("Edit", "a.ts", old_string="const a = 1;", new_string="// bump\nconst a = 2;")
        self.assertDenied(result, "bump")
        self.assertNotIn("legacy note", result["permissionDecisionReason"])

    def test_multi_edit_adding_a_comment_is_denied(self):
        self.put("a.ts", "const a = 1;\nconst b = 2;\n")
        edits = [{"old_string": "const a = 1;", "new_string": "const a = 3;"},
                 {"old_string": "const b = 2;", "new_string": "const b = 4; // four"}]
        self.assertDenied(self.run_hook("MultiEdit", "a.ts", edits=edits), "four")

    def test_edit_whose_old_string_is_missing_is_ignored(self):
        self.put("a.ts", "const a = 1;\n")
        self.assertIsNone(self.run_hook("Edit", "a.ts", old_string="nope", new_string="// x"))

    def test_python_comment_is_denied(self):
        self.assertDenied(self.write("a.py", "x = 1\n# explain x\n"), "explain x")

    def test_python_directives_and_shebang_pass(self):
        code = "#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\nimport os  # noqa: F401\nx: int = f()  # type: ignore\n"
        self.assertIsNone(self.write("a.py", code))

    def test_python_short_function_docstring_passes(self):
        code = 'def total(lines):\n    """Sums the lines.\n\n    Skips refunds.\n    """\n    return 0\n'
        self.assertIsNone(self.write("a.py", code))

    def test_python_docstring_on_multiline_signature_passes(self):
        code = 'def total(\n    lines,\n) -> int:\n    """Sums the lines."""\n    return 0\n'
        self.assertIsNone(self.write("a.py", code))

    def test_python_long_docstring_is_denied(self):
        code = 'def total(lines):\n    """One.\n    Two.\n    Three.\n    Four.\n    """\n    return 0\n'
        self.assertDenied(self.write("a.py", code))

    def test_python_module_docstring_is_denied(self):
        self.assertDenied(self.write("a.py", '"""Explains the module."""\nimport os\n'))

    def test_python_class_docstring_is_denied(self):
        self.assertDenied(self.write("a.py", 'class A:\n    """Explains A."""\n    x = 1\n'))

    def test_python_string_data_passes(self):
        self.assertIsNone(self.write("a.py", 'SQL = """\n# not a comment\nselect 1\n"""\nC = "#fff"\n'))

    def test_shell_comment_is_denied(self):
        self.assertDenied(self.write("a.sh", "#!/bin/sh\n# explain\necho hi\n"), "explain")

    def test_shell_hash_inside_words_and_heredocs_passes(self):
        code = ('#!/usr/bin/env bash\n# shellcheck disable=SC2034\necho "${#arr[@]}" ${x#pre} a#b\n'
                "cat <<'EOF'\n# heredoc body\nEOF\necho done\n")
        self.assertIsNone(self.write("a.sh", code))

    def test_shell_short_comment_above_function_passes(self):
        self.assertIsNone(self.write("a.sh", "# Prints the branch name.\nbranch() {\n  git branch --show-current\n}\n"))

    def test_lua_and_sql_comments_are_denied(self):
        self.assertDenied(self.write("a.lua", "local a = 1\n-- explain\n"), "explain")
        self.assertDenied(self.write("a.sql", "select 1; -- explain\n"), "explain")

    def test_vue_template_and_script_comments_are_denied(self):
        code = '<template>\n  <!-- the header -->\n  <h1>{{ t }}</h1>\n</template>\n<script setup lang="ts">\n// the title\nconst t = 1;\n</script>\n'
        result = self.write("A.vue", code)
        self.assertDenied(result, "line 2", "line 6")

    def test_vue_clean_file_passes(self):
        code = '<template>\n  <a href="https://x">x</a>\n</template>\n<script setup lang="ts">\nconst h = "<!-- x -->";\n</script>\n'
        self.assertIsNone(self.write("A.vue", code))

    def test_css_comment_is_denied_and_scss_url_passes(self):
        self.assertDenied(self.write("a.css", "a { color: red; /* brand */ }\n"), "brand")
        self.assertIsNone(self.write("a.scss", "a { background: url(http://x/y.png); }\n"))

    def test_unsupported_and_vendored_files_are_ignored(self):
        self.assertIsNone(self.write("README.md", "<!-- note -->\n"))
        self.assertIsNone(self.write("node_modules/x/a.js", "// note\n"))
        self.assertIsNone(self.write("a.min.js", "/* note */\n"))
        self.assertIsNone(self.write(".nuxt/a.js", "// note\n"))
        self.assertIsNone(self.write(".svelte-kit/output/a.html", "<!--[-->\n"))

    def test_drizzle_statement_breakpoint_passes(self):
        self.assertIsNone(self.write("0000_init.sql", "CREATE TABLE a (id int);--> statement-breakpoint\nCREATE TABLE b (id int);\n"))

    def test_other_tools_are_ignored(self):
        payload = {"tool_name": "Bash", "cwd": self.root, "tool_input": {"command": "echo '// x' > a.js"}}
        out = subprocess.run([sys.executable, HOOK], input=json.dumps(payload),
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
