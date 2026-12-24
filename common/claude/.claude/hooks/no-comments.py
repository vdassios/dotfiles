#!/usr/bin/env python3
import json
import os
import re
import sys
from collections import Counter

SQ, DQ = ("'", "'", False), ('"', '"', False)
SLASH = {"line": ["//"], "block": [("/*", "*/")]}
LANGS = {
    "js": dict(SLASH, quotes=[SQ, DQ, ("`", "`", True)], regex=True),
    "c": dict(SLASH, quotes=[('"""', '"""', True), DQ, SQ, ("`", "`", True)]),
    "scss": dict(SLASH, quotes=[SQ, DQ]),
    "css": dict(block=[("/*", "*/")], quotes=[SQ, DQ]),
    "py": dict(line=["#"], quotes=[('"""', '"""', True), ("'''", "'''", True), DQ, SQ], docstrings=True),
    "sh": dict(line=["#"], quotes=[SQ, DQ], word_hash=True, heredoc=True),
    "lua": dict(line=["--"], block=[("--[[", "]]")], quotes=[("[[", "]]", True), SQ, DQ]),
    "sql": dict(line=["--"], block=[("/*", "*/")], quotes=[SQ, DQ]),
}
EXTENSIONS = {
    **dict.fromkeys(["js", "mjs", "cjs", "jsx", "ts", "mts", "cts", "tsx"], "js"),
    **dict.fromkeys(["java", "groovy", "gradle", "kt", "kts", "scala", "go", "rs", "swift",
                     "c", "h", "cc", "cpp", "hpp", "cs", "php", "dart"], "c"),
    **dict.fromkeys(["scss", "less"], "scss"),
    "css": "css", "py": "py", "sh": "sh", "bash": "sh", "zsh": "sh", "lua": "lua", "sql": "sql",
}
MARKUP = {"html", "htm", "vue", "svelte", "astro", "gsp"}
SKIP_DIRS = {"node_modules", "vendor", "dist", "build", "target", ".venv", "venv", "__pycache__", ".git",
             ".nuxt", ".output", ".next", ".svelte-kit", ".astro", ".build"}
REGEX_PREV = set("(,=:[!&|?{};+-*%~^") | {""}

DIRECTIVE = re.compile(
    r"(?:eslint|globals?\s|@ts-|@jsx|@refresh|@vite-ignore|[#@]__PURE__|webpack\w*:|prettier-ignore"
    r"|biome-ignore|stylelint-|istanbul\s|[cv]8\s|svelte-ignore|@vue-|vue-ignore|noqa|type:\s*ignore"
    r"|pyright:|mypy:|pylint:|ruff:|fmt:|isort:|pragma|-\*-|shellcheck\s|go:|\+build|nolint|NOLINT"
    r"|<reference|#?(?:end)?region\b|@formatter:|noinspection|language=|@license|@preserve"
    r"|>\s*statement-breakpoint)"
)
FUNCTION = re.compile(
    r"(?:export\s+)?(?:default\s+)?(?:async\s+)?function\b"
    r"|(?:export\s+)?(?:const|let|var)\s+[\w$]+\s*(?::[^=]+)?=\s*(?:async\b|function\b|\(|[\w$]+\s*=>|<)"
    r"|(?:async\s+)?def\s|(?:local\s+)?function\s|[\w-]+\s*\(\s*\)\s*\{"
    r"|(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s|func\s"
    r"|(?:[\w$<>\[\],.?:]+\s+)*[\w$]+\s*(?:<[^>]*>)?\s*\([^;]*$"
)
CONTROL = re.compile(r"(?:if|for|while|switch|catch|return|else|do|try|new|throw|await|yield|elif|with|case)\b")
ANNOTATION = re.compile(r"\s*(?:@|#\[)")
PY_OWNER = re.compile(r"\s*(?:async\s+)?(def|class)\b")
BLOCK = re.compile(r"<(script|style)\b([^>]*)>(.*?)</\1\s*>", re.S | re.I)
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---", re.S)
MARKUP_COMMENT = re.compile(r"<!--.*?-->|<%--.*?--%>", re.S)
OPENER = re.compile(r"^(?:/\*+|\*+/|\*|//+|#+|--\[\[|--|\"\"\"|'''|<!--|<%--)")
CLOSER = re.compile(r"(?:\*+/|\"\"\"|'''|-->|--%>|\]\])$")


