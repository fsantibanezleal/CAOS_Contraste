#!/usr/bin/env python3
"""How the wiki writes mathematics, in the only two forms GitHub's Markdown leaves alone (ADR-0056 section 3: each page readable where it
is read; BL-131, 2026-11-30).

Inside a ``$$`` block or a ``$...$`` span GitHub still applies Markdown's own rules before the formula reaches its mathematics
renderer: a backslash escape loses its backslash (``\\,`` becomes a comma, ``\\;`` a semicolon, ``\\\\`` a single backslash, ``\\{`` a bare
brace), and a pair of ``*`` or ``_`` becomes emphasis. Measured on the pages of release 1.01.001, 275 of 385 display blocks arrived changed
and about 100 inline spans were not taken as mathematics. The two forms below reach the renderer unchanged:

- display mathematics: a fenced block whose info string is ``math`` (inside a list item or a block quote the three lines carry the
  item's indentation or the quote's prefix);
- inline mathematics: a dollar sign, one backtick, the formula (no backtick, no line break), one backtick, a dollar sign.

The check fails (exit 1), one line per finding, ``page:line: message``, when outside code

- a legacy form is used: a ``$$`` block (several lines or one) or a ``$...$`` span;
- a dollar sign that is not escaped is not mathematics (money: write USD, or ``\\$``);
- inside mathematics of either form: a bare ``<`` or ``>`` (write ``\\lt `` and ``\\gt ``: GitHub escapes the two signs differently in the two
  forms; ``\\left<``, ``\\right>`` and ``\\middle>`` are left as they are), a ``<`` or ``>`` inside ``\\text{...}`` (to be written by hand), an
  HTML entity, a macro the report's preambles define (the names are read from ``manuscripts/_shared/preamble.tex`` and from the
  preamble of ``manuscripts/contraste-technical-report/main.tex`` at run time; GitHub's renderer does not know them; the rule is skipped
  and the guard says so when the files are absent), unbalanced braces, a ``\\begin`` without its ``\\end`` (or the reverse), a backtick, a
  blank line inside a display block, a ``|`` inside inline mathematics on a table row (a table cell splits on it even inside a code
  span: write ``\\vert``, ``\\lvert``, ``\\rvert``, ``\\mid`` or ``\\Vert``);
- a line of a display block ends with a row break (two backslashes not followed by ``[``): GitHub appends a third backslash to it (measured:
  written at the start of the next line, or with its spacing argument, it arrives unchanged), so the next line starts with it;
- a dollar sign stands inside mathematics (GitHub escapes it, so ``\\text{... $m$}`` prints the dollars), or an inline span is glued to
  the two letters before it (``Beta$`(1/2,1/2)`$``: GitHub does not take it, measured; a space or a punctuation sign fixes it);
- a display block or a code fence is never closed, or a legacy span holds a backtick or text follows its closing ``$$`` (neither can be
  written in the accepted forms), or ``$$...$$`` stands inside a paragraph;
- mathematics stands inside a generated block (the region between a generator's ``<!-- name:start -->`` and ``<!-- name:end -->``
  comments): the generators write none, so the block is named and never rewritten.

Code is never read or rewritten: a fenced block whose info string is not ``math`` (backticks or tildes), an indented code block, an
inline code span that is not the inline form, and HTML comments.

``--fix`` rewrites what it can decide and prints what it changed per page: a legacy display block to the fenced form, a legacy inline
span to the inline form (a span that wraps a line break is joined into one line, the paragraph's other line breaks stay), a wrapped
inline span to one line, a bare ``<`` or ``>`` inside mathematics to ``\\lt `` or ``\\gt ``, and a row break that ends a line of a display
block to the start of the next non-blank line of the block, followed by one space (a line left holding nothing is merged into that next
line; a row break ending the last line of a block stays, and stays a finding). It never changes a formula beyond its
delimiters, those two signs and where its lines break (the tokens and their order stay), leaves every other finding for a person (the findings that remain are printed and the exit code is 1),
keeps CRLF files CRLF, leaves a page without mathematics byte for byte, and is idempotent.

Standard library only. Usage: ``python scripts/check_docs_math.py [--fix] [--root DIR] [page ...]``; the default pages are the tracked
``docs/**/*.md`` and the root ``README.md`` (every such file under ``--root`` when it is not a git checkout). Exit 0 when nothing is
found, 1 otherwise.
"""
from __future__ import annotations

