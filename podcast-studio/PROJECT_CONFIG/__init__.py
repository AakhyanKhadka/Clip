"""Configuration loaders for podcast-studio."""

import json
from pathlib import Path
from typing import Dict, Any


CONFIG_DIR = Path(__file__).parent


def load_json_config(filename: str) -> Dict[str, Any]:
    """Load a JSON configuration file."""
    path = CONFIG_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with open(path) as f:
        return json.load(f)


def load_settings() -> Dict[str, Any]:
    """Load global settings."""
    return load_json_config("settings.json")


def load_hosts() -> Dict[str, Any]:
    """Load hosts configuration."""
    return load_json_config("hosts.json")


def load_branding() -> Dict[str, Any]:
    """Load branding configuration."""
    return load_json_config("branding.json")


def load_editing_preferences() -> Dict[str, Any]:
    """Load editing preferences."""
    return load_json_config("editing_preferences.json")


def load_branding() -> Dict[str, Any]:
    """Load branding configuration."""
    return load_json_config("branding.json")