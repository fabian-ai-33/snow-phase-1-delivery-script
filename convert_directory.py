import argparse
import json
from pathlib import Path
from typing import Iterable

from convert_item import build_standardized_payload


def discover_items(input_dir: Path, pattern: str) -> Iterable[Path]:
    yield from sorted(input_dir.glob(pattern))


def convert_file(source_path: Path, destination_dir: Path, include_metadata: bool = False) -> Path:
    with source_path.open('r', encoding='utf-8') as source_file:
        data = json.load(source_file)

    payload = build_standardized_payload(data, include_metadata=include_metadata)

    destination_dir.mkdir(parents=True, exist_ok=True)
    destination_path = destination_dir / source_path.name
    with destination_path.open('w', encoding='utf-8') as target_file:
        json.dump(payload, target_file, ensure_ascii=False, indent=2)

    return destination_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Batch convert SuperAnnotate items into standardized JSON payloads.'
    )
    parser.add_argument('input_dir', type=Path, help='Directory containing Item_XXXX.json files')
    parser.add_argument('output_dir', type=Path, help='Directory to place converted JSON files')
    parser.add_argument(
        '--pattern', default='Item_*.json',
        help='Glob used to find SuperAnnotate item files (default: Item_*.json)'
    )
    parser.add_argument(
        '--metadata', action='store_true',
        help='Include annotatorEmail and qaEmail from the source metadata'
    )

    args = parser.parse_args()

    source_dir: Path = args.input_dir
    destination_dir: Path = args.output_dir
    pattern: str = args.pattern

    if not source_dir.exists():
        raise SystemExit(f'Input directory {source_dir} does not exist')

    files = list(discover_items(source_dir, pattern))
    if not files:
        raise SystemExit(f'No files matching pattern {pattern!r} found in {source_dir}')

    for file_path in files:
        destination_path = convert_file(file_path, destination_dir, include_metadata=args.metadata)
        print(f'Converted {file_path} -> {destination_path}')


if __name__ == '__main__':
    main()