import argparse
import bisect
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TICKS = "`" * 3
PREFIX = re.compile(r"^(?:[ \t]*>)*[ \t]*")
FENCE_LINE = re.compile(r"^(?P<prefix>(?:[ \t]*>)*[ \t]*)(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>[^\s`]*)(?P<rest>.*)$")
LIST_ITEM = re.compile(r"^(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)")
HEADING = re.compile(r"^#{1,6}(?:[ \t]|$)")
THEMATIC = re.compile(r"^(?:[-*_][ \t]*){3,}$")
GEN_START = re.compile(r"^<!--\s*([\w.-]+):start\s*-->\s*$")
GEN_END = re.compile(r"^<!--\s*([\w.-]+):end\s*-->\s*$")
INLINE_FORM = re.compile(r"\$`([^`]+)`\$")
CONTROL = re.compile(r"\\([A-Za-z]+\*?|.)", re.S)
ENV_NAME = re.compile(r"\s*\{([^{}]*)\}")
ENTITY = re.compile(r"&(?:[A-Za-z][A-Za-z0-9]*|#\d+|#[xX][0-9A-Fa-f]+);")
TEXT_MODE = {"text", "textrm", "textit", "textbf", "textsf", "texttt", "mbox", "hbox"}
BRACKETS = {"left", "right", "middle"}
MACRO_DEF = re.compile(r"\\(?:newcommand|providecommand|DeclareMathOperator|NewDocumentCommand|DeclarePairedDelimiter)\*?\s*\{?\s*\\([A-Za-z]+)")
MACRO_DEF_PRIMITIVE = re.compile(r"\\def\s*\\([A-Za-z]+)")
PREAMBLES = ("manuscripts/_shared/preamble.tex", "manuscripts/contraste-technical-report/preamble.tex", "manuscripts/contraste-technical-report/main.tex")

ROW_BREAK_END = re.compile(r"(?<!\\)(?:\\\\)+[ \t]*$")
MSG_ROW_BREAK = "a row break at the end of a line: GitHub appends a backslash to it; start the next line with it (--fix does)"
MSG_DISPLAY ="legacy display block ($$): write it as a fenced math block (python scripts/check_docs_math.py --fix)"
MSG_INLINE = "legacy inline mathematics ($...$): write it as $`...`$ (python scripts/check_docs_math.py --fix)"
MSG_MONEY = "a dollar sign that is not mathematics: write USD for an amount of money, or escape the sign as \\$"
MSG_TABLE = "a | inside inline mathematics on a table row splits the cell even inside a code span: write \\vert, \\lvert, \\rvert, \\mid or \\Vert"


@dataclass
class Result:
    """What one page holds: the findings against the text as written, the text rewritten into the two forms, and what changed."""
    findings: list[tuple[int, str]] = field(default_factory=list)
    text: str = ""
    display: int = 0
    inline: int = 0
    signs: int = 0
    breaks: int = 0


def load_macros(root: Path) -> tuple[frozenset[str] | None, list[str]]:
    """The macro names the report's preambles define, read at run time; None (with a note) when neither preamble file exists."""
    shared, report_pre, report_main = (root / p for p in PREAMBLES)
    sources: list[tuple[Path, str]] = []
    notes: list[str] = []
    for path in (shared, report_pre if report_pre.is_file() else report_main):
        if not path.is_file():
            notes.append(f"{path.relative_to(root).as_posix()} is absent")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        sources.append((path, text.split("\\begin{document}", 1)[0]))
    if not sources:
        return None, ["the report's preamble files are absent: the macro rule is skipped"]
    names: set[str] = set()
    for _, text in sources:
        text = re.sub(r"(?<!\\)%.*", "", text)
        names |= set(MACRO_DEF.findall(text)) | set(MACRO_DEF_PRIMITIVE.findall(text))
    return frozenset(names), [f"{n}: that file's macros are not checked" for n in notes]


