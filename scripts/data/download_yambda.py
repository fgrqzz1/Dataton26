
from pathlib import Path
import json
from datetime import datetime, timezone

from huggingface_hub import HfApi, snapshot_download


REPO_ID = "yandex/yambda"
REPO_TYPE = "dataset"

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "yambda_50m"
)

ALLOW_PATTERNS = [
    "flat/50m/*.parquet",
    "artist_item_mapping.parquet",
    "album_item_mapping.parquet",
]

EXPECTED_FILES = [
    "flat/50m/listens.parquet",
    "flat/50m/likes.parquet",
    "flat/50m/dislikes.parquet",
    "flat/50m/unlikes.parquet",
    "flat/50m/undislikes.parquet",
    "flat/50m/multi_event.parquet",
    "artist_item_mapping.parquet",
    "album_item_mapping.parquet",
]

def download_dataset():

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print()
    print("YAMBDA DATASET DOWNLOAD")

    api = HfApi()

    info = api.dataset_info(
        repo_id=REPO_ID,
        revision="main"
    )

    revision = info.sha

    print(f"Dataset: {REPO_ID}")
    print(f"Revision: {revision}")
    print(f"Destination: {DATA_DIR}")

    snapshot_download(
        repo_id=REPO_ID,
        repo_type=REPO_TYPE,
        revision=revision,
        allow_patterns=ALLOW_PATTERNS,
        local_dir=str(DATA_DIR),
    )

    print("\nDownload completed!")


def validate_files():

    print("\nChecking downloaded files...")

    manifest_files = []
    missing_files = []

    for relative_path in EXPECTED_FILES:

        file_path = DATA_DIR / relative_path

        if not file_path.exists():
            missing_files.append(relative_path)
            print(f"[MISSING] {relative_path}")
            continue

        size_bytes = file_path.stat().st_size

        manifest_files.append({
            "path": relative_path,
            "size_bytes": size_bytes,
        })

        print(
            f"[OK] {relative_path} "
            f"({size_bytes / 1024**2:.2f} MB)"
        )

    if missing_files:
        raise RuntimeError(
            "Some files were not downloaded: "
            + ", ".join(missing_files)
        )

    return manifest_files


def save_manifest(files, revision):

    total_size = sum(
        item["size_bytes"] for item in files
    )

    manifest = {
        "dataset": REPO_ID,
        "version": "50m",
        "format": "flat",
        "revision": revision,
        "downloaded_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "files": files,
        "total_size_bytes": total_size,
    }

    manifest_path = DATA_DIR / "manifest.json"

    with open(
        manifest_path,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            manifest,
            f,
            ensure_ascii=False,
            indent=4
        )

    print("\nManifest saved:", manifest_path)

    print(
        f"Total downloaded size: "
        f"{total_size / 1024**3:.2f} GB"
    )

if __name__ == "__main__":

    download_dataset()

    info = HfApi().dataset_info(
        repo_id=REPO_ID,
        revision="main"
    )

    files = validate_files()

    save_manifest(
        files=files,
        revision=info.sha
    )

    print("\n" + "=" * 60)
    print("ALL DATA FILES DOWNLOADED AND VERIFIED!")
    print("=" * 60)
