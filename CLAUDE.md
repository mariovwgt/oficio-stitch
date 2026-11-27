# oficio-stitch

CLI that stitches two-pass flatbed scans of oficio sheets into full pages. Design and decisions: `SPEC.md`. User docs: `README.md`.

## Privacy

`tests/fixtures/*.pdf` are real scans of a private document. They stay on this machine: never commit, push, upload or quote their contents. `.gitignore` covers them; confirm with `git status` before every commit.

## Checks

Run `uv run pytest` and `uv run mypy src` before committing; both must pass.

## Conventions

- User-facing text (CLI output, errors, docs, SPEC) is Spanish.
- Tests sit at three seams only: `stitch_pdf`, `calibrate_pdf`, and `cli.main`. Build inputs with `tests/synth.py` (`make_sheet`, `scan_pair`, `write_pdf`), which simulates the scanner from known offsets, so expected values come from the synthetic geometry, not from the code.
- Config stores lengths in mm; convert to px only at the current dpi.

## Gotchas

- dpi comes from image width ÷ glass width, never from PDF/JPEG metadata (HP Smart writes wrong values; the fixture named `150dpi` is really 200 dpi).
- Registration is two-stage: `matchTemplate` coarse pass, then ECC refine. ECC alone does not converge on these scans.
- Every per-sheet failure must degrade to a RESPALDO or ERROR sheet using the reference offset, keeping page count and order.
