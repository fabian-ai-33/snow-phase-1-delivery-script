
set -euo pipefail

OUTPUT_DIR="output"
DELIVERY_ROOT="delivery"
STAMP=$(date +%Y-%m-%d)
DELIVERY_DIR="$DELIVERY_ROOT/$STAMP"
ZIP_NAME="phase_1_${STAMP}.zip"

rm -rf "$OUTPUT_DIR"
python3 convert_directory.py input "$OUTPUT_DIR"
python3 convert_output_to_csv.py "$OUTPUT_DIR"

zip -r "$ZIP_NAME" "$OUTPUT_DIR"

mkdir -p "$DELIVERY_DIR"
mv "$OUTPUT_DIR/output.csv" "$DELIVERY_DIR/report.csv"
mv "$OUTPUT_DIR" "$DELIVERY_DIR"/
mv "$ZIP_NAME" "$DELIVERY_DIR"/