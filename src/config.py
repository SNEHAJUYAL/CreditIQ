from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_config() -> dict:
    """Load the CreditIQ project configuration."""

    config_path = PROJECT_ROOT / "config.yaml"

    if not config_path.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {config_path}"
        )

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError("Invalid project configuration.")

    return config


if __name__ == "__main__":
    config = load_config()

    print("Project:", config["project"]["name"])
    print("Version:", config["project"]["version"])
    print("Environment:", config["project"]["environment"])
    print("Configuration loaded successfully.")