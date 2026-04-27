import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path


def parse_item_id(item_name: str) -> str:
    match = re.search(r'(\d+)$', item_name)
    if match:
        return str(int(match.group(1)))
    return item_name


def get_dimensions(chain: dict) -> set[str]:
    dims: set[str] = set()
    for key in ('selected_dimensions_1', 'selected_dimensions_2'):
        for dim in chain.get(key) or []:
            if dim:
                dims.add(dim)
    return dims


def format_delivery_date(d: date) -> str:
    return d.strftime('%a, %b %-d, %Y')


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Convert a directory of output JSON files into a tracking CSV.'
    )
    parser.add_argument('input_dir', type=Path, help='Directory containing Item_XXXXX.json files')
    parser.add_argument(
        '-o', '--output', type=Path,
        help='Output CSV path (defaults to <input_dir>/output.csv)'
    )
    args = parser.parse_args()

    input_dir: Path = args.input_dir
    if not input_dir.is_dir():
        parser.error(f'Not a directory: {input_dir}')

    json_files = sorted(input_dir.glob('Item_*.json'))
    if not json_files:
        parser.error(f'No Item_*.json files found in {input_dir}')

    items = []
    for path in json_files:
        with path.open('r', encoding='utf-8') as f:
            items.append(json.load(f))

    # Collect all dimensions across both chains of all items.
    all_dimensions: set[str] = set()
    for item in items:
        for chain_key in ('causal_chain_1', 'causal_chain_2'):
            chain = item.get(chain_key) or {}
            all_dimensions |= get_dimensions(chain)

    sorted_dimensions = sorted(all_dimensions)
    delivery_date = format_delivery_date(date.today())

    output_path = args.output or (input_dir / 'output.csv')

    fixed_headers = [
        'Item ID',
        'Dataset / Domain',
        'Delivery Date',
        'Last Rework Date',
        'Status',
        'Notes',
    ]
    headers = fixed_headers + sorted_dimensions

    with output_path.open('w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=headers)
        writer.writeheader()

        for item in items:
            item_dims: set[str] = set()
            for chain_key in ('causal_chain_1', 'causal_chain_2'):
                chain = item.get(chain_key) or {}
                item_dims |= get_dimensions(chain)

            dataset = item.get('dataset') or ''
            domain = item.get('domain') or ''
            merged = f'{dataset} ({domain})' if dataset and domain else dataset or domain
            dataset_domain = merged.replace('_', '')

            row: dict = {
                'Item ID': parse_item_id(item.get('item_name', '')),
                'Dataset / Domain': dataset_domain,
                'Delivery Date': delivery_date,
                'Last Rework Date': '',
                'Status': '',
                'Notes': '',
            }
            for dim in sorted_dimensions:
                row[dim] = 'yes' if dim in item_dims else ''

            writer.writerow(row)

    print(f'Wrote {len(items)} rows to {output_path}')


if __name__ == '__main__':
    main()
