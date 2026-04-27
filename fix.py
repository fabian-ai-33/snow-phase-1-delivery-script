#!/usr/bin/env python3
"""
fix.py — Compare CSV dimension assignments against Item JSON files and patch mismatches.

Accepts two chain-specific CSVs (chain_1_dimensions.csv / chain_2_dimensions.csv).
Chain 1 CSV drives selected_dimensions_1; chain 2 CSV drives selected_dimensions_2.

Supports two JSON formats:
  - Raw (SuperAnnotate input): has `instances` array; patches selected_dimensions_1/2
    and rebuilds initial_dimensions from their union.
  - Converted (output): has `causal_chain_1/2`; patches each chain directly.

Writes patched copies to a `fixed/` subdirectory inside the JSON directory.
"""

import argparse
import copy
import difflib
import json
import re
import sys
from pathlib import Path

import csv as csv_module

DIMENSION_COLUMNS = [
    "Dimension 1",
    "Dimension 2 - General",
    "Dimension 2 - Specialist",
    "Dimension 3 - Straightforward",
    "Dimension 3 - Predictable",
    "Dimension 3 - Variable",
    "Dimension 4 - Explicit",
    "Dimension 4 - Implied",
    "Dimension 4 - Implicit",
    "Dimension 5 - Certain",
    "Dimension 5 - Likely",
    "Dimension 5 - Uncertain",
    "Dimension 6 - Level 2",
    "Dimension 6 - Level 3",
]

DIMENSION_COLUMNS_SET = set(DIMENSION_COLUMNS)


def parse_chain_csv(csv_path: Path) -> dict[int, list[str]]:
    """Parse a chain CSV and return {item_id: sorted_dimensions}.

    Expected format:
        item,Dimension 1,Dimension 2 - General,...
        Item_00052,,yes,...
    """
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv_module.DictReader(f)
        rows = list(reader)

    result: dict[int, list[str]] = {}
    for row in rows:
        raw_item = (row.get("item") or "").strip()
        if not raw_item:
            continue
        m = re.search(r"(\d+)", raw_item)
        if not m:
            continue
        item_id = int(m.group(1))
        dims = sorted(
            col for col in DIMENSION_COLUMNS
            if col in row and row[col].strip().lower() == "yes"
        )
        result[item_id] = dims

    return result


def find_json_file(directory: Path, item_id: int) -> Path | None:
    """Locate Item_XXXXX.json for the given item_id in directory."""
    candidate = directory / f"Item_{item_id:05d}.json"
    if candidate.exists():
        return candidate
    matches = list(directory.glob(f"*{item_id:05d}*.json"))
    return matches[0] if matches else None


def is_output_format(data: dict) -> bool:
    """True if this is a converted output JSON (has causal_chain_1), not a raw input JSON."""
    return "causal_chain_1" in data and "instances" not in data


def show_diff(json_dims: list[str], csv_dims: list[str], label: str) -> bool:
    """Print a unified diff between json_dims and csv_dims. Returns True if there was a diff."""
    json_lines = [f"  {d}\n" for d in json_dims]
    csv_lines = [f"  {d}\n" for d in csv_dims]
    diff = list(
        difflib.unified_diff(
            json_lines,
            csv_lines,
            fromfile=f"JSON {label}",
            tofile=f"CSV {label} (expected)",
            lineterm="",
        )
    )
    if diff:
        print(f"  [{label}]")
        print("\n".join(f"  {line}" for line in diff))
        return True
    return False


# ── Converted output format (causal_chain_1/2) ───────────────────────────────

def output_get_chain_dims(data: dict) -> tuple[list[str], list[str], list[str], list[str]]:
    """Return (chain1_known, chain1_unknown, chain2_known, chain2_unknown)."""
    c1 = data.get("causal_chain_1", {}).get("selected_dimensions_1") or []
    c2 = data.get("causal_chain_2", {}).get("selected_dimensions_2") or []

    def split(dims):
        known = sorted(d for d in dims if d in DIMENSION_COLUMNS_SET)
        unknown = sorted(d for d in dims if d not in DIMENSION_COLUMNS_SET)
        return known, unknown

    c1_known, c1_unknown = split(c1)
    c2_known, c2_unknown = split(c2)
    return c1_known, c1_unknown, c2_known, c2_unknown


def output_patch(data: dict, new_c1: list[str], new_c2: list[str],
                 c1_unknown: list[str], c2_unknown: list[str]) -> dict:
    patched = copy.deepcopy(data)
    patched["causal_chain_1"]["selected_dimensions_1"] = sorted(new_c1) + c1_unknown
    patched["causal_chain_2"]["selected_dimensions_2"] = sorted(new_c2) + c2_unknown
    return patched


# ── Raw input format (SuperAnnotate `instances`) ──────────────────────────────

def raw_get_chain_dims(data: dict) -> tuple[list[str], list[str], list[str], list[str]]:
    """Return (c1_known, c1_unknown, c2_known, c2_unknown) from selected_dimensions_1/2."""
    def get(instances, path_key):
        for inst in instances:
            path = inst.get("element_path") or []
            if path and path[0] == path_key:
                names = [a.get("name") for a in (inst.get("attributes") or []) if a.get("name")]
                known = sorted(n for n in names if n in DIMENSION_COLUMNS_SET)
                unknown = sorted(n for n in names if n not in DIMENSION_COLUMNS_SET)
                return known, unknown
        return [], []

    instances = data.get("instances", [])
    c1_known, c1_unknown = get(instances, "selected_dimensions_1")
    c2_known, c2_unknown = get(instances, "selected_dimensions_2")
    return c1_known, c1_unknown, c2_known, c2_unknown


