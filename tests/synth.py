"""Generador de escaneos sintéticos: corta una hoja conocida en las dos pasadas del escáner."""

import math
import random

import cv2
import numpy as np
import pymupdf

MM_PER_IN = 25.4


def px(mm: float, dpi: int) -> int:
    return round(mm / MM_PER_IN * dpi)


def make_sheet(dpi: int = 300, seed: int = 0, blank: bool = False, color_strokes: bool = False,
               w_mm: float = 216, h_mm: float = 330, paper: int = 238) -> np.ndarray:
    """Hoja BGR con líneas de 'texto' aleatorio sobre papel ligeramente gris."""
    rng = random.Random(seed)
    w, h = px(w_mm, dpi), px(h_mm, dpi)
    img = np.full((h, w, 3), paper, np.uint8)
    if not blank:
        scale = dpi / 300
        step = int(60 * scale)
        y = int(150 * scale)
        while y < h - int(100 * scale):
            x = int(120 * scale)
            while x < w - int(300 * scale):
                word = "".join(rng.choice("abcdefghijklmnopqrstuvwxyzABCDEFGH0123456789") for _ in range(rng.randint(2, 9)))
                cv2.putText(img, word, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 1.2 * scale, (30, 30, 30), max(1, int(2 * scale)), cv2.LINE_AA)
                (tw, _), _ = cv2.getTextSize(word, cv2.FONT_HERSHEY_SIMPLEX, 1.2 * scale, max(1, int(2 * scale)))
                x += tw + int(25 * scale)
            y += step + rng.randint(0, int(20 * scale))
    if color_strokes:
        cv2.ellipse(img, (w // 2, h - px(40, dpi)), (px(25, dpi), px(8, dpi)), 0, 0, 360, (200, 60, 20), max(2, int(4 * dpi / 300)))
    return img


def scan_pair(sheet: np.ndarray, dx: float, dy: float, angle_deg: float = 0.0, dpi: int = 300,
              glass_w_mm: float = 215.4, glass_h_mm: float = 296.7) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve (A, B) como los entrega el escáner: A = parte superior, B = parte inferior girada 180°.

    B, ya rotada de vuelta, cumple B_rot(x) = hoja(M·x + (dx, dy)), con M la rotación de angle_deg.
    """
    gw, gh = px(glass_w_mm, dpi), px(glass_h_mm, dpi)
    white = (255, 255, 255)
    a = cv2.copyMakeBorder(sheet, 0, max(0, gh - sheet.shape[0]), 0, max(0, gw - sheet.shape[1]),
                           cv2.BORDER_CONSTANT, value=white)[:gh, :gw]
    t = math.radians(angle_deg)
    m = np.array([[math.cos(t), -math.sin(t), dx], [math.sin(t), math.cos(t), dy]], np.float64)
    b_rot = cv2.warpAffine(sheet, m, (gw, gh), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                           borderMode=cv2.BORDER_CONSTANT, borderValue=white)
    return a, cv2.rotate(b_rot, cv2.ROTATE_180)


def write_pdf(path, pages: list[np.ndarray], page_w_in: float = 8.486, page_h_in: float = 11.681) -> None:
    """PDF con una imagen JPEG por página (como HP Smart). El tamaño de página no tiene que ser coherente con el dpi."""
    doc = pymupdf.open()
    for img in pages:
        page = doc.new_page(width=page_w_in * 72, height=page_h_in * 72)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
        assert ok
        page.insert_image(page.rect, stream=buf.tobytes())
    doc.save(str(path))


def reference_offset(dpi: int = 300, sheet_h_mm: float = 330, glass_h_mm: float = 296.7,
                     offset_x_mm: float = -1.0, offset_y_mm: float = -3.5) -> tuple[int, int]:
    return px(offset_x_mm, dpi), px(sheet_h_mm, dpi) - px(glass_h_mm, dpi) + px(offset_y_mm, dpi)
