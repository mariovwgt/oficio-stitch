import json

import pymupdf

from oficio_stitch.cli import main

from synth import make_sheet, reference_offset, scan_pair, write_pdf


def two_sheet_pdf(tmp_path, extra_page=False):
    pages = []
    for seed in (1, 2):
        pages += scan_pair(make_sheet(seed=seed), *reference_offset())
    if extra_page:
        pages.append(pages[0])
    path = tmp_path / "acta.pdf"
    write_pdf(path, pages)
    return path


def test_default_output_name_and_console_report(tmp_path, capsys):
    src = two_sheet_pdf(tmp_path)

    code = main([str(src), "--config", str(tmp_path / "c.json")])

    assert code == 0
    out = tmp_path / "acta_unido.pdf"
    assert pymupdf.open(out).page_count == 2
    text = capsys.readouterr().out
    assert "Hoja 1" in text and "Hoja 2" in text and "dy=" in text


def test_odd_pages_abort_unless_ignore_last(tmp_path, capsys):
    src = two_sheet_pdf(tmp_path, extra_page=True)
    cfg = ["--config", str(tmp_path / "c.json")]

    assert main([str(src), *cfg]) == 2
    assert "impar" in capsys.readouterr().err
    assert main([str(src), "-o", str(tmp_path / "x.pdf"), "--ignore-last", *cfg]) == 0
    assert pymupdf.open(tmp_path / "x.pdf").page_count == 2


def test_fallback_sheets_listed_in_summary(tmp_path, capsys):
    rdx, rdy = reference_offset()
    pages = [*scan_pair(make_sheet(seed=1), rdx, rdy), *scan_pair(make_sheet(blank=True), rdx, rdy)]
    src = tmp_path / "in.pdf"
    write_pdf(src, pages)

    code = main([str(src), "--config", str(tmp_path / "c.json")])

    assert code == 0
    summary = capsys.readouterr().out.split("Resumen")[-1]
    assert "Hoja 2: RESPALDO" in summary


def test_debug_writes_intermediate_images(tmp_path):
    src = two_sheet_pdf(tmp_path)

    main([str(src), "--debug", "--config", str(tmp_path / "c.json")])

    debug = tmp_path / "acta_unido_debug"
    names = {p.name for p in debug.iterdir()}
    assert {"hoja1_traslape.jpg", "hoja2_traslape.jpg"} <= names


def test_calibrate_command_writes_config(tmp_path):
    src = two_sheet_pdf(tmp_path)
    cfg_path = tmp_path / "c.json"

    assert main(["calibrate", str(src), "--config", str(cfg_path)]) == 0

    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    assert abs(data["offset_x_mm"] - (-1.0)) < 0.2 and abs(data["offset_y_mm"] - (-3.5)) < 0.2
