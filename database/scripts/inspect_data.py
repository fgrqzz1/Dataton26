
from pathlib import Path
import pyarrow.parquet as pq


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "yambda_50m"
)

FILES = {
    "multi_event": DATA_DIR / "flat" / "50m" / "multi_event.parquet",
    "artist_mapping": DATA_DIR / "artist_item_mapping.parquet",
    "album_mapping": DATA_DIR / "album_item_mapping.parquet",
}

def inspect_file(name, file_path):

    print("\n")
    print(f"FILE: {name}")
    print()

    if not file_path.exists():
        print(f"[ERROR] File not found: {file_path}")
        return

    parquet_file = pq.ParquetFile(file_path)

    metadata = parquet_file.metadata
    schema = parquet_file.schema_arrow

    print(f"Path: {file_path}")
    print(f"Size: {file_path.stat().st_size / 1024**2:.2f} MB")
    print(f"Rows: {metadata.num_rows:,}")
    print(f"Row groups: {metadata.num_row_groups}")
    print(f"Columns: {len(schema)}")

    print("\n--- SCHEMA ---")

    for field in schema:
        print(
            f"{field.name:30} "
            f"{str(field.type):20} "
            f"nullable={field.nullable}"
        )

    print("\n--- SAMPLE DATA ---")

    batches = parquet_file.iter_batches(
        batch_size=5
    )

    first_batch = next(batches, None)

    if first_batch is not None:
        print(first_batch.to_pandas().to_string(index=False))



if __name__ == "__main__":

    print("YAMBDA DATA INSPECTION")
    print(f"Project root: {PROJECT_ROOT}")

    for name, file_path in FILES.items():
        inspect_file(name, file_path)

    print("\n")
    print("INSPECTION COMPLETED")
    print()
