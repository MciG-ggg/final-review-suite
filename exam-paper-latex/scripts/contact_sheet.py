#!/usr/bin/env python3
"""Build one contact sheet that shows every candidate figure at once.

The figure agent must look at every candidate image. Reading them one by one
costs thousands of tool calls when a deck holds a hundred pictures. This
script pitches them into one grid with a label per cell, so a single image
read shows the whole set.

Modes:
  --dir DIR      the image files in a directory
  --pdf FILE     the pages of a PDF, rendered at a low DPI
  --pptx FILE    the pictures embedded in the slides of a PPTX

The output is one PNG. Every cell carries a label: the file name, the page
number or the slide number.

Usage:
    python3 contact_sheet.py --dir build/figures --out build/contact.png
    python3 contact_sheet.py --pdf "第3章.pptx.pdf" --pages 1-20 --out build/contact.png
    python3 contact_sheet.py --pptx "第3章.pptx" --out build/contact.png
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff")


def parse_range(spec: str) -> list[int]:
    """Parse 'N' or 'A-B' into a list of numbers."""
    spec = spec.strip()
    if "-" in spec:
        a, b = spec.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(spec)]


def render_pdf_pages(pdf: Path, pages: list[int], work: Path, dpi: int) -> list[tuple[str, Path]]:
    """Render the PDF pages to PNGs. Returns (label, path) pairs."""
    if shutil_which("pdftoppm") is None:
        sys.exit("error: pdftoppm (poppler) is not on PATH. Install poppler-utils.")
    prefix = work / "page"
    cmd = ["pdftoppm", "-r", str(dpi), "-png", "-f", str(min(pages)), "-l", str(max(pages)), str(pdf), str(prefix)]
    result = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        sys.exit(f"error: pdftoppm failed. The stderr follows.\n{result.stderr}")

    produced = sorted(work.glob("page-*.png"))
    if not produced:
        sys.exit(f"error: pdftoppm produced no PNGs for {pdf}")

    pairs = []
    for path in produced:
        # pdftoppm names the files page-N.png or page-N-M.png for a range.
        stem = path.stem.split("-")[-1]
        try:
            number = int(stem)
        except ValueError:
            number = 0
        pairs.append((f"p.{number}", path))
    return pairs


def extract_pptx_media(pptx: Path, work: Path) -> list[tuple[str, Path]]:
    """Copy every picture embedded in the PPTX. Returns (label, path) pairs."""
    try:
        from pptx import Presentation
    except ImportError:
        sys.exit("error: python-pptx is not installed. Run: pip3 install python-pptx")

    presentation = Presentation(str(pptx))
    pairs = []
    for index, slide in enumerate(presentation.slides, 1):
        for number, shape in enumerate(slide.shapes, 1):
            if shape.shape_type != 13:
                continue
            suffix = shape.image.ext or "png"
            out = work / f"slide{index:03d}_{number:02d}.{suffix}"
            out.write_bytes(shape.image.blob)
            pairs.append((f"slide {index}", out))
    if not pairs:
        sys.exit(f"error: {pptx.name} holds no embedded picture")
    return pairs


def collect_from_dir(directory: Path) -> list[tuple[str, Path]]:
    """Take the image files in a directory. Returns (label, path) pairs."""
    files = sorted(p for p in directory.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
    if not files:
        sys.exit(f"error: no image file in {directory}")
    return [(p.stem, p) for p in files]


def load_font(size: int) -> ImageFont.ImageFont:
    """Return a font that can draw the cell labels."""
    for path in (
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def build_sheet(
    cells: list[tuple[str, Path]],
    out: Path,
    cols: int,
    cell_width: int,
    label_height: int,
) -> None:
    """Pitch the cells into one grid image and save it to out."""
    font = load_font(13)
    columns = max(1, min(cols, len(cells)))
    rows = (len(cells) + columns - 1) // columns

    # The first pass measures the height of every cell at the common width.
    heights = []
    for _, path in cells:
        with Image.open(path) as image:
            ratio = cell_width / image.width
            heights.append(max(1, int(image.height * ratio)))

    row_heights = []
    for row in range(rows):
        chunk = heights[row * columns : (row + 1) * columns]
        row_heights.append(max(chunk) + label_height)

    sheet_width = columns * cell_width
    sheet_height = sum(row_heights)
    sheet = Image.new("RGB", (sheet_width, sheet_height), "#ffffff")
    draw = ImageDraw.Draw(sheet)

    y = 0
    for row in range(rows):
        chunk = cells[row * columns : (row + 1) * columns]
        for column, (label, path) in enumerate(chunk):
            x = column * cell_width
            with Image.open(path) as image:
                thumb = image.convert("RGB").resize((cell_width, heights[row * columns + column]))
                sheet.paste(thumb, (x, y + label_height))
            draw.rectangle((x, y, x + cell_width - 1, y + label_height - 1), fill="#eeeeee")
            draw.text((x + 4, y + 3), label, fill="#111111", font=font)
        y += row_heights[row]

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def shutil_which(name: str) -> str | None:
    """Return the path of a command, or None."""
    import shutil

    return shutil.which(name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--dir", help="directory with the candidate images")
    source.add_argument("--pdf", help="PDF whose pages become the cells")
    source.add_argument("--pptx", help="PPTX whose embedded pictures become the cells")
    parser.add_argument("--pages", help="page range for --pdf, for example 1-20")
    parser.add_argument("--out", required=True, help="the contact sheet PNG to write")
    parser.add_argument("--cols", type=int, default=6, help="columns in the grid (default 6)")
    parser.add_argument("--cell-width", type=int, default=280, help="width of one cell in pixels (default 280)")
    parser.add_argument("--dpi", type=int, default=60, help="DPI for the PDF pages (default 60)")
    args = parser.parse_args()

    out = Path(args.out)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        if args.dir:
            cells = collect_from_dir(Path(args.dir))
        elif args.pdf:
            if not args.pages:
                sys.exit("error: --pdf needs --pages")
            cells = render_pdf_pages(Path(args.pdf), parse_range(args.pages), work, args.dpi)
        else:
            cells = extract_pptx_media(Path(args.pptx), work)

        build_sheet(cells, out, args.cols, args.cell_width, 18)

    print(f"contact sheet: {out} ({len(cells)} cells)")


if __name__ == "__main__":
    main()
