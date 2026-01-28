import json
import tomli
import tomli_w
import yaml
from pathlib import Path

def load_json(file: Path):
    with open(file, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(data, file: Path):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_toml(file: Path):
    with open(file, "rb") as f:
        return tomli.load(f)

def save_toml(data, file: Path):
    with open(file, "wb") as f:
        tomli_w.dump(data, f)

def load_yaml(file: Path):
    with open(file, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def save_yaml(data, file: Path):
    with open(file, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, indent=2, allow_unicode=True)

def convert_config(infile: Path, outfile: Path):
    """Конвертує конфігураційний файл між форматами JSON, TOML, YAML."""
    ext_in = infile.suffix.lower()
    ext_out = outfile.suffix.lower()

    loaders = {".json": load_json, ".toml": load_toml, ".yaml": load_yaml, ".yml": load_yaml}
    savers = {".json": save_json, ".toml": save_toml, ".yaml": save_yaml, ".yml": save_yaml}

    if ext_in not in loaders or ext_out not in savers:
        raise ValueError(f"Unsupported format: {ext_in} -> {ext_out}")

    data = loaders[ext_in](infile)
    savers[ext_out](data, outfile)
