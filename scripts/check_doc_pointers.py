#!/usr/bin/env python3
"""A pointer into a documentation page names a section, never a line (BL-131; the line pointers of the governance
sources went stale when the case pages grew).

Rules, over every tracked text file (`git ls-files`, untracked-not-ignored included; a binary or non-UTF-8 file is
skipped, never a crash):
  1. Every `docs/<path>.md#<anchor>` names a tracked page and an anchor that is the GitHub slug of one of its headings:
     the heading text without its `#` marks and a trailing `#` run, inline code, link and emphasis marks dropped (the
     text inside kept), lower-cased, every character that is not a letter, a digit, a space, a hyphen or an underscore
     removed (non-ASCII letters stay), each space a hyphen; the second and later headings with one slug take the
     suffixes `-1`, `-2`. Headings inside fenced code blocks are not headings.
  2. Outside `docs/`, `changes/`, `CHANGELOG.md` and the baked tree `data/derived/`, a line pointer into a page
     (`docs/<path>.md` followed by `:<digits>`, a range or a comma list) is refused: write the anchor form. A finding
     line `path:3: message` quoted in a string (digits followed by a colon) is not a pointer.
  3. Inside `docs/**/*.md`, outside the generated blocks (`<!-- name:begin -->` to `<!-- name:end -->`), a citation of a
     `.tex` file with a line (`name.tex:12`, `name.tex line 12`, `name.tex, equation at line 12`) is refused: cite the
     section or subsection title and the file name.
  4. Inside `docs/**/*.md`, a pointer `<tracked path>:<n>`, `<n>-<m>` or a comma list into a tracked text file (a path
     that ends a tracked path at a `/`, once, counts) must lie inside the file (every number at most its number of lines).
  5. Inside `docs/contracts/engine/*.md`, outside fenced code blocks, a `.py` path followed by `:<digits>` (a line, a range
     or a comma list) that is not a tracked file of this repository, and the bare continuation of such a pointer
     (`` `a.py:12` and `:30-40` ``), is refused: the engine package and its tests are not tracked here, so a line goes
     stale at every engine release; write `<path>.py :: <symbol>` (a method as `Class.method`, several symbols separated
     by commas, `module docstring` for the docstring). A pointer into a tracked file stays under rule 4; a dossier
     reference by line (`dossier 05 line 476`) names no `.py` path and is not a pointer.
A deliberate exception is the HTML comment `<!-- pointer-ok: <reason> -->` on the same line of a Markdown file, and
nothing else.
Exit 0 when clean, exit 1 with one line `path:line: message` per finding.
Usage: python scripts/check_doc_pointers.py [repo_root]
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent

PAGE = r"docs/[\w./-]+?\.md"
ANCHOR_PTR = re.compile(r"(?<![\w./-])(" + PAGE + r")#([\w-]+)")
LINES = r"\d+(?:-\d+)?(?:,\s*\d+(?:-\d+)?)*"
# `path:3: message` is the form of a finding line, not a pointer
LINE_PTR = re.compile(r"(?<![\w./-])(" + PAGE + r")(:" + LINES + r")(?!\w|:)")
TEX_LINE = re.compile(r"[\w.-]+\.tex`?(?::\d+|[^.\n]{0,30}?\blines?\s+\d+)")
PATH_LINE = re.compile(r"(?<![\w./@:-])(\w[\w./+@-]*\.\w+):(" + LINES + r")(?!\w|:)")
PY_LINE = re.compile(r"(?<![\w./@:-])(\w[\w./+@-]*\.py):(" + LINES + r")(?!\w|:)")
# the continuation of a pointer: `a.py:12` and `:30-40`
CONTINUATION = re.compile(r"(?<=[`\s,(;\[])(:" + LINES + r")(?![\w:])")
ENGINE_PAGE = re.compile(r"^docs/contracts/engine/[^/]+\.md$")
BEGIN = re.compile(r"<!--\s*([\w-]+):begin\s*-->")
END = re.compile(r"<!--\s*([\w-]+):end\s*-->")
MARKER = re.compile(r"<!--\s*pointer-ok:[^>]*-->")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
# where a line pointer is allowed: the pages, the changelog fragments, the baked trees
LINE_PTR_FREE = ("docs/", "changes/", "data/derived/")
ENGINE_HINT = ("the engine is not tracked here and a line goes stale at every release; "
               "write <path>.py :: <symbol> (Class.method, several symbols separated by commas)")


def tracked() -> list[str]:
    cmd = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return sorted({ln.strip() for ln in out.splitlines() if ln.strip()})


def read_text(rel: str) -> str | None:
    """The text of a tracked file, None for a missing, binary or non-UTF-8 one."""
    try:
        raw = (ROOT / rel).read_bytes()
    except OSError:
        return None
    if b"\0" in raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def slug(heading: str) -> str:
    """The GitHub slug of one heading's text (the duplicate suffix is added by `anchors`)."""
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)          # a link keeps its text
    t = re.sub(r"<[^>]+>", "", t)                                      # inline HTML
    t = t.replace("`", "")                                             # inline code keeps its text
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)                          # strong
    t = re.sub(r"\*(.+?)\*", r"\1", t)                                 # emphasis
    t = t.strip().lower()
    return "".join(c for c in t if c.isalnum() or c in " -_").replace(" ", "-")