def check_formula(f: str, macros: frozenset[str] | None, *, table_row: bool = False) -> tuple[str, list[str], int]:
    """Walk one formula: (the formula with its bare signs rewritten, the messages, the number of signs rewritten). A control sequence is
    skipped as one token, so ``\\{``, ``\\\\`` and ``\\<`` never count as a brace or a sign."""
    msgs: list[str] = []
    out: list[str] = []
    stack: list[bool] = []  # one entry per open brace: is it a text-mode group
    envs: list[str] = []
    pending_text = False
    prev_ctrl: str | None = None  # the control word just before, with only blanks since
    signs = 0
    seen_macros: set[str] = set()
    depth_error = False
    dollar_seen = False
    i, n = 0, len(f)
    while i < n:
        ch = f[i]
        if ch == "\\":
            m = CONTROL.match(f, i)
            name = m.group(1)
            out.append(m.group(0))
            i = m.end()
            if name in ("begin", "end"):
                em = ENV_NAME.match(f, i)
                if em:
                    out.append(em.group(0))
                    i = em.end()
                    env = em.group(1)
                    if name == "begin":
                        envs.append(env)
                    elif envs and envs[-1] == env:
                        envs.pop()
                    else:
                        msgs.append(f"\\end{{{env}}} without a matching \\begin{{{env}}}")
                prev_ctrl, pending_text = None, False
                continue
            pending_text = name in TEXT_MODE
            prev_ctrl = name if name in BRACKETS else None
            if macros and name in macros and name not in seen_macros:
                seen_macros.add(name)
                msgs.append(f"macro \\{name} is defined only in the report's preamble: GitHub's renderer does not know it (write its definition out)")
            continue
        if ch == "{":
            stack.append(pending_text)
            pending_text = False
            prev_ctrl = None
        elif ch == "}":
            if stack:
                stack.pop()
            elif not depth_error:
                depth_error = True
                msgs.append("a closing brace without its opening brace")
            prev_ctrl = None
        elif ch in "<>":
            if prev_ctrl is None:
                name = "less-than" if ch == "<" else "greater-than"
                if any(stack):
                    msgs.append(f"a bare {name} sign inside \\text{{...}} (text mode) cannot be written \\lt or \\gt: rewrite it by hand")
                else:
                    msgs.append(f"a bare {name} sign: GitHub escapes it differently in the two forms, write \\{'lt' if ch == '<' else 'gt'} (--fix does)")
                    nxt = f[i + 1] if i + 1 < n else ""
                    out.append(("\\lt" if ch == "<" else "\\gt") + ("" if nxt == "" or nxt.isspace() else " "))
                    signs += 1
                    i += 1
                    pending_text = False
                    continue
            prev_ctrl, pending_text = None, False
        elif not ch.isspace():
            if ch == "$" and not dollar_seen:
                dollar_seen = True
                msgs.append("a dollar sign inside mathematics reaches the renderer escaped (\\$) and prints as a dollar: write the text without a nested $...$")
            prev_ctrl, pending_text = None, False
        out.append(ch)
        i += 1
    if stack:
        msgs.append(f"{len(stack)} unclosed brace(s)")
    msgs += [f"\\begin{{{e}}} without its \\end{{{e}}}" for e in envs]
    if ENTITY.search(f):
        msgs.append(f"an HTML entity ({ENTITY.search(f).group(0)}) inside mathematics reaches the renderer as text: write the character itself (\\lt, \\gt, \\&)")
    if "`" in f:
        msgs.append("a backtick inside mathematics cannot be written in the accepted forms")
    if table_row and "|" in f:
        msgs.append(MSG_TABLE)
    return "".join(out), msgs, signs


