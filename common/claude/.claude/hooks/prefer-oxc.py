#!/usr/bin/env python3
import json
import os
import re
import shlex
import sys

REPLACEMENT = {"eslint": "oxlint", "prettier": "oxfmt"}
PACKAGE = re.compile(r"(?:@nuxt/)?(eslint|prettier)(?:@.+)?|@(eslint)/(?:create-)?config(?:@.+)?")
CONFIG = re.compile(r"\.?(eslint|prettier)(?:rc(?:\..+)?|\.config\.[cm]?[jt]s)")
MANIFEST_KEY = re.compile(r'"(eslint|prettier)"\s*:')
SEPARATORS = ";&|()\n"
MANAGERS = {"npm", "pnpm", "yarn", "bun"}
INSTALL = {"i", "install", "add"}
SCAFFOLDERS = {("sv", "create"), ("nuxi", "init"), ("nuxt", "init")}

GUIDE = """Use the oxc tools in JavaScript and TypeScript projects (user's global policy):
- Lint with oxlint: install `oxlint` as a dev dependency, then `oxlint --init`, `oxlint`, `oxlint --fix`.
- Format with oxfmt: install `oxfmt` as a dev dependency, then `oxfmt --init`, `oxfmt`, `oxfmt --check`.
- Docs: https://oxc.rs/docs/guide/usage/linter and https://oxc.rs/docs/guide/usage/formatter"""


def respond(**fields):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **fields}}))
    sys.exit(0)


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""


def inspect_project(directory):
    """Returns the tools a project already uses, and whether it has a package.json.
    Looks from the directory up to the repository root."""
    used, has_manifest = set(), False
    directory = os.path.realpath(directory)
    while True:
        names = os.listdir(directory) if os.path.isdir(directory) else []
        used.update(m.group(1) for m in map(CONFIG.fullmatch, names) if m)
        if "package.json" in names:
            has_manifest = True
            used.update(MANIFEST_KEY.findall(read(os.path.join(directory, "package.json"))))
        parent = os.path.dirname(directory)
        if ".git" in names or parent == directory or directory == os.path.expanduser("~"):
            return used, has_manifest
        directory = parent


def deny_new(tools, used):
    blocked = sorted(set(tools) - used)
    if blocked:
        swaps = " and ".join(f"{REPLACEMENT[tool]} instead of {tool}" for tool in blocked)
        respond(permissionDecision="deny", permissionDecisionReason=(
            f"Blocked: this project doesn't use {' or '.join(blocked)} yet. Use {swaps}.\n\n{GUIDE}\n"
            "If the project needs something the oxc tools can't do, tell the user and let them decide. "
            "Once the user has added the tool to package.json, this hook lets it through."
        ))


def split_commands(text):
    """Splits a shell command line into lists of words, without heredoc bodies."""
    text = re.sub(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*)\n.*?^\s*\3$", r"\1", text, flags=re.S | re.M)
    lexer = shlex.shlex(text.replace("\\\n", " "), posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace, lexer.whitespace_split = " \t\r", True
    commands = [[]]
    try:
        for word in lexer:
            if word and not word.strip(SEPARATORS):
                commands.append([])
            elif commands[-1] or not re.match(r"\w+=", word):
                commands[-1].append(word)
    except ValueError:
        return []
    return [command for command in commands if command]


def tools_in(words):
    parts = (part.lstrip("-") for word in words for part in re.split(r"[,=]", word))
    return [m.group(1) or m.group(2) for m in map(PACKAGE.fullmatch, parts) if m]


def classify(words):
    """Returns the kind of a package manager command and the lint or format tools it names."""
    program, rest = os.path.basename(words[0]), words[1:]
    names = [word for word in rest if not word.startswith("-")]
    if program in MANAGERS and names:
        if names[0] in ("create", "init") and len(names) > 1:
            return "scaffold", tools_in(rest)
        verb = next((name for name in names if name in INSTALL), None)
        if verb:
            return "install", tools_in(names[names.index(verb) + 1:])
        if names[0] in ("dlx", "exec", "x"):
            program, names = "npx", names[1:]
    if program not in ("npx", "bunx") or not names:
        return None, []
    target = re.sub(r"(?<=.)@.*", "", names[0])
    if target.startswith("create-") or (target, *names[1:2]) in SCAFFOLDERS:
        return "scaffold", tools_in(rest)
    if (target, *names[1:2]) == ("sv", "add"):
        return "install", tools_in(names[2:])
    return "run", tools_in(names[:1])


def check_command(command, directory):
    scaffolds = False
    for words in split_commands(command):
        if words[0] == "cd" and len(words) == 2:
            directory = os.path.join(directory, os.path.expanduser(words[1]))
            continue
        kind, tools = classify(words)
        scaffolds = scaffolds or kind == "scaffold"
        if tools:
            used, has_manifest = inspect_project(directory)
            if kind != "run" or has_manifest:
                deny_new(tools, used)
    if scaffolds:
        respond(additionalContext=(
            f"{GUIDE}\nWhen you scaffold, turn down the template's ESLint and Prettier options. If the template "
            "adds them anyway, run `npx @oxlint/migrate` or `npx oxfmt --migrate=prettier` to carry over their "
            "settings, then remove their packages, config files, and scripts."
        ))


def check_write(path, tool_input):
    name = os.path.basename(path)
    config = CONFIG.fullmatch(name)
    tools = [config.group(1)] if config else []
    if name == "package.json":
        edits = tool_input.get("edits", [tool_input])
        tools = MANIFEST_KEY.findall("\n".join(e.get("content") or e.get("new_string") or "" for e in edits))
    if tools:
        deny_new(tools, inspect_project(os.path.dirname(path))[0])


def main():
    payload = json.load(sys.stdin)
    tool, tool_input, cwd = payload.get("tool_name"), payload.get("tool_input", {}), payload.get("cwd", "")
    if tool == "Bash":
        check_command(tool_input.get("command", ""), cwd)
    elif tool in ("Write", "Edit", "MultiEdit"):
        check_write(os.path.join(cwd, tool_input.get("file_path", "")), tool_input)


main()
