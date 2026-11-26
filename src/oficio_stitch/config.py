"""Configuración persistente. Todas las medidas en mm; se convierten a px con el dpi deducido."""

import json
import os
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Config:
    sheet_w_mm: float = 216.0
    sheet_h_mm: float = 330.0
    glass_w_mm: float = 215.4
    offset_x_mm: float = -1.0
    offset_y_mm: float = -3.5
    tolerance_mm: float = 5.0
    max_angle_deg: float = 1.0
    min_match_score: float = 0.5
    min_ecc_cc: float = 0.9
    seam_band_mm: float = 20.0
    blend_mm: float = 12.0
    jpeg_quality: int = 90
    color_chroma: int = 40
    color_fraction: float = 0.0005
    standard_dpis: tuple[int, ...] = (150, 200, 300, 600)


def default_config_path() -> Path:
    return Path(os.environ.get("APPDATA", Path.home())) / "oficio-stitch" / "config.json"


def load_config(path: Path | None = None) -> Config:
    """Lee el config; si no existe lo crea con los valores por defecto. Claves desconocidas se ignoran."""
    path = Path(path) if path else default_config_path()
    if not path.exists():
        save_config(Config(), path)
        return Config()
    data = json.loads(path.read_text(encoding="utf-8"))
    known = {f.name for f in fields(Config)}
    values: dict[str, Any] = {k: (tuple(v) if k == "standard_dpis" else v) for k, v in data.items() if k in known}
    return replace(Config(), **values)


def save_config(cfg: Config, path: Path | None = None) -> None:
    path = Path(path) if path else default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