def closer(t: str, start: int) -> int:
    """The index of the dollar sign that closes a legacy span opened just before ``start``, or -1: the next unescaped dollar sign outside a
    code span, when it follows a non-blank and is not followed by a digit (the rule that tells ``$x$`` from ``$5 and $6``)."""
    p, n = start, len(t)
    while p < n:
        c = t[p]
        if c == "\\":
            p += 2
        elif c == "`":
            q = p
            while q < n and t[q] == "`":
                q += 1
            k = t.find("`" * (q - p), q)
            while k >= 0 and (t[k + (q - p):k + (q - p) + 1] == "`" or t[k - 1:k] == "`"):
                k = t.find("`" * (q - p), k + 1)
            p = k + (q - p) if k >= 0 else q
        elif c == "$":
            if p > start and not t[p - 1].isspace() and not (p + 1 < n and t[p + 1].isdigit()):
                return p
            return -1
        else:
            p += 1
    return -1


def scan_inline(t: str) -> tuple[list[tuple[str, int, int, str]], list[int], list[int]]:
    """The mathematics of one paragraph's text: (kind 'inline' or 'legacy', start, end, formula) spans, the money dollars, and the ``$$``
    that stand inside the paragraph."""
    spans: list[tuple[str, int, int, str]] = []
    money: list[int] = []
    dd: list[int] = []
    i, n = 0, len(t)
    while i < n:
        c = t[i]
        if c == "\\":
            i += 2
        elif c == "`":
            q = i
            while q < n and t[q] == "`":
                q += 1
            k = t.find("`" * (q - i), q)
            while k >= 0 and (t[k + (q - i):k + (q - i) + 1] == "`" or t[k - 1:k] == "`"):
                k = t.find("`" * (q - i), k + 1)
            i = k + (q - i) if k >= 0 else q
        elif c == "$":
            if t.startswith("$$", i):
                dd.append(i)
                k = t.find("$$", i + 2)
                i = k + 2 if k >= 0 else i + 2
                continue
            m = INLINE_FORM.match(t, i)
            if m:
                spans.append(("inline", i, m.end(), m.group(1)))
                i = m.end()
                continue
            if i + 1 < n and not t[i + 1].isspace():
                k = closer(t, i + 1)
                if k >= 0:
                    spans.append(("legacy", i, k + 1, t[i + 1:k]))
                    i = k + 1
                    continue
            money.append(i)
            i += 1
        else:
            i += 1
    return spans, money, dd


def move_row_breaks(contents: list[str], prefixes: list[str]) -> tuple[list[str], list[str], int]:
    """Move each row break (two backslashes) that ends a line to the start of the next non-blank line of the block, followed by one space.
    A line left holding nothing is merged into that next line; a row break ending the last non-blank line stays. Returns the lines, their
    prefixes and the number of row breaks moved. Only where the lines break changes: the formula's tokens keep their order."""
    contents, prefixes, moved = list(contents), list(prefixes), 0
    k = 0
    while k < len(contents):
        m = ROW_BREAK_END.search(contents[k])
        nxt = next((j for j in range(k + 1, len(contents)) if contents[j].strip()), -1)
        if not m or nxt < 0:
            k += 1
            continue
        rest = contents[k][:m.start()].rstrip()
        lead = contents[nxt][:len(contents[nxt]) - len(contents[nxt].lstrip())]
        contents[nxt] = lead + "\\\\ " + contents[nxt].lstrip()
        moved += 1
        if rest.strip():
            contents[k] = rest
            k += 1
        else:
            del contents[k], prefixes[k]
    return contents, prefixes, moved


def join_lines(formula: str) -> str:
    return re.sub(r"[ \t]*\n[ \t]*", " ", formula)


