import pytest

from oficio_stitch.calibrate import CalibrationError, calibrate_pdf
from oficio_stitch.config import Config, load_config

from synth import make_sheet, px, scan_pair, write_pdf


def scans_with_offsets(tmp_path, ox_mm, oy_mm, dpi=300, n=3, blank=False):
    pages = []
    for seed in range(n):
        dx = px(ox_mm, dpi)
        dy = px(330, dpi) - px(296.7, dpi) + px(oy_mm, dpi)
        a, b = scan_pair(make_sheet(dpi=dpi, seed=seed, blank=blank), dx, dy, 0.05 * seed, dpi=dpi)
        pages += [a, b]
    path = tmp_path / "cal.pdf"
    write_pdf(path, pages)
    return path


def test_calibrate_recovers_offsets_and_persists_them(tmp_path):
    cfg_path = tmp_path / "config.json"
    src = scans_with_offsets(tmp_path, ox_mm=0.5, oy_mm=4.0)  # 7.5 mm lejos del valor por defecto

    new = calibrate_pdf(src, Config(), cfg_path)

    assert new.offset_x_mm == pytest.approx(0.5, abs=0.2)
    assert new.offset_y_mm == pytest.approx(4.0, abs=0.2)
    saved = load_config(cfg_path)
    assert (saved.offset_x_mm, saved.offset_y_mm) == (new.offset_x_mm, new.offset_y_mm)


def test_calibrate_at_200dpi_stores_mm(tmp_path):
    src = scans_with_offsets(tmp_path, ox_mm=-1.5, oy_mm=-2.0, dpi=200, n=2)

    new = calibrate_pdf(src, Config(), tmp_path / "config.json")

    assert new.offset_x_mm == pytest.approx(-1.5, abs=0.3)
    assert new.offset_y_mm == pytest.approx(-2.0, abs=0.3)


def test_calibrate_without_usable_pairs_fails_and_keeps_config(tmp_path):
    cfg_path = tmp_path / "config.json"
    src = scans_with_offsets(tmp_path, 0, 0, n=1, blank=True)

    with pytest.raises(CalibrationError):
        calibrate_pdf(src, Config(), cfg_path)
    assert not cfg_path.exists()
