import hashlib
import json
import logging

from pathlib import Path
from datetime import datetime, timezone

from src.config import load_config, PROJECT_ROOT


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def calculate_checksum(file_path: Path) -> str:
    """Calculate a SHA-256 checksum."""

    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            sha256.update(chunk)

    return sha256.hexdigest()


def generate_inventory() -> list:
    """Generate metadata for all raw data files."""

    config = load_config()

    raw_path = PROJECT_ROOT / config["paths"]["raw_data"]

    if not raw_path.is_dir():
        raise FileNotFoundError(raw_path)

    inventory = []

    for file_path in sorted(raw_path.rglob("*")):

        if not file_path.is_file():
            continue

        if file_path.name.startswith("."):
            continue

        logger.info("Inspecting %s", file_path.name)

        metadata = {
            "file_name": file_path.name,
            "relative_path": file_path.relative_to(
                PROJECT_ROOT
            ).as_posix(),
            "size_bytes": file_path.stat().st_size,
            "size_mb": round(
                file_path.stat().st_size / (1024 ** 2), 2
            ),
            "sha256": calculate_checksum(file_path),
            "inventory_timestamp": datetime.now(
                timezone.utc
            ).isoformat()
        }

        inventory.append(metadata)

    if not inventory:
        raise ValueError("No raw data files found.")

    return inventory


def save_inventory(inventory: list) -> None:
    """Save the inventory as a JSON file."""

    output_path = PROJECT_ROOT / "outputs"
    output_path.mkdir(parents=True, exist_ok=True)

    inventory_path = output_path / "data_inventory.json"

    with inventory_path.open("w", encoding="utf-8") as file:
        json.dump(inventory, file, indent=4)

    logger.info("Inventory saved to %s", inventory_path)


if __name__ == "__main__":

    inventory = generate_inventory()

    save_inventory(inventory)

    print(f"\nTotal files discovered: {len(inventory)}")

    for item in inventory:
        print(
            item["file_name"],
            "|",
            item["size_mb"],
            "MB"
        )