def analyse(text: str, macros: frozenset[str] | None = None) -> Result:
    """Walk one page (LF line endings): the findings against the text as written and the text rewritten into the two forms."""
    lines = text.split("\n")
    n = len(lines)
    res = Result()
    out: list[str] = []
    gen: str | None = None
    in_comment = False
    in_list = False
    prev_blank = True
    in_code_run = False

    def add(line_no: int, msg: str) -> None:
        res.findings.append((line_no, msg))

    def special(line: str, content: str) -> bool:
        fm = FENCE_LINE.match(line)
        return bool((fm and not (fm["fence"][0] == "`" and "`" in fm["info"] + fm["rest"])) or content.startswith("$$") or content.startswith("<!--")
                    or HEADING.match(content) or LIST_ITEM.match(content) or content.lstrip().startswith("|") or THEMATIC.match(content.strip()))

    def display_block(first: int, prefix: str, formula_lines: list[tuple[str, str]], legacy: bool) -> list[str]:
        """Check one display block (``formula_lines`` as (line prefix, content)) and return its rewritten lines; ``first`` is its 0-based
        opening line."""
        joined = "\n".join(c for _, c in formula_lines)
        fixed, msgs, signs = check_formula(joined, macros)
        if any(not c.strip() for _, c in formula_lines):
            msgs.append("a blank line inside a display block")
        contents = fixed.split("\n")
        if any(ROW_BREAK_END.search(c) for c in contents):
            msgs.append(MSG_ROW_BREAK)
        if legacy:
            add(first + 1, MSG_DISPLAY)
            res.display += 1
        for m in dict.fromkeys(msgs):
            add(first + 1, m)
        res.signs += signs
        prefixes = [p for p, _ in formula_lines]
        contents, prefixes, moved = move_row_breaks(contents, prefixes)
        res.breaks += moved
        return [prefix + TICKS + "math"] + [p + c for p, c in zip(prefixes, contents)] + [prefix + TICKS]

    i = 0
    while i < n:
        line = lines[i]
        pm = PREFIX.match(line)
        prefix = pm.group(0)
        content = line[len(prefix):]
        if in_comment:
            out.append(line)
            in_comment = "-->" not in line
            i += 1
            continue
        if not content.strip():
            out.append(line)
            prev_blank = True
            i += 1
            continue
        if content.startswith("<!--"):
            gs, ge = GEN_START.match(content), GEN_END.match(content)
            if gs:
                gen = gs.group(1)
            elif ge:
                gen = None
            in_comment = "-->" not in content
            out.append(line)
            prev_blank = False
            in_code_run = False
            i += 1
            continue
        indent_wide = len(prefix.expandtabs(4)) >= 4 and ">" not in prefix
        if indent_wide and (prev_blank or in_code_run) and not in_list:
            out.append(line)  # an indented code block
            in_code_run, prev_blank = True, False
            i += 1
            continue
        in_code_run = False
        if LIST_ITEM.match(content):
            in_list = True
        elif not prefix:
            in_list = False
        prev_blank = False
        fm = FENCE_LINE.match(line)
        if fm and not (fm["fence"][0] == "`" and "`" in fm["info"] + fm["rest"]) and (not indent_wide or in_list):
            ch, size = fm["fence"][0], len(fm["fence"])
            closing = re.compile(r"^(?:[ \t]*>)*[ \t]*" + re.escape(ch) + "{" + str(size) + r",}[ \t]*$")
            j = next((k for k in range(i + 1, n) if closing.match(lines[k])), -1)
            end = j if j >= 0 else n
            if ch == "`" and fm["info"].lower() == "math":
                if j < 0:
                    add(i + 1, "display block opened here (math fence) is never closed")
                    out += lines[i:]
                    i = n
                    continue
                body = lines[i + 1:j]
                formula_lines = []
                for b in body:
                    bp = b[:len(prefix)] if b.startswith(prefix) else PREFIX.match(b).group(0)
                    formula_lines.append((bp, b[len(bp):]))
                if gen is not None:
                    add(i + 1, f"mathematics inside generated block {gen}: the generators write none, fix the generator, never this page")
                    out += lines[i:j + 1]
                else:
                    out += display_block(i, prefix, formula_lines, False)
                i = j + 1
                continue
            if j < 0:
                add(i + 1, f"code fence ({fm['info'] or 'plain'}) is never closed")
            out += lines[i:end + 1]
            i = end + 1
            continue
        if content.startswith("$$"):
            rest = content[2:]
            if "$$" in rest:  # one line: $$ formula $$
                k = rest.index("$$")
                formula, after = rest[:k], rest[k + 2:]
                if not formula.strip():
                    add(i + 1, "empty display block ($$ $$)")
                    out.append(line)
                elif after.strip():
                    add(i + 1, MSG_DISPLAY)
                    add(i + 1, "text follows the closing $$ on its line: put the text on a line of its own, then run --fix")
                    out.append(line)
                elif gen is not None:
                    add(i + 1, f"mathematics inside generated block {gen}: the generators write none, fix the generator, never this page")
                    out.append(line)
                else:
                    out += display_block(i, prefix, [(prefix, formula.strip())], True)
                i += 1
                continue
            j = -1
            for k in range(i + 1, n):
                cm = FENCE_LINE.match(lines[k])
                if "$$" in lines[k]:
                    j = k
                    break
                if cm or HEADING.match(lines[k][len(PREFIX.match(lines[k]).group(0)):]):
                    break
            if j < 0:
                add(i + 1, "display block ($$) opened here is never closed")
                out.append(line)
                i += 1
                continue
            cp = PREFIX.match(lines[j]).group(0)
            cline = lines[j][len(cp):]
            k = cline.index("$$")
            before, after = cline[:k], cline[k + 2:]
            if gen is not None:
                add(i + 1, f"mathematics inside generated block {gen}: the generators write none, fix the generator, never this page")
                out += lines[i:j + 1]
            elif after.strip():
                add(i + 1, MSG_DISPLAY)
                add(j + 1, "text follows the closing $$ on its line: put the text on a line of its own, then run --fix")
                out += lines[i:j + 1]
            else:
                formula_lines = [(prefix, rest.strip())] if rest.strip() else []
                for b in lines[i + 1:j]:
                    bp = PREFIX.match(b).group(0)
                    formula_lines.append((bp, b[len(bp):]))
                if before.strip():
                    formula_lines.append((cp, before.rstrip()))
                if not any(c.strip() for _, c in formula_lines):
                    add(i + 1, "empty display block ($$ $$)")
                    out += lines[i:j + 1]
                else:
                    out += display_block(i, prefix, formula_lines, True)
            i = j + 1
            continue
        # a paragraph of prose (a heading, a table row and a thematic break are one line)
        j = i + 1
        if not (HEADING.match(content) or content.lstrip().startswith("|") or THEMATIC.match(content.strip())):
            while j < n:
                lp = PREFIX.match(lines[j]).group(0)
                lc = lines[j][len(lp):]
                if not lc.strip() or special(lines[j], lc):
                    break
                j += 1
        out += paragraph(res, lines[i:j], i, gen, macros, add)
        i = j
    res.text = "\n".join(out)
    res.findings.sort(key=lambda f: f[0])
    return res


