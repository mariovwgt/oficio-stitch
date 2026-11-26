"""Unión de pares de escaneos (parte superior + parte inferior girada 180°) en hojas oficio completas."""

import math
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import pymupdf

from .config import Config

MM_PER_IN = 25.4


@dataclass
class StitchOptions:
    blend: bool = False
    clean: bool = True
    color_mode: str = "auto"  # auto | gray | color
    ignore_last: bool = False
    debug_dir: Path | None = None


@dataclass
class SheetResult:
    index: int  # 1-based
    status: str = "OK"  # OK | RESPALDO | ERROR
    dpi: int = 0
    dx: float = 0.0
    dy: float = 0.0
    angle: float = 0.0
    score: float = 0.0
    cc: float = 0.0
    warnings: list[str] = field(default_factory=list)


@dataclass
class Report:
    sheets: list[SheetResult] = field(default_factory=list)
    shift_hint: str | None = None
    written: bool = False


class OddPageCountError(ValueError):
    pass


def _px(mm: float, dpi: int) -> int:
    return round(mm / MM_PER_IN * dpi)


_ROTATIONS = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


def _page_image(doc: pymupdf.Document, page: pymupdf.Page, cfg: Config) -> np.ndarray:
    """Imagen BGR de la página tal como se ve: la incrustada a resolución nativa si es única;
    si no, rasterizada con el ancho del cristal a 300 dpi (el tamaño de página declarado no es fiable)."""
    images = page.get_images(full=True)
    if len(images) == 1:
        data = doc.extract_image(images[0][0])["image"]
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            rot = _ROTATIONS.get(page.rotation % 360)
            return cv2.rotate(img, rot) if rot is not None else img
    zoom = _px(cfg.glass_w_mm, 300) / page.rect.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB)
    rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _deduce_dpi(width_px: int, cfg: Config) -> tuple[int, str | None]:
    raw = width_px / (cfg.glass_w_mm / MM_PER_IN)
    dpi = min(cfg.standard_dpis, key=lambda d: abs(d - raw))
    if abs(raw - dpi) / dpi > 0.03:
        return dpi, f"dpi deducido {raw:.0f} no coincide con un valor estándar; se usa {dpi}"
    return dpi, None


