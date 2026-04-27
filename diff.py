import argparse
import difflib
import sys
from pathlib import Path


RESET = "\033[0m"
RED = "\033[31m"
GREEN = "\033[32m"
CYAN = "\033[36m"
BOLD = "\033[1m"
DIM = "\033[2m"


def colorize_line(line: str) -> str:
    if line.startswith("+++") or line.startswith("---"):
        return f"{BOLD}{line}{RESET}"
    if line.startswith("@@"):
        return f"{CYAN}{line}{RESET}"
    if line.startswith("+"):
        return f"{GREEN}{line}{RESET}"
    if line.startswith("-"):
        return f"{RED}{line}{RESET}"
    return f"{DIM}{line}{RESET}"


def diff_files(path_a: Path, path_b: Path) -> list[str]:
    lines_a = path_a.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    lines_b = path_b.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    return list(difflib.unified_diff(
        lines_a,
        lines_b,
        fromfile=str(path_a),
        tofile=str(path_b),
    ))


def find_common_files(dir_a: Path, dir_b: Path, pattern: str) -> list[str]:
    names_a = {p.name for p in dir_a.glob(pattern)}
    names_b = {p.name for p in dir_b.glob(pattern)}
    return sorted(names_a & names_b)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Show unified diffs for files with the same name across two directories."
    )
    parser.add_argument("dir_a", type=Path, help="First directory")
    parser.add_argument("dir_b", type=Path, help="Second directory")
    parser.add_argument(
        "--pattern", default="*",
        help="Glob pattern to filter files (default: *)"
    )
    parser.add_argument(
        "--no-color", action="store_true",
        help="Disable colored output"
    )
    args = parser.parse_args()

    dir_a: Path = args.dir_a
    dir_b: Path = args.dir_b

    if not dir_a.is_dir():
        raise SystemExit(f"Not a directory: {dir_a}")
    if not dir_b.is_dir():
        raise SystemExit(f"Not a directory: {dir_b}")

    use_color = not args.no_color and sys.stdout.isatty()

    common = find_common_files(dir_a, dir_b, args.pattern)
    if not common:
        print(f"No files matching {args.pattern!r} found in both directories.")
        return

    identical = []
    diffed = []

    for name in common:
        diff = diff_files(dir_a / name, dir_b / name)
        if not diff:
            identical.append(name)
            continue

        diffed.append(name)
        header = f"=== {name} ==="
        print(f"\n{BOLD}{header}{RESET}" if use_color else f"\n{header}")

        for line in diff:
            line = line.rstrip("\n")
            print(colorize_line(line) if use_color else line)

    print()
    if identical:
        print(f"Identical ({len(identical)}): {', '.join(identical)}")
    if diffed:
        print(f"Differing ({len(diffed)}): {', '.join(diffed)}")
    else:
        print("All common files are identical.")


if __name__ == "__main__":
    main()