def paragraph(res: Result, plines: list[str], first: int, gen: str | None, macros, add) -> list[str]:
    """Check and rewrite the inline mathematics of one paragraph (lines ``first`` .. of the page); return its output lines."""
    prefixes = [PREFIX.match(ln).group(0) for ln in plines]
    contents = [ln[len(p):] for ln, p in zip(plines, prefixes)]
    t = "\n".join(contents)
    starts = [0]
    for c in contents[:-1]:
        starts.append(starts[-1] + len(c) + 1)
    table_row = contents[0].lstrip().startswith("|")

    def line_of(offset: int) -> int:
        return first + bisect.bisect_right(starts, offset) - 1 + 1

    spans, money, dd = scan_inline(t)
    edits: list[tuple[int, int, str]] = []
    for kind, s, e, formula in spans:
        ln = line_of(s)
        if gen is not None:
            add(ln, f"mathematics inside generated block {gen}: the generators write none, fix the generator, never this page")
            continue
        wrapped = "\n" in formula
        if s >= 2 and t[s - 2].isalpha() and t[s - 1].isalpha():
            add(ln, "a span glued to the word before it ('" + t[max(0, s - 6):s].replace(chr(10), ' ') + "') is not taken as mathematics by GitHub: put a space or a punctuation sign before the $")
        joined = join_lines(formula)
        fixed, msgs, signs = check_formula(joined, macros, table_row=table_row)
        msgs_f = list(msgs)
        if kind == "legacy":
            add(ln, MSG_INLINE)
        elif wrapped:
            add(ln, "an inline span wraps a line break: write it on one line (--fix joins it)")
        for m in dict.fromkeys(msgs_f):
            add(ln, m)
        if kind == "legacy" and "`" in joined:
            add(ln, "a legacy inline span holds a backtick: it cannot be written in the inline form, rewrite the formula by hand")
            continue
        new = f"$`{fixed}`$"
        if new != t[s:e]:
            edits.append((s, e, new))
            res.signs += signs
            if kind == "legacy" or wrapped:
                res.inline += 1
    for p in money:
        add(line_of(p), MSG_MONEY)
    for p in dd:
        add(line_of(p), "$$...$$ inside a paragraph: put the formula in a fenced math block of its own, or write it inline as $`...`$")
    if not edits:
        return plines
    edits.sort()
    chars: list[str] = []
    origin = [0]
    pos = 0
    for s, e, repl in edits:
        for p in range(pos, s):
            chars.append(t[p])
            if t[p] == "\n":
                origin.append(bisect.bisect_right(starts, p) - 1 + 1)
        chars.append(repl)
        pos = e
    for p in range(pos, len(t)):
        chars.append(t[p])
        if t[p] == "\n":
            origin.append(bisect.bisect_right(starts, p) - 1 + 1)
    new_lines = "".join(chars).split("\n")
    return [prefixes[o] + c for o, c in zip(origin, new_lines)]


