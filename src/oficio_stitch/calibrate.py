"""Calibración: mide el desplazamiento típico del escáner en pares reales y lo guarda en mm."""

import statistics
from dataclasses import replace
from pathlib import Path

import cv2
import pymupdf

from .config import Config, save_config
from .stitch import MM_PER_IN, _decompose, _deduce_dpi, _page_image, _px, _reference, _register


class CalibrationError(RuntimeError):
    pass


def calibrate_pdf(input_path: Path, cfg: Config, config_path: Path | None = None) -> Config:
    """Mediana de los offsets medidos en todos los pares válidos; persiste y devuelve el config nuevo."""
    doc = pymupdf.open(str(input_path))
    xs: list[float] = []
    ys: list[float] = []
    for i in range(0, doc.page_count - 1, 2):
        try:
            a = _page_image(doc, doc[i], cfg)
            b = cv2.rotate(_page_image(doc, doc[i + 1], cfg), cv2.ROTATE_180)
            dpi, _ = _deduce_dpi(a.shape[1], cfg)
            ref = _reference(b.shape[0], cfg, dpi)
            warp, score, cc = _register(a, b, ref, cfg, dpi, search_mm=3 * cfg.tolerance_mm)
        except Exception:  # un par ilegible no invalida la calibración
            continue
        dx, dy, angle = _decompose(warp)
        if score < cfg.min_match_score or cc < cfg.min_ecc_cc or abs(angle) > cfg.max_angle_deg:
            continue
        xs.append(dx / dpi * MM_PER_IN)
        geometric_dy = _px(cfg.sheet_h_mm, dpi) - b.shape[0]
        ys.append((dy - geometric_dy) / dpi * MM_PER_IN)
    if not xs:
        raise CalibrationError("ningún par permitió medir el desplazamiento (¿hojas sin contenido?)")
    new = replace(cfg, offset_x_mm=round(statistics.median(xs), 2), offset_y_mm=round(statistics.median(ys), 2))
    save_config(new, config_path)
    return new