def anchors(text: str) -> set[str]:
    out: set[str] = set()
    seen: dict[str, int] = {}
    fence = ""
    for line in text.splitlines():
        f = FENCE.match(line)
        if f:
            mark = f.group(1)
            if not fence:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence) and not line.strip(" `~"):
                fence = ""
            continue
        if fence:
            continue
        h = HEADING.match(line)
        if not h:
            continue
        s = slug(h.group(1) or "")
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.add(s if n == 0 else f"{s}-{n}")
    return out


def line_count(text: str) -> int:
    return text.count("\n") + (0 if not text or text.endswith("\n") else 1)


def numbers(spec: str) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", spec)]


def main() -> int:
    files = [f for f in tracked() if (ROOT / f).is_file()]
    tracked_set = set(files)
    texts: dict[str, str] = {}
    for rel in files:
        t = read_text(rel)
        if t is not None:
            texts[rel] = t
    page_anchors: dict[str, set[str]] = {}

    def resolve(target: str) -> str | None:
        """A tracked path, or the one tracked file whose path ends with `/<target>` (a module cited from its package)."""
        if target in tracked_set:
            return target
        ends = [f for f in files if f.endswith("/" + target)]
        return ends[0] if len(ends) == 1 else None
    findings: list[str] = []

    def page_anchor_set(page: str) -> set[str] | None:
        if page not in tracked_set or page not in texts:
            return None
        if page not in page_anchors:
            page_anchors[page] = anchors(texts[page])
        return page_anchors[page]

    for rel, text in texts.items():
        markdown = rel.endswith(".md")
        in_docs_page = markdown and rel.startswith("docs/")
        free = rel == "CHANGELOG.md" or rel.startswith(LINE_PTR_FREE)
        engine_page = bool(ENGINE_PAGE.match(rel))
        block = ""
        fence = ""
        for no, line in enumerate(text.split("\n"), 1):
            line = line.rstrip("\r")
            fenced = bool(fence)
            f = FENCE.match(line)
            if f:
                mark = f.group(1)
                if not fence:
                    fence = mark
                    fenced = True
                elif mark[0] == fence[0] and len(mark) >= len(fence) and not line.strip(" `~"):
                    fence = ""
                    fenced = True
            opened = BEGIN.search(line)
            closed = END.search(line)
            inside = bool(block) or bool(opened)
            if opened:
                block = opened.group(1)
            if closed and closed.group(1) == block:
                block = ""
            if markdown and MARKER.search(line):
                continue
            for m in ANCHOR_PTR.finditer(line):
                page, anchor = m.group(1), m.group(2)
                known = page_anchor_set(page)
                if known is None:
                    findings.append(f"{rel}:{no}: {page}#{anchor}: no such page")
                elif anchor not in known:
                    findings.append(f"{rel}:{no}: {page}#{anchor}: the page has no heading with that anchor")
            if not free:
                for m in LINE_PTR.finditer(line):
                    findings.append(f"{rel}:{no}: {m.group(1)}{m.group(2)}: a pointer into a page names a section, "
                                    f"write docs/<page>.md#<anchor>")
            if in_docs_page and not inside:
                for m in TEX_LINE.finditer(line):
                    findings.append(f"{rel}:{no}: {m.group(0)!r}: a .tex file is cited by the title of its section or "
                                    f"subsection and its file name, never by a line")
            if in_docs_page:
                for m in PATH_LINE.finditer(line):
                    target = m.group(1)
                    resolved = resolve(target)
                    body = texts.get(resolved) if resolved else None
                    if body is None:
                        continue
                    total = line_count(body)
                    if any(n > total or n < 1 for n in numbers(m.group(2))):
                        findings.append(f"{rel}:{no}: {target}:{m.group(2)}: the file has {total} lines")
            if engine_page and not fenced:
                for m in PY_LINE.finditer(line):
                    if resolve(m.group(1)) is None:
                        findings.append(f"{rel}:{no}: {m.group(1)}:{m.group(2)}: {ENGINE_HINT}")
                if ".py" in line:
                    for m in CONTINUATION.finditer(line):
                        findings.append(f"{rel}:{no}: {m.group(1)}: the continuation of a line pointer; {ENGINE_HINT}")
    for f in findings:
        print(f)
    if findings:
        print(f"doc pointers: {len(findings)} finding(s)")
        return 1
    print("doc pointers: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