def default_pages(root: Path) -> list[str]:
    """The tracked ``docs/**/*.md`` and the root README.md (every such file when ``root`` is not a git checkout)."""
    pages: list[str] = []
    if (root / ".git").exists():
        r = subprocess.run(["git", "-C", str(root), "ls-files", "--", "docs", "README.md"], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
        if r.returncode == 0:
            pages = [p for p in r.stdout.splitlines() if p.endswith(".md") and (root / p).is_file()]
    else:
        pages = [p.relative_to(root).as_posix() for p in (root / "docs").rglob("*.md") if p.is_file()]
        if (root / "README.md").is_file():
            pages.append("README.md")
    return sorted(set(pages))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check (and with --fix, rewrite) how the wiki writes mathematics.")
    ap.add_argument("pages", nargs="*", help="pages to check, relative to --root (default: the tracked docs/**/*.md and README.md)")
    ap.add_argument("--fix", action="store_true", help="rewrite legacy forms and bare < and > into the two accepted forms")
    ap.add_argument("--root", type=Path, default=ROOT, help="the repository root (default: this checkout)")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    macros, notes = load_macros(root)
    for note in notes:
        print(f"docs math: note: {note}")
    pages = []
    for p in args.pages or default_pages(root):
        path = Path(p)
        pages.append(path.resolve().relative_to(root).as_posix() if path.is_absolute() and root in path.resolve().parents else path.as_posix())
    total = 0
    for rel in pages:
        path = root / rel
        try:
            raw = path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"{rel}:1: cannot be read as UTF-8 ({exc})")
            total += 1
            continue
        eol = "\r\n" if "\r\n" in raw else "\n"
        text = raw.replace("\r\n", "\n")
        res = analyse(text, macros)
        findings = res.findings
        if args.fix and res.text != text:
            path.write_bytes(res.text.replace("\n", eol).encode("utf-8"))
            print(f"{rel}: {res.display} display block(s), {res.inline} inline span(s), {res.signs} sign(s), {res.breaks} row break(s) rewritten")
            findings = analyse(res.text, macros).findings
        for line_no, msg in findings:
            print(f"{rel}:{line_no}: {msg}")
        total += len(findings)
    print(f"docs math: {len(pages)} page(s) checked, {total} finding(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
