#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prefer-oxc.py")


class PreferOxc(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.put("new/package.json", '{"devDependencies": {"typescript": "6"}}')
        self.put("legacy/package.json", '{"devDependencies": {"eslint": "9", "prettier": "3"}}')
        self.put("legacy/apps/web/package.json", "{}")
        for project in ("new", "legacy"):
            os.mkdir(os.path.join(self.root, project, ".git"))

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def run_hook(self, tool, cwd, **tool_input):
        payload = {"tool_name": tool, "cwd": os.path.join(self.root, cwd), "tool_input": tool_input}
        out = subprocess.run([sys.executable, HOOK], input=json.dumps(payload),
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)["hookSpecificOutput"] if out else None

    def assertCommands(self, cwd, denied, commands):
        for command in commands:
            with self.subTest(command=command, cwd=cwd):
                result = self.run_hook("Bash", cwd, command=command) or {}
                self.assertEqual(result.get("permissionDecision") == "deny", denied)

    def test_introducing_the_tools_is_denied(self):
        self.assertCommands("new", True, [
            "npm install -D eslint",
            "pnpm --filter web add -D prettier@3",
            "npm i -D typescript \\\n  eslint",
            "npm init -y >/dev/null && npm i -D typescript eslint",
            "npm init @eslint/config@latest",
            "npx sv add eslint",
            "npx prettier --write src 2>&1 | tail -5",
            "pnpm dlx eslint@9 .",
        ])

    def test_a_scaffold_that_asks_for_the_tools_is_denied(self):
        self.assertCommands("", True, [
            "npx sv create app --add prettier,eslint",
            "npm create vue@latest app -- --ts --eslint",
            "npx create-next-app@latest app --eslint",
        ])

    def test_a_project_that_uses_the_tools_keeps_them(self):
        commands = ["npx eslint . && npx prettier --write src", "npm i -D eslint@latest"]
        self.assertCommands("legacy", False, commands)
        self.assertCommands("legacy/apps/web", False, commands)
        self.assertCommands("new", False, ["cd ../legacy && npx eslint ."])
        self.assertCommands("legacy", True, ["cd ../new && npx eslint ."])

    def test_commands_that_only_mention_the_tools_pass(self):
        self.assertCommands("new", False, [
            "npx oxfmt --migrate prettier",
            "npx @oxlint/migrate --type-aware",
            "npm uninstall eslint prettier",
            "npm i -D oxlint oxfmt eslint-plugin-svelte",
            "grep -rn eslint .",
            "git commit -m 'docs: explain setup\n\nnpm install eslint\n'",
            "cat > notes.md <<'EOF'\nnpm install eslint\nEOF",
        ])

    def test_a_one_off_run_outside_a_project_passes(self):
        self.assertCommands("", False, ["npx prettier --check notes.md"])

    def test_a_scaffold_gets_the_oxc_guide(self):
        for command in ("npm create vite@latest app -- --template react-ts", "npx sv create app --no-eslint"):
            with self.subTest(command=command):
                result = self.run_hook("Bash", "", command=command)
                self.assertNotIn("permissionDecision", result)
                self.assertIn("oxlint", result["additionalContext"])

    def test_writes_that_introduce_the_tools_are_denied(self):
        writes = [
            ("Write", "eslint.config.js", {"content": "export default [];"}),
            ("Write", ".prettierrc", {"content": "{}"}),
            ("Write", "package.json", {"content": '{"devDependencies": {"eslint": "9"}}'}),
            ("Edit", "package.json", {"old_string": "x", "new_string": '"prettier": "3"'}),
        ]
        for tool, name, fields in writes:
            for project, denied in (("new", True), ("legacy", False)):
                with self.subTest(name=name, project=project):
                    path = os.path.join(self.root, project, name)
                    result = self.run_hook(tool, project, file_path=path, **fields)
                    self.assertEqual(result is not None, denied)

    def test_oxc_config_and_unrelated_writes_pass(self):
        self.assertIsNone(self.run_hook("Write", "new", file_path=".oxlintrc.json", content='{"eslint": 1}'))
        self.assertIsNone(self.run_hook("Write", "new", file_path="package.json",
                                        content='{"devDependencies": {"oxlint": "1", "oxfmt": "1"}}'))


if __name__ == "__main__":
    unittest.main()
