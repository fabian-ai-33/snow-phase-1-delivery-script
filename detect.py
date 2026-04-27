#!/usr/bin/env python3
"""
Scan all files in a directory for flagged keywords and symbols.
To add new keywords: edit the WORD_KEYWORDS or SYMBOL_KEYWORDS lists below.
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path


# ---------------------------------------------------------------------------
# CONFIGURATION — add or remove entries here
# ---------------------------------------------------------------------------

WORD_KEYWORDS: list[str] = [
    "Historical",
    "Future",
    "window",
    "Instructions",
]

SYMBOL_KEYWORDS: list[tuple[str, str]] = [
    # (label shown in output, actual character(s) to search for)
    ("emdash", "\u2014"),   # —
    ("semi-colon", ";"),
]

# ---------------------------------------------------------------------------
# End of configuration
# ---------------------------------------------------------------------------


RESET  = "\033[0m"
RED    = "\033[31m"
YELLOW = "\033[33m"
CYAN   = "\033[36m"
BOLD   = "\033[1m"
DIM    = "\033[2m"


@dataclass
class Match:
    keyword: str
    line_no: int
    line: str
    col: int  # 0-based start column of the first hit on this line


@dataclass
class FileResult:
    path: Path
    matches: list[Match] = field(default_factory=list)


def build_patterns(
    words: list[str],
    symbols: list[tuple[str, str]],
    case_sensitive: bool,
) -> list[tuple[str, re.Pattern]]:
    """Return (label, compiled pattern) pairs for every keyword."""
    flags = 0 if case_sensitive else re.IGNORECASE
    patterns: list[tuple[str, re.Pattern]] = []

    for word in words:
        # Word-boundary match so "window" doesn't hit "windowing"
        pattern = re.compile(r"\b" + re.escape(word) + r"\b", flags)
        patterns.append((word, pattern))

    for label, chars in symbols:
        pattern = re.compile(re.escape(chars))
        patterns.append((label, pattern))

    return patterns


def scan_file(
    path: Path,
    patterns: list[tuple[str, re.Pattern]],
) -> FileResult:
    result = FileResult(path=path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        print(f"[WARN] Could not read {path}: {e}", file=sys.stderr)
        return result

    for line_no, line in enumerate(text.splitlines(), start=1):
        for keyword, pattern in patterns:
            m = pattern.search(line)
            if m:
                result.matches.append(Match(
                    keyword=keyword,
                    line_no=line_no,
                    line=line,
                    col=m.start(),
                ))

    return result


def highlight_line(line: str, patterns: list[tuple[str, re.Pattern]], use_color: bool) -> str:
    """Underline / bold every hit in a line."""
    if not use_color:
        return line.rstrip()

    # Collect all match spans across all patterns
    spans: list[tuple[int, int]] = []
    for _, pattern in patterns:
        for m in pattern.finditer(line):
            spans.append((m.start(), m.end()))

    if not spans:
        return line.rstrip()

    spans.sort()
    out = []
    prev = 0
    for start, end in spans:
        if start < prev:  # overlapping — skip
            continue
        out.append(line[prev:start])
        out.append(f"{BOLD}{RED}{line[start:end]}{RESET}")
        prev = end
    out.append(line[prev:].rstrip())
    return "".join(out)


def print_results(
    results: list[FileResult],
    patterns: list[tuple[str, re.Pattern]],
    use_color: bool,
) -> None:
    hit_files = [r for r in results if r.matches]

    if not hit_files:
        msg = "No flagged keywords found."
        print(f"{CYAN}{msg}{RESET}" if use_color else msg)
        return

    for file_result in hit_files:
        sep = "=" * 72
        header = f"  {file_result.path}"
        print(f"\n{BOLD}{sep}{RESET}" if use_color else f"\n{sep}")
        print(f"{BOLD}{header}{RESET}" if use_color else header)
        print(f"{BOLD}{sep}{RESET}" if use_color else sep)

        # Group by line number so a line with multiple hits prints once
        by_line: dict[int, list[Match]] = {}
        for m in file_result.matches:
            by_line.setdefault(m.line_no, []).append(m)

        for line_no in sorted(by_line):
            hits = by_line[line_no]
            keywords_found = ", ".join(sorted({h.keyword for h in hits}))
            label = f"  line {line_no:>4}  [{keywords_found}]"
            print(f"{YELLOW}{label}{RESET}" if use_color else label)

            snippet = highlight_line(hits[0].line, patterns, use_color)
            print(f"           {snippet}")

    sep = "=" * 72
    print(f"\n{BOLD}{sep}{RESET}" if use_color else f"\n{sep}")

    # Summary table
    total_hits = sum(len(r.matches) for r in hit_files)
    print(
        f"{BOLD}Files with hits: {len(hit_files)}  |  Total matches: {total_hits}{RESET}"
        if use_color
        else f"Files with hits: {len(hit_files)}  |  Total matches: {total_hits}"
    )

    # Per-keyword tally
    tally: dict[str, int] = {}
    for r in hit_files:
        for m in r.matches:
            tally[m.keyword] = tally.get(m.keyword, 0) + 1
    for kw, count in sorted(tally.items(), key=lambda x: -x[1]):
        print(f"  {kw}: {count} hit(s)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scan files in a directory for flagged keywords and symbols."
    )
    parser.add_argument("input_dir", type=Path, help="Directory to scan")
    parser.add_argument(
        "--pattern", default="*",
        help="Glob pattern to filter files (default: *)",
    )
    parser.add_argument(
        "--case-sensitive", action="store_true",
        help="Make word keyword matching case-sensitive (symbols are always exact)",
    )
    parser.add_argument(
        "--no-color", action="store_true",
        help="Disable colored output",
    )
    parser.add_argument(
        "--word", metavar="WORD", action="append", dest="extra_words", default=[],
        help="Extra word keyword to search for (repeatable)",
    )
    parser.add_argument(
        "--symbol", metavar="CHAR", action="append", dest="extra_symbols", default=[],
        help="Extra symbol/character to search for (repeatable)",
    )
    args = parser.parse_args()

    input_dir: Path = args.input_dir
    if not input_dir.is_dir():
        raise SystemExit(f"Not a directory: {input_dir}")

    use_color = not args.no_color and sys.stdout.isatty()

    words = WORD_KEYWORDS + args.extra_words
    symbols = SYMBOL_KEYWORDS + [(s, s) for s in args.extra_symbols]

    patterns = build_patterns(words, symbols, case_sensitive=args.case_sensitive)

    files = sorted(input_dir.glob(args.pattern))
    files = [f for f in files if f.is_file()]
    if not files:
        raise SystemExit(f"No files matching {args.pattern!r} found in {input_dir}")

    print(f"Scanning {len(files)} file(s) in {input_dir} ...")
    print(f"Word keywords : {[w for w, _ in patterns if len(w) > 1 or w.isalpha()]}")
    print(f"Symbol keywords: {[(label, chars) for label, chars in symbols]}")

    results = [scan_file(f, patterns) for f in files]
    print_results(results, patterns, use_color)


if __name__ == "__main__":
    main()
