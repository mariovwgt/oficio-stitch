"""Escaneos reales del HP Laser MFP 135w (fuera de git). Se saltan si no están."""

import time
from pathlib import Path

import pymupdf
import pytest

from oficio_stitch.config import Config
from oficio_stitch.stitch import StitchOptions, stitch_pdf

from synth import make_sheet, reference_offset, scan_pair, write_pdf

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("name,dpi,dy_range", [
    ("oficio_test_300dpi.pdf", 300, (345, 362)),
    ("oficio_test_150dpi.pdf", 200, (223, 238)),  # el archivo "150dpi" es en realidad de 200 dpi
])
def test_real_scans(tmp_path, name, dpi, dy_range):
    src = FIXTURES / name
    if not src.exists():
        pytest.skip(f"falta fixture {name}")
    out = tmp_path / "out.pdf"

    report = stitch_pdf(src, out, Config(), StitchOptions())

    assert [s.status for s in report.sheets] == ["OK", "OK"]
    for s in report.sheets:
        assert s.dpi == dpi
        assert dy_range[0] <= s.dy <= dy_range[1]
        assert abs(s.angle) < 0.3
    assert pymupdf.open(out).page_count == 2


@pytest.mark.slow
def test_twelve_pages_under_30_seconds(tmp_path):
    rdx, rdy = reference_offset()
    pages = []
    for seed in range(6):
        pages += scan_pair(make_sheet(seed=seed), rdx + seed, rdy - seed, 0.05)
    src = tmp_path / "doce.pdf"
    write_pdf(src, pages)

    t = time.perf_counter()
    report = stitch_pdf(src, tmp_path / "out.pdf", Config(), StitchOptions())
    elapsed = time.perf_counter() - t

    assert len(report.sheets) == 6 and all(s.status == "OK" for s in report.sheets)
    assert elapsed < 30, f"{elapsed:.1f}s"