def comment(first, text, trailing, docstring=False):
    return {"first": first, "last": first + text.count("\n"), "text": text,
            "trailing": trailing, "docstring": docstring}


def skip_string(text, i, quote):
    opening, closing, multiline = quote
    j, depth = i + len(opening), 0
    while j < len(text):
        if text[j] == "\\":
            j += 2
            continue
        if text[j] == "\n" and not multiline:
            return j
        if opening == "`" and text.startswith("${", j):
            depth, j = depth + 1, j + 2
            continue
        if depth and text[j] == "}":
            depth -= 1
        elif not depth and text.startswith(closing, j):
            return j + len(closing)
        j += 1
    return len(text)


def skip_regex(text, i):
    j, in_class = i + 1, False
    while j < len(text) and text[j] != "\n":
        if text[j] == "\\":
            j += 1
        elif text[j] == "[":
            in_class = True
        elif text[j] == "]":
            in_class = False
        elif text[j] == "/" and not in_class:
            return j + 1
        j += 1
    return None


def skip_heredoc(text, i, tag):
    while i < len(text):
        end = text.find("\n", i)
        end = len(text) if end < 0 else end
        if text[i:end].strip() == tag:
            return end
        i = end + 1
    return len(text)


def comment_start(text, i, spec):
    for opening, closing in spec.get("block", []):
        if text.startswith(opening, i):
            end = text.find(closing, i + len(opening))
            return len(text) if end < 0 else end + len(closing)
    for marker in spec.get("line", []):
        if not text.startswith(marker, i):
            continue
        if marker == "//" and text[i - 1:i] == ":":
            continue
        if spec.get("word_hash") and i and text[i - 1] not in " \t\n;|&()":
            continue
        end = text.find("\n", i)
        return len(text) if end < 0 else end
    return None


def scan(text, lang, base=1):
    """Lists the comments in source text, skipping strings, regex literals, and heredocs."""
    spec = LANGS[lang]
    found, i, line, code, prev, heredoc = [], 0, base, False, "", None
    if text.startswith("#!"):
        i = text.find("\n") if "\n" in text else len(text)
    while i < len(text):
        c = text[i]
        if c == "\n":
            line, code, i = line + 1, False, i + 1
            if heredoc:
                end = skip_heredoc(text, i, heredoc)
                line, i, heredoc = line + text.count("\n", i, end), end, None
            continue
        if c.isspace():
            i += 1
            continue
        end = comment_start(text, i, spec)
        if end is not None:
            found.append(comment(line, text[i:end], code))
            line, i = line + text.count("\n", i, end), end
            continue
        quote = next((q for q in spec["quotes"] if text.startswith(q[0], i)), None)
        if quote:
            end = skip_string(text, i, quote)
            if spec.get("docstrings") and len(quote[0]) == 3 and not code and prev in ("", ":"):
                found.append(comment(line, text[i:end], False, docstring=True))
            line, i, code, prev = line + text.count("\n", i, end), end, True, quote[1][-1]
            continue
        if spec.get("regex") and c == "/" and prev in REGEX_PREV:
            end = skip_regex(text, i)
            if end:
                i, code, prev = end, True, "a"
                continue
        if spec.get("heredoc") and text.startswith("<<", i) and not text.startswith("<<<", i):
            match = re.match(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1", text[i:])
            heredoc = match.group(2) if match else heredoc
        code, prev, i = True, c, i + 1
    return found


def scan_markup(text):
    regions = [(m.start(1), m.end(1), "js") for m in FRONTMATTER.finditer(text)]
    for m in BLOCK.finditer(text):
        style = "scss" if re.search(r"lang=[\"']?(?:s[ac]ss|less)", m.group(2)) else "css"
        regions.append((m.start(3), m.end(3), "js" if m.group(1).lower() == "script" else style))
    found, masked = [], text
    for start, end, lang in regions:
        found += scan(text[start:end], lang, text.count("\n", 0, start) + 1)
        masked = masked[:start] + re.sub(r"[^\n]", " ", masked[start:end]) + masked[end:]
    for m in MARKUP_COMMENT.finditer(masked):
        found.append(comment(masked.count("\n", 0, m.start()) + 1, m.group(), False))
    return found


def body(text):
    lines = (CLOSER.sub("", OPENER.sub("", raw.strip())).strip() for raw in text.split("\n"))
    return [line for line in lines if line]


def grouped(comments):
    groups = []
    for c in sorted(comments, key=lambda c: c["first"]):
        last = groups[-1] if groups else None
        joinable = last and not (c["trailing"] or last["trailing"] or c["docstring"] or last["docstring"])
        if joinable and c["first"] == last["last"] + 1:
            last["last"], last["text"] = c["last"], last["text"] + "\n" + c["text"]
        else:
            groups.append(dict(c))
    return groups


def is_docstring(group, lines):
    """True for a comment of at most three lines that documents a function."""
    if group["trailing"] or len(body(group["text"])) > 3:
        return False
    if group["docstring"]:
        owners = (PY_OWNER.match(lines[k]) for k in range(group["first"] - 2, max(group["first"] - 30, -1), -1))
        owner = next((m for m in owners if m), None)
        return bool(owner) and owner.group(1) == "def"
    j = group["last"]
    while j < len(lines) and ANNOTATION.match(lines[j]):
        j += 1
    code = lines[j].strip() if j < len(lines) else ""
    return bool(FUNCTION.match(code)) and not CONTROL.match(code)


def comments(text, ext):
    found = scan_markup(text) if ext in MARKUP else scan(text, EXTENSIONS[ext])
    return [c for c in found if not DIRECTIVE.match((body(c["text"]) or [""])[0])]


def key(c):
    return " ".join(c["text"].split())


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, UnicodeDecodeError):
        return None


