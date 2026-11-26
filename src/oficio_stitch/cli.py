"""Línea de comandos: `oficio-stitch entrada.pdf` y `oficio-stitch calibrate escaneo.pdf`."""

import argparse
import sys
from pathlib import Path

from .calibrate import CalibrationError, calibrate_pdf
from .config import load_config
from .stitch import OddPageCountError, StitchOptions, stitch_pdf


def _stitch_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="oficio-stitch", description="Une pares de escaneos en hojas oficio completas.")
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output", type=Path)
    p.add_argument("--config", type=Path)
    p.add_argument("--blend", action=argparse.BooleanOptionalAction, default=False, help="degradado en la costura")
    p.add_argument("--clean", action=argparse.BooleanOptionalAction, default=True, help="blanquear fondo del papel")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--gray", dest="color_mode", action="store_const", const="gray")
    mode.add_argument("--color", dest="color_mode", action="store_const", const="color")
    p.set_defaults(color_mode="auto")
    p.add_argument("--ignore-last", action="store_true", help="descartar la última página si son impares")
    p.add_argument("--debug", action="store_true", help="guardar imágenes intermedias")
    return p


def _calibrate_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="oficio-stitch calibrate", description="Mide y guarda el desplazamiento del escáner.")
    p.add_argument("input", type=Path)
    p.add_argument("--config", type=Path)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "calibrate":
        return _calibrate(_calibrate_parser().parse_args(argv[1:]))
    return _stitch(_stitch_parser().parse_args(argv))


def _calibrate(args: argparse.Namespace) -> int:
    try:
        new = calibrate_pdf(args.input, load_config(args.config), args.config)
    except CalibrationError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(f"Calibración guardada: offset_x_mm={new.offset_x_mm}, offset_y_mm={new.offset_y_mm}")
    return 0


def _stitch(args: argparse.Namespace) -> int:
    output = args.output or args.input.with_name(f"{args.input.stem}_unido.pdf")
    opts = StitchOptions(blend=args.blend, clean=args.clean, color_mode=args.color_mode, ignore_last=args.ignore_last,
                         debug_dir=output.with_name(f"{output.stem}_debug") if args.debug else None)
    try:
        report = stitch_pdf(args.input, output, load_config(args.config), opts)
    except OddPageCountError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    for s in report.sheets:
        print(f"Hoja {s.index}: {s.status:8} dpi={s.dpi} dx={s.dx:.1f} dy={s.dy:.1f} ángulo={s.angle:.3f}° "
              f"score={s.score:.2f} cc={s.cc:.3f}")
        for w in s.warnings:
            print(f"    ! {w}")

    flagged = [s for s in report.sheets if s.status != "OK"]
    target = output if report.written else "no se generó el PDF (todas las hojas fallaron)"
    print(f"\nResumen: {len(report.sheets)} hojas -> {target}")
    for s in flagged:
        print(f"  Hoja {s.index}: {s.status}")
    if report.shift_hint:
        print(f"  ! {report.shift_hint}")
    return 1 if any(s.status == "ERROR" for s in report.sheets) else 0
