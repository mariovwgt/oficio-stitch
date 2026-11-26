import pymupdf
import pytest

from oficio_stitch.config import Config
from oficio_stitch.stitch import StitchOptions, stitch_pdf

from synth import make_sheet, reference_offset, scan_pair, write_pdf

MM_PT = 72 / 25.4


@pytest.fixture
def cfg():
    return Config()


def build(tmp_path, specs, dpi=300, name="in.pdf"):
    """specs: lista de (hoja, dx, dy, ángulo). Devuelve la ruta del PDF de entrada."""
    pages = []
    for sheet, dx, dy, ang in specs:
        a, b = scan_pair(sheet, dx, dy, ang, dpi=dpi)
        pages += [a, b]
    path = tmp_path / name
    write_pdf(path, pages)
    return path


def test_reference_offset_pair_is_registered_within_2px(tmp_path, cfg):
    dx, dy = reference_offset()
    src = build(tmp_path, [(make_sheet(seed=1), dx, dy, 0.0)])
    out = tmp_path / "out.pdf"

    report = stitch_pdf(src, out, cfg, StitchOptions(clean=False))

    [sheet] = report.sheets
    assert sheet.status == "OK"
    assert abs(sheet.dx - dx) < 2 and abs(sheet.dy - dy) < 2
    doc = pymupdf.open(out)
    assert doc.page_count == 1
    assert doc[0].rect.width == pytest.approx(216 * MM_PT, abs=0.5)
    assert doc[0].rect.height == pytest.approx(330 * MM_PT, abs=0.5)


def page_pixels(path, index=0):
    import cv2
    import numpy as np
    doc = pymupdf.open(path)
    data = doc.extract_image(doc[index].get_images()[0][0])["image"]
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