def _register(a: np.ndarray, b: np.ndarray, ref: tuple[float, float], cfg: Config, dpi: int,
              search_mm: float) -> tuple[np.ndarray, float, float]:
    """Estima la transformación euclidiana de B (ya rotada) respecto a A.

    Devuelve (warp 2x3 que lleva coords de A a coords de B, score grueso, cc de ECC).
    """
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
    h, w = ga.shape
    rdx, rdy = ref

    # Paso grueso: franja central del traslape de B buscada en A, a escala 1/4.
    s = 0.25
    sa = cv2.resize(ga, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    sb = cv2.resize(gb, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    overlap = h - rdy
    strip_h = int(overlap * s / 3)
    ty0 = int((overlap * s - strip_h) / 2)
    tx0, tx1 = int(w * s / 8), int(w * s * 7 / 8)
    tmpl = sb[ty0:ty0 + strip_h, tx0:tx1]
    if tmpl.std() < 3:
        raise ValueError("traslape sin contenido suficiente")
    r = int(_px(search_mm, dpi) * s) + 2
    cy, cx = int(round((rdy * s))) + ty0, int(round(rdx * s)) + tx0
    y0, x0 = max(cy - r, 0), max(cx - r, 0)
    region = sa[y0:min(cy + r + strip_h, sa.shape[0]), x0:min(cx + r + tmpl.shape[1], sa.shape[1])]
    res = cv2.matchTemplate(region, tmpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    cdx = (x0 + loc[0] - tx0) / s
    cdy = (y0 + loc[1] - ty0) / s

    # Paso fino: ECC euclidiana a escala 1/2 sobre imágenes invertidas y suavizadas.
    s2 = 0.5
    fa = cv2.GaussianBlur(255 - cv2.resize(ga, None, fx=s2, fy=s2, interpolation=cv2.INTER_AREA), (0, 0), 1.5).astype(np.float32)
    fb = cv2.GaussianBlur(255 - cv2.resize(gb, None, fx=s2, fy=s2, interpolation=cv2.INTER_AREA), (0, 0), 1.5).astype(np.float32)
    mask = np.zeros(fa.shape, np.uint8)
    mask[max(int(cdy * s2), 0):, :] = 255
    init = np.array([[1, 0, -cdx * s2], [0, 1, -cdy * s2]], np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5)
    cc, found = cv2.findTransformECC(fa, fb, init, cv2.MOTION_EUCLIDEAN, criteria, mask, 1)
    warp = np.asarray(found, np.float64)
    warp[:, 2] /= s2
    return warp, float(score), float(cc)


def _decompose(warp: np.ndarray) -> tuple[float, float, float]:
    """(dx, dy, ángulo°) de B en coordenadas de A a partir del warp A→B."""
    rot = warp[:, :2]
    d = -rot.T @ warp[:, 2]
    return float(d[0]), float(d[1]), -math.degrees(math.atan2(rot[1, 0], rot[0, 0]))


def _reference(b_height: int, cfg: Config, dpi: int) -> tuple[int, int]:
    return _px(cfg.offset_x_mm, dpi), _px(cfg.sheet_h_mm, dpi) - b_height + _px(cfg.offset_y_mm, dpi)


def _translation_warp(dx: float, dy: float) -> np.ndarray:
    """Warp A→B para B colocada en (dx, dy) sin rotación."""
    return np.array([[1.0, 0.0, -dx], [0.0, 1.0, -dy]])


def _fuse(a: np.ndarray, b: np.ndarray, warp: np.ndarray, dy: float, size: tuple[int, int],
          cfg: Config, dpi: int, blend: bool) -> np.ndarray:
    cw, ch = size
    white = (255, 255, 255)
    canvas_a = np.full((ch, cw, 3), 255, np.uint8)
    hh, ww = min(a.shape[0], ch), min(a.shape[1], cw)
    canvas_a[:hh, :ww] = a[:hh, :ww]
    canvas_b = cv2.warpAffine(b, warp, (cw, ch), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=white)

    # Costura: fila con menos tinta dentro de una banda centrada en el traslape.
    top, bottom = max(int(dy), 0), min(a.shape[0], ch)
    center = (top + bottom) // 2
    half = _px(cfg.seam_band_mm, dpi) // 2
    lo, hi = max(center - half, top), min(center + half, bottom - 1)
    ink = (255 - cv2.cvtColor(canvas_a[lo:hi], cv2.COLOR_BGR2GRAY)).sum(axis=1)
    seam = lo + int(np.argmin(ink)) if hi > lo else center

    out = canvas_b.copy()
    if blend:
        bw = _px(cfg.blend_mm, dpi) // 2
        rows = np.arange(ch, dtype=np.float32)
        wa = np.clip((seam + bw - rows) / max(2 * bw, 1), 0, 1)[:, None, None]
        out = (canvas_a * wa + canvas_b * (1 - wa)).astype(np.uint8)
    else:
        out[:seam] = canvas_a[:seam]
    return out


def _stitch_sheet(a: np.ndarray, b_raw: np.ndarray, res: SheetResult, cfg: Config,
                  opts: StitchOptions) -> np.ndarray:
    dpi, warn = _deduce_dpi(a.shape[1], cfg)
    res.dpi = dpi
    if warn:
        res.warnings.append(warn)
    if a.shape != b_raw.shape:
        res.warnings.append(f"las páginas del par tienen tamaños distintos: {a.shape[1]}x{a.shape[0]} vs {b_raw.shape[1]}x{b_raw.shape[0]}")
    b = cv2.rotate(b_raw, cv2.ROTATE_180)
    size = (_px(cfg.sheet_w_mm, dpi), _px(cfg.sheet_h_mm, dpi))
    ref = _reference(b.shape[0], cfg, dpi)

    problem = None
    try:
        warp, res.score, res.cc = _register(a, b, ref, cfg, dpi, cfg.tolerance_mm)
        dx, dy, angle = _decompose(warp)
        correction_mm = math.hypot(dx - ref[0], dy - ref[1]) / dpi * MM_PER_IN
        if res.score < cfg.min_match_score:
            problem = f"score de coincidencia bajo ({res.score:.2f})"
        elif res.cc < cfg.min_ecc_cc:
            problem = f"correlación ECC baja ({res.cc:.3f})"
        elif abs(angle) > cfg.max_angle_deg:
            problem = f"ángulo fuera de rango ({angle:.2f}°)"
        elif correction_mm > cfg.tolerance_mm:
            problem = f"corrección fuera de tolerancia ({correction_mm:.1f} mm)"
    except (cv2.error, ValueError) as e:
        problem = f"registro falló: {(str(e).strip().splitlines() or [repr(e)])[-1]}"
    except Exception as e:  # fallo inesperado: se une con la referencia pero la hoja queda en ERROR
        res.status = "ERROR"
        problem = f"error inesperado en el registro: {e!r}"

    if problem:
        res.status = "ERROR" if res.status == "ERROR" else "RESPALDO"
        res.warnings.append(f"{problem}; se usa el desplazamiento de referencia")
        res.dx, res.dy, res.angle = ref[0], ref[1], 0.0
        warp = _translation_warp(ref[0], ref[1])
    else:
        res.dx, res.dy, res.angle = dx, dy, angle
    fused = _fuse(a, b, warp, res.dy, size, cfg, dpi, opts.blend)
    if opts.debug_dir:
        _save_debug(Path(opts.debug_dir), res.index, a, b, warp, res.dy, fused)
    return fused


def _save_debug(folder: Path, n: int, a: np.ndarray, b: np.ndarray, warp: np.ndarray, dy: float,
                fused: np.ndarray) -> None:
    """Imágenes intermedias y vista del traslape: A en rojo, B en cian; donde coinciden se ve gris."""
    folder.mkdir(parents=True, exist_ok=True)
    h, w = a.shape[:2]
    gb = cv2.warpAffine(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), warp, (w, h),
                        flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=255)
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
    top = max(int(dy), 0)
    view = cv2.merge([gb[top:], gb[top:], ga[top:]])
    for name, img in (("A", a), ("B", b), ("traslape", view), ("unida", fused)):
        cv2.imwrite(str(folder / f"hoja{n}_{name}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 85])


def _clean(img: np.ndarray, dpi: int) -> np.ndarray:
    """Normalización de fondo (papel → blanco, sin sombras) y niveles. No binariza: conserva firmas y sellos."""
    s = 0.25
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    k = max(3, int(dpi * s / 8) | 1)  # ~1/8 in: más ancho que un trazo de texto
    bg = cv2.morphologyEx(small, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    bg = cv2.GaussianBlur(bg, (0, 0), k / 2)
    bg = cv2.resize(bg, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    norm = img.astype(np.float32) * (255.0 / np.maximum(bg, 1))[:, :, None]
    black, white = 60.0, 245.0
    return np.clip((norm - black) * 255.0 / (white - black), 0, 255).astype(np.uint8)


def _is_color(img: np.ndarray, cfg: Config) -> bool:
    small = cv2.resize(img, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA).astype(np.int16)
    chroma = small.max(axis=2) - small.min(axis=2)
    return float((chroma > cfg.color_chroma).mean()) > cfg.color_fraction


def _write_page(out: pymupdf.Document, img: np.ndarray, cfg: Config) -> None:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, cfg.jpeg_quality])
    if not ok:
        raise RuntimeError("no se pudo codificar la hoja como JPEG")
    page = out.new_page(width=cfg.sheet_w_mm / MM_PER_IN * 72, height=cfg.sheet_h_mm / MM_PER_IN * 72)
    page.insert_image(page.rect, stream=buf.tobytes())


def stitch_pdf(input_path: Path, output_path: Path, cfg: Config, opts: StitchOptions | None = None) -> Report:
    opts = opts or StitchOptions()
    doc = pymupdf.open(str(input_path))
    if doc.page_count % 2 and not opts.ignore_last:
        raise OddPageCountError(f"el PDF tiene {doc.page_count} páginas (número impar); use --ignore-last para descartar la última")
    out = pymupdf.open()
    report = Report()
    for i in range(0, doc.page_count - 1, 2):
        res = SheetResult(index=i // 2 + 1)
        report.sheets.append(res)
        try:
            a = _page_image(doc, doc[i], cfg)
            b = _page_image(doc, doc[i + 1], cfg)
            img = _stitch_sheet(a, b, res, cfg, opts)
            if opts.clean:
                img = _clean(img, res.dpi)
            if opts.color_mode == "gray" or (opts.color_mode == "auto" and not _is_color(img, cfg)):
                img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            _write_page(out, img, cfg)
        except Exception as e:  # una hoja rota no detiene el resto
            res.status = "ERROR"
            res.warnings.append(f"hoja omitida: {e}")
    doc.close()  # permite que la salida sea la misma ruta que la entrada
    report.written = out.page_count > 0  # PyMuPDF no guarda documentos vacíos
    if report.written:
        out.save(str(output_path))
    report.shift_hint = _shift_hint(report.sheets)
    return report


def _shift_hint(sheets: list[SheetResult]) -> str | None:
    for s, nxt in zip(sheets, sheets[1:]):
        if s.status != "OK" and nxt.status != "OK":
            return f"varias hojas consecutivas sin registro desde la hoja {s.index}: posible desfase de pares (pasada faltante o repetida)"
    return None