def replace(text, old, new, replace_all):
    if text is None:
        return new if old == "" else None
    count = text.count(old) if old else 0
    if count == 0 or (count > 1 and not replace_all):
        return None
    return text.replace(old, new) if replace_all else text.replace(old, new, 1)


def resulting(tool, tool_input, before):
    if tool == "Write":
        return tool_input.get("content", "")
    text = before
    for edit in tool_input.get("edits", []) if tool == "MultiEdit" else [tool_input]:
        text = replace(text, edit.get("old_string", ""), edit.get("new_string", ""), edit.get("replace_all", False))
        if text is None:
            return None
    return text


def main():
    payload = json.load(sys.stdin)
    tool, tool_input = payload.get("tool_name", ""), payload.get("tool_input", {})
    path = os.path.join(payload.get("cwd", ""), tool_input.get("file_path", ""))
    name = os.path.basename(path)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    skipped = SKIP_DIRS.intersection(path.split(os.sep)) or ".min." in name
    if tool not in ("Write", "Edit", "MultiEdit") or skipped or (ext not in EXTENSIONS and ext not in MARKUP):
        return
    before = read(path)
    after = resulting(tool, tool_input, before)
    if after is None:
        return
    existing, new = Counter(key(c) for c in comments(before or "", ext)), []
    for c in comments(after, ext):
        if existing[key(c)]:
            existing[key(c)] -= 1
        else:
            new.append(c)
    lines = after.split("\n")
    added = [g for g in grouped(new) if not is_docstring(g, lines)]
    if not added:
        return
    listed = "\n".join(f"- line {g['first']}: {(body(g['text']) or [g['text']])[0][:80]}" for g in added[:10])
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": (
            f"Write blocked: it adds comments to {name}. Let names and structure carry the meaning, "
            f"then write it again without them:\n{listed}\n"
            "Allowed: a docstring of at most 3 lines on a non-trivial function (directly above it, or a Python "
            "docstring inside it), and tool directives such as eslint-disable, @ts-expect-error, or noqa. "
            "Explanation a reader needs (a how-to, how parts connect) goes in the matching section of the "
            "nearest README.md. If a listed line is not a comment, the hook misread it: tell the user."
        ),
    }}))


main()
