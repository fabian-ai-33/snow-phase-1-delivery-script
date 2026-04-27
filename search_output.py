#!/usr/bin/env python3
"""
Search output JSON files for keywords in causal_chain steps, root_cause, and impact fields.
Supports fuzzy/loose matching using difflib sequence matching.
"""

import json
import sys
import argparse
from pathlib import Path
from difflib import SequenceMatcher


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def fuzzy_contains(text: str, keyword: str, threshold: float) -> bool:
    """Check if keyword loosely appears in text using sliding window similarity."""
    keyword = keyword.lower()
    text_lower = text.lower()

    # Exact substring match first
    if keyword in text_lower:
        return True

    # Sliding window fuzzy match over words
    words = text_lower.split()
    kw_words = keyword.split()
    window_size = len(kw_words)

    for i in range(len(words) - window_size + 1):
        window = " ".join(words[i : i + window_size])
        if similarity(window, keyword) >= threshold:
            return True

    # Also check individual words against each keyword word for single-word queries
    if window_size == 1:
        for word in words:
            if similarity(word, keyword) >= threshold:
                return True

    return False


def search_chain(chain: dict, keywords: list[str], threshold: float) -> dict:
    """Return matched fields and snippets from a causal chain dict."""
    matches = {}

    fields = {
        "root_cause": chain.get("root_cause", ""),
        "impact": chain.get("impact", ""),
    }
    for i, step in enumerate(chain.get("steps", []), 1):
        fields[f"step_{i}"] = step

    for field, text in fields.items():
        if not text:
            continue
        matched_kws = [kw for kw in keywords if fuzzy_contains(text, kw, threshold)]
        if matched_kws:
            matches[field] = {
                "matched_keywords": matched_kws,
                "text": text,
            }

    return matches


def search_file(path: Path, keywords: list[str], threshold: float) -> dict | None:
    """Search a single JSON file. Returns result dict or None if no matches."""
    try:
        data = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError) as e:
        print(f"[WARN] Could not read {path}: {e}", file=sys.stderr)
        return None

    result = {
        "file": str(path),
        "item_name": data.get("item_name", path.stem),
        "domain": data.get("domain", ""),
        "variable": data.get("variable", ""),
        "chains": {},
    }

    for chain_key in ("causal_chain_1", "causal_chain_2"):
        chain = data.get(chain_key)
        if not chain:
            continue
        chain_matches = search_chain(chain, keywords, threshold)
        if chain_matches:
            result["chains"][chain_key] = chain_matches

    return result if result["chains"] else None


def print_results(results: list[dict], verbose: bool) -> None:
    if not results:
        print("No matches found.")
        return

    for r in results:
        print(f"\n{'='*70}")
        print(f"  {r['item_name']}  |  {r['domain']}  |  {r['variable']}")
        print(f"  File: {r['file']}")
        for chain_name, fields in r["chains"].items():
            chain_label = "Chain 1 (historical)" if "1" in chain_name else "Chain 2 (future)"
            print(f"\n  [{chain_label}]")
            for field, info in fields.items():
                kws = ", ".join(f'"{k}"' for k in info["matched_keywords"])
                print(f"    >> {field}  [matched: {kws}]")
                if verbose:
                    # Wrap text for readability
                    text = info["text"]
                    wrapped = "\n       ".join(
                        text[i : i + 100] for i in range(0, len(text), 100)
                    )
                    print(f"       {wrapped}")

    print(f"\n{'='*70}")
    print(f"Found {len(results)} matching item(s).")


def main():
    parser = argparse.ArgumentParser(
        description="Search causal chain output JSONs for keywords (fuzzy match)."
    )
    parser.add_argument(
        "keywords",
        nargs="+",
        help="One or more keywords or phrases to search for.",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=None,
        help="Directory containing output JSON files (searched recursively). "
        "Defaults to ./delivery/**/output/",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.75,
        help="Fuzzy match similarity threshold 0–1 (default: 0.75).",
    )
    parser.add_argument(
        "--field",
        choices=["root_cause", "impact", "steps", "all"],
        default="all",
        help="Restrict search to a specific field (default: all).",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Print full matching text for each hit.",
    )
    args = parser.parse_args()

    # Resolve search directory
    base = Path(__file__).parent
    if args.dir:
        search_dirs = [args.dir]
    else:
        search_dirs = list(base.glob("delivery/**/output"))
        if not search_dirs:
            search_dirs = [base]

    json_files: list[Path] = []
    for d in search_dirs:
        json_files.extend(sorted(d.glob("*.json")))

    if not json_files:
        print(f"No JSON files found in: {[str(d) for d in search_dirs]}")
        sys.exit(1)

    print(f"Searching {len(json_files)} file(s) for: {args.keywords}")
    print(f"Fuzzy threshold: {args.threshold}  |  Fields: {args.field}")

    results = []
    for path in json_files:
        result = search_file(path, args.keywords, args.threshold)
        if result is None:
            continue

        # Apply field filter
        if args.field != "all":
            for chain_name, fields in list(result["chains"].items()):
                filtered = {
                    f: v for f, v in fields.items()
                    if (args.field == "steps" and f.startswith("step_"))
                    or (args.field != "steps" and f == args.field)
                }
                if filtered:
                    result["chains"][chain_name] = filtered
                else:
                    del result["chains"][chain_name]

            if not result["chains"]:
                continue

        results.append(result)

    print_results(results, args.verbose)


if __name__ == "__main__":
    main()