def raw_patch(data: dict, new_c1: list[str], new_c2: list[str],
              c1_unknown: list[str], c2_unknown: list[str]) -> dict:
    """Patch selected_dimensions_1/2 and rebuild initial_dimensions from their union."""
    patched = copy.deepcopy(data)

    full_c1 = sorted(new_c1) + c1_unknown
    full_c2 = sorted(new_c2) + c2_unknown
    union = sorted(set(full_c1) | set(full_c2))

    for inst in patched.get("instances", []):
        path = inst.get("element_path") or []
        if not path:
            continue

        if path[0] == "selected_dimensions_1":
            attrs = inst.get("attributes") or []
            group_id = attrs[0].get("groupId") if attrs else None
            inst["attributes"] = [
                {"groupId": group_id, "name": d, "groupName": "value_selected_dimensions_1"}
                for d in full_c1
            ]

        elif path[0] == "selected_dimensions_2":
            attrs = inst.get("attributes") or []
            group_id = attrs[0].get("groupId") if attrs else None
            inst["attributes"] = [
                {"groupId": group_id, "name": d, "groupName": "value_selected_dimensions_2"}
                for d in full_c2
            ]

        elif path[0] == "initial_dimensions":
            for attr in inst.get("attributes") or []:
                if attr.get("groupName") == "value_initial_dimensions":
                    attr["name"] = str(union)

    return patched


# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check and patch item dimensions per-chain against two CSV files."
    )
    parser.add_argument("directory", type=Path, help="Directory containing Item_XXXXX.json files")
    parser.add_argument(
        "--chain1-csv", type=Path, default=Path("chain_1_dimensions.csv"),
        metavar="CSV",
        help="CSV for chain 1 dimensions (default: chain_1_dimensions.csv)",
    )
    parser.add_argument(
        "--chain2-csv", type=Path, default=Path("chain_2_dimensions.csv"),
        metavar="CSV",
        help="CSV for chain 2 dimensions (default: chain_2_dimensions.csv)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Show diffs but do not write patched files",
    )
    args = parser.parse_args()

    if not args.directory.is_dir():
        sys.exit(f"Not a directory: {args.directory}")
    if not args.chain1_csv.is_file():
        sys.exit(f"Chain 1 CSV not found: {args.chain1_csv}")
    if not args.chain2_csv.is_file():
        sys.exit(f"Chain 2 CSV not found: {args.chain2_csv}")

    chain1_map = parse_chain_csv(args.chain1_csv)
    chain2_map = parse_chain_csv(args.chain2_csv)

    all_ids = sorted(set(chain1_map) | set(chain2_map))
    print(f"Loaded {len(chain1_map)} chain-1 entries, {len(chain2_map)} chain-2 entries "
          f"({len(all_ids)} unique items).")

    fixed_dir = args.directory / "fixed"
    if not args.dry_run:
        fixed_dir.mkdir(exist_ok=True)

    mismatches = 0
    missing = 0

    for item_id in all_ids:
        csv_c1 = chain1_map.get(item_id, [])
        csv_c2 = chain2_map.get(item_id, [])

        json_path = find_json_file(args.directory, item_id)
        if json_path is None:
            print(f"Item {item_id:5d}: not found in {args.directory}")
            missing += 1
            continue

        with json_path.open(encoding="utf-8") as f:
            data = json.load(f)

        if is_output_format(data):
            c1_known, c1_unknown, c2_known, c2_unknown = output_get_chain_dims(data)
            patch_fn = output_patch
        else:
            c1_known, c1_unknown, c2_known, c2_unknown = raw_get_chain_dims(data)
            patch_fn = raw_patch

        diff1 = c1_known != csv_c1
        diff2 = c2_known != csv_c2

        if not diff1 and not diff2:
            print(f"Item {item_id:5d}: OK  ({json_path.name})")
            continue

        mismatches += 1
        print(f"\n{'='*60}")
        print(f"Item {item_id:5d}  —  {json_path.name}")
        print(f"{'='*60}")
        if diff1:
            show_diff(c1_known, csv_c1, "chain 1")
        if diff2:
            show_diff(c2_known, csv_c2, "chain 2")
        if c1_unknown or c2_unknown:
            print(f"  (preserving unknown — chain1: {c1_unknown}, chain2: {c2_unknown})")

        if not args.dry_run:
            patched = patch_fn(data, csv_c1, csv_c2, c1_unknown, c2_unknown)
            out_path = fixed_dir / json_path.name
            with out_path.open("w", encoding="utf-8") as f:
                json.dump(patched, f, ensure_ascii=False, indent=2)
            print(f"  → Patched written to {out_path}")

    print(f"\nDone. {mismatches} mismatch(es), {missing} missing file(s).")
    if args.dry_run and mismatches:
        print("(dry-run mode — no files written)")


if __name__ == "__main__":
    main()
