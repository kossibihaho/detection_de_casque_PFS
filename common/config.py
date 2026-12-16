# Chargement de config/config.yaml
from pathlib import Path

import yaml


def load_config(path="config/config.yaml"):
    """Lit le fichier de configuration YAML et le renvoie sous forme de dictionnaire."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} introuvable : copier config/config.example.yaml en {path} et le compléter"
        )
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)
