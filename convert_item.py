import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional


def first_attribute_value(instance: Dict[str, Any]) -> Optional[str]:
    attrs = instance.get('attributes') or []
    if attrs:
        return attrs[0].get('name')
    return None


def find_value_by_path(instances: List[Dict[str, Any]], target: str) -> Optional[str]:
    for instance in instances:
        path = instance.get('element_path') or []
        if path and path[0] == target:
            value = first_attribute_value(instance)
            if value is not None:
                return value
    return None


def find_values_by_path(instances: List[Dict[str, Any]], target: str) -> List[str]:
    values: List[str] = []
    for instance in instances:
        path = instance.get('element_path') or []
        if path and path[0] == target:
            for attr in (instance.get('attributes') or []):
                name = attr.get('name')
                if name is not None:
                    values.append(name)
    return values


def find_value_by_group_name(instances: List[Dict[str, Any]], group_name: str) -> Optional[str]:
    for instance in instances:
        for attr in (instance.get('attributes') or []):
            if attr.get('groupName') == group_name:
                return attr.get('name')
    return None


def collect_steps(instances: List[Dict[str, Any]], step_key: str) -> List[str]:
    step_texts: List[tuple[int, str]] = []
    for instance in instances:
        path = instance.get('element_path') or []
        if (
            len(path) == 3
            and path[0] == step_key
            and isinstance(path[1], int)
            and isinstance(path[2], str)
            and instance.get('className', '').startswith('description')
        ):
            text = first_attribute_value(instance)
            if text:
                step_texts.append((path[1], text.strip()))
    step_texts.sort(key=lambda item: item[0])
    return [text for _, text in step_texts]


def build_standardized_payload(data: Dict[str, Any], include_metadata: bool = False) -> Dict[str, Any]:
    metadata = data.get('metadata', {})
    instances = data.get('instances', [])

    payload = {
        'item_name': metadata.get('name'),
        'domain': find_value_by_path(instances, 'domain'),
        'variable': find_value_by_path(instances, 'variable'),
        'dataset': find_value_by_path(instances, 'dataset'),
        'chart_description': find_value_by_path(instances, 'description'),
        'source': (lambda u: u.split('/')[-1] if u else None)(find_value_by_group_name(instances, 'value_plot')),
        'causal_chain_1': {
            'steps': collect_steps(instances, 'step_1'),
            'root_cause': find_value_by_path(instances, 'root_cause_1'),
            'impact': find_value_by_path(instances, 'impact_1'),
            'selected_dimensions_1': find_values_by_path(instances, 'selected_dimensions_3'),
        },
        'causal_chain_2': {
            'steps': collect_steps(instances, 'step_2'),
            'root_cause': find_value_by_path(instances, 'root_cause_2'),
            'impact': find_value_by_path(instances, 'impact_2'),
            'selected_dimensions_2': find_values_by_path(instances, 'selected_dimensions_4'),
        },
    }

    if include_metadata:
        payload['annotatorEmail'] = metadata.get('annotatorEmail')
        payload['qaEmail'] = metadata.get('qaEmail')

    # Normalize 'Null' strings to actual nulls.
    for key in ('domain', 'variable', 'dataset', 'source', 'chart_description'):
        value = payload.get(key)
        if isinstance(value, str) and value.strip().lower() == 'null':
            payload[key] = None

    for chain_key in ('causal_chain_1', 'causal_chain_2'):
        chain = payload.get(chain_key, {})
        for field in ('root_cause', 'impact'):
            value = chain.get(field)
            if isinstance(value, str) and value.strip().lower() == 'null':
                chain[field] = None

    return payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description='Convert Snow Phase-1 item JSON into a standardized schema.'
    )
    parser.add_argument('input', type=Path, help='Path to the Item_XXXX.json file')
    parser.add_argument(
        '-o', '--output', type=Path,
        help='Where to write the standardized JSON (prints to stdout if omitted)'
    )
    parser.add_argument(
        '--metadata', action='store_true',
        help='Include annotatorEmail and qaEmail from the source metadata'
    )

    args = parser.parse_args()

    with args.input.open('r', encoding='utf-8') as source_file:
        data = json.load(source_file)

    payload = build_standardized_payload(data, include_metadata=args.metadata)

    if args.output:
        with args.output.open('w', encoding='utf-8') as target_file:
            json.dump(payload, target_file, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
