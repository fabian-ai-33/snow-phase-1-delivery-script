# snow-phase-1-converter

## Setup

```bash
uv sync
```

## Delivery

Converts all items in `input/`, generates output JSON files and a CSV report, then packages everything into a dated zip under `delivery/`.

```bash
bash deliver.sh
```

Output lands in `delivery/YYYY-MM-DD/`:
- `output/` — converted JSON files
- `report.csv` — summary CSV
- `phase_1_YYYY-MM-DD.zip` — zipped output

---

## Utilities

### detect.py — scan output files for flagged keywords

Scans files in a directory for words or symbols that may need review (e.g. `Historical`, `Future`, em-dashes, semicolons).

```bash
python detect.py <directory>

# Restrict to a file pattern
python detect.py output/ --pattern "*.json"

# Add extra keywords or symbols on the fly
python detect.py output/ --word "deprecated" --symbol ";"

# Case-sensitive matching
python detect.py output/ --case-sensitive

# Plain output (no color)
python detect.py output/ --no-color
```

Edit `WORD_KEYWORDS` and `SYMBOL_KEYWORDS` at the top of [detect.py](detect.py) to change the default flagged terms.

---

### search_output.py — search causal chain fields for keywords

Fuzzy-searches `root_cause`, `impact`, and causal chain steps across all output JSON files.

```bash
python search_output.py <keyword> [<keyword> ...]

# Search a specific directory instead of delivery/**/output/
python search_output.py "weather event" --dir output/

# Show full matching text
python search_output.py "supply chain" -v

# Restrict to a specific field
python search_output.py "flood" --field root_cause

# Tune fuzzy match sensitivity (0–1, default 0.75)
python search_output.py "drought" --threshold 0.8
```

By default searches all `delivery/**/output/` directories automatically.

---

### fix.py — patch dimension mismatches from CSV

Compares `chain_1_dimensions.csv` and `chain_2_dimensions.csv` against `Item_XXXXX.json` files and patches any mismatches. Works on both raw SuperAnnotate input JSONs and converted output JSONs. Patched files are written to a `fixed/` subdirectory.

```bash
python fix.py <directory>

# Preview diffs without writing anything
python fix.py input/ --dry-run

# Use non-default CSV files
python fix.py input/ --chain1-csv my_chain1.csv --chain2-csv my_chain2.csv
```

The two dimension CSVs (`chain_1_dimensions.csv`, `chain_2_dimensions.csv`) should have an `item` column and one column per dimension, with `yes` marking selected dimensions.