@pytest.mark.parametrize("ddx,ddy,ang", [(25, -30, 0.0), (-15, 40, 0.15), (10, 10, -0.2)])
def test_perturbed_offset_within_tolerance_is_measured(tmp_path, cfg, ddx, ddy, ang):
    rdx, rdy = reference_offset()
    dx, dy = rdx + ddx, rdy + ddy
    sheet = make_sheet(seed=2)
    src = build(tmp_path, [(sheet, dx, dy, ang)])
    out = tmp_path / "out.pdf"

    [res] = stitch_pdf(src, out, cfg, StitchOptions(clean=False)).sheets

    assert res.status == "OK"
    assert abs(res.dx - dx) < 2 and abs(res.dy - dy) < 2
    assert res.angle == pytest.approx(ang, abs=0.03)
    # La hoja reconstruida coincide con la original en la mitad inferior (contenido que solo aporta B).
    import numpy as np
    got = page_pixels(out).astype(int)
    h = sheet.shape[0]
    rows = slice(h * 3 // 4, h * 3 // 4 + 300)
    cols = slice(300, sheet.shape[1] - 300)
    assert np.abs(got[rows, cols] - sheet[rows, cols].astype(int)).mean() < 6


def test_offset_beyond_tolerance_falls_back_to_reference(tmp_path, cfg):
    rdx, rdy = reference_offset()
    src = build(tmp_path, [(make_sheet(seed=3), rdx, rdy + 120, 0.0)])  # 120 px ≈ 10 mm > 5 mm

    [res] = stitch_pdf(src, tmp_path / "out.pdf", cfg, StitchOptions(clean=False)).sheets

    assert res.status == "RESPALDO"
    assert (res.dx, res.dy, res.angle) == (rdx, rdy, 0.0)
    assert res.warnings


def test_blank_sheet_falls_back_to_reference_with_warning(tmp_path, cfg):
    rdx, rdy = reference_offset()
    src = build(tmp_path, [(make_sheet(blank=True), rdx + 20, rdy, 0.0)])
    out = tmp_path / "out.pdf"

    [res] = stitch_pdf(src, out, cfg, StitchOptions(clean=False)).sheets

    assert res.status == "RESPALDO"
    assert (res.dx, res.dy) == (rdx, rdy)
    assert res.warnings
    assert pymupdf.open(out).page_count == 1


def test_odd_page_count_aborts(tmp_path, cfg):
    from oficio_stitch.stitch import OddPageCountError
    a, b = scan_pair(make_sheet(seed=4), *reference_offset())
    src = tmp_path / "odd.pdf"
    write_pdf(src, [a, b, a])

    with pytest.raises(OddPageCountError):
        stitch_pdf(src, tmp_path / "out.pdf", cfg)


def test_ignore_last_drops_trailing_page(tmp_path, cfg):
    a, b = scan_pair(make_sheet(seed=4), *reference_offset())
    src = tmp_path / "odd.pdf"
    write_pdf(src, [a, b, a])
    out = tmp_path / "out.pdf"

    report = stitch_pdf(src, out, cfg, StitchOptions(ignore_last=True, clean=False))

    assert [s.status for s in report.sheets] == ["OK"]
    assert pymupdf.open(out).page_count == 1


def test_consecutive_fallbacks_suggest_shifted_pairs(tmp_path, cfg):
    rdx, rdy = reference_offset()
    src = build(tmp_path, [
        (make_sheet(seed=5), rdx, rdy, 0.0),
        (make_sheet(blank=True), rdx, rdy, 0.0),
        (make_sheet(blank=True), rdx, rdy, 0.0),
    ])

    report = stitch_pdf(src, tmp_path / "out.pdf", cfg, StitchOptions(clean=False))

    assert [s.status for s in report.sheets] == ["OK", "RESPALDO", "RESPALDO"]
    assert report.shift_hint and "hoja 2" in report.shift_hint
    assert pymupdf.open(tmp_path / "out.pdf").page_count == 3


def test_single_fallback_gives_no_shift_hint(tmp_path, cfg):
    rdx, rdy = reference_offset()
    src = build(tmp_path, [(make_sheet(seed=5), rdx, rdy, 0.0), (make_sheet(blank=True), rdx, rdy, 0.0)])

    report = stitch_pdf(src, tmp_path / "out.pdf", cfg, StitchOptions(clean=False))

    assert report.shift_hint is None


def out_image_info(path, index=0):
    doc = pymupdf.open(path)
    return doc.extract_image(doc[index].get_images()[0][0])


def test_clean_whitens_paper_and_keeps_text(tmp_path, cfg):
    import numpy as np
    src = build(tmp_path, [(make_sheet(seed=6, paper=225), *reference_offset(), 0.0)])
    out = tmp_path / "out.pdf"

    stitch_pdf(src, out, cfg)

    got = page_pixels(out)
    gray = got if got.ndim == 2 else got.mean(axis=2)
    assert np.median(gray) >= 250  # papel blanco
    assert gray.min() <= 40  # el texto sigue oscuro


def test_no_clean_preserves_paper_tone(tmp_path, cfg):
    import numpy as np
    src = build(tmp_path, [(make_sheet(seed=6, paper=225), *reference_offset(), 0.0)])
    out = tmp_path / "out.pdf"

    stitch_pdf(src, out, cfg, StitchOptions(clean=False))

    assert 215 <= np.median(page_pixels(out)) <= 235


@pytest.mark.parametrize("color_strokes,mode,components", [
    (False, "auto", 1), (True, "auto", 3), (True, "gray", 1), (False, "color", 3),
])
def test_color_mode(tmp_path, cfg, color_strokes, mode, components):
    src = build(tmp_path, [(make_sheet(seed=7, color_strokes=color_strokes), *reference_offset(), 0.0)])
    out = tmp_path / "out.pdf"

    stitch_pdf(src, out, cfg, StitchOptions(color_mode=mode))

    assert out_image_info(out)["colorspace"] == components


def test_200dpi_scan_detects_dpi_and_outputs_oficio_page(tmp_path, cfg):
    dx, dy = reference_offset(dpi=200)
    sheet = make_sheet(dpi=200, seed=8)
    a, b = scan_pair(sheet, dx + 8, dy - 12, 0.1, dpi=200)
    src = tmp_path / "in.pdf"
    write_pdf(src, [a, b], page_w_in=11.319, page_h_in=15.583)  # tamaño de página mal declarado, como HP Smart
    out = tmp_path / "out.pdf"

    [res] = stitch_pdf(src, out, cfg, StitchOptions(clean=False)).sheets

    assert res.dpi == 200 and res.status == "OK"
    assert abs(res.dx - (dx + 8)) < 2 and abs(res.dy - (dy - 12)) < 2
    page = pymupdf.open(out)[0]
    assert page.rect.width == pytest.approx(216 * MM_PT, abs=0.5)
    assert page.rect.height == pytest.approx(330 * MM_PT, abs=0.5)
    info = out_image_info(out)
    assert (info["width"], info["height"]) == (1701, 2598)


def test_page_rotation_flag_is_honored(tmp_path, cfg):
    import cv2
    rdx, rdy = reference_offset()
    a, b = scan_pair(make_sheet(seed=9), rdx, rdy)
    src = tmp_path / "rot.pdf"
    write_pdf(src, [a, cv2.rotate(b, cv2.ROTATE_180)])  # imagen B "derecha" + /Rotate=180 => se ve como la escaneó HP
    doc = pymupdf.open(src)
    doc[1].set_rotation(180)
    rotated = tmp_path / "rot2.pdf"
    doc.save(rotated)

    [res] = stitch_pdf(rotated, tmp_path / "out.pdf", cfg, StitchOptions(clean=False)).sheets

    assert res.status == "OK"
