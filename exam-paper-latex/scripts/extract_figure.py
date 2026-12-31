#!/usr/bin/env python3
"""Extract or fetch a figure for a blog-native note or an exam paper.

Supports four source modes (auto-detected by arg shape, or explicit --mode):

  - pdf-page:    render a single page of a PDF to PNG (full page or cropped bbox)
  - pptx-slide:  convert PPTX to PDF, then render the requested slide to PNG
                 (LibreOffice headless)
  - pptx-media:  take the pictures embedded in one slide of a PPTX, without
                 LibreOffice
  - local:       copy an existing image file to the output path
  - url:         download an image from a URL (http/https) to the output path

Both review-notes-pdf and exam-paper-latex reference this script. Keep its
interface stable: changing the CLI here forces edits in two SKILL.md files.

The script writes one PNG to --out. If --out names a directory, the script
derives the file name from the source.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image


SUPPORTED_IMG_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tiff"}


def have(name: str) -> bool:
    return shutil.which(name) is not None


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def parse_bbox(spec: str) -> tuple[int, int, int, int]:
    """Parse 'x,y,w,h' in pixels (post-render)."""
    parts = [int(p.strip()) for p in spec.split(",")]
    if len(parts) != 4 or any(v < 0 for v in parts):
        raise ValueError(f"--bbox expects 'x,y,w,h' with non-negative ints, got {spec!r}")
    return parts[0], parts[1], parts[2], parts[3]


def parse_page(spec: str) -> tuple[int | None, int | None]:
    """Parse 'N' or 'A-B' into (first, last) page numbers."""
    spec = spec.strip()
    if "-" in spec:
        a, b = spec.split("-", 1)
        return int(a), int(b)
    n = int(spec)
    return n, n


def render_pdf_pages(pdf: Path, first: int, last: int, dpi: int, out_dir: Path) -> list[Path]:
    """Render PDF pages [first, last] to PNGs in out_dir. Returns sorted PNG paths."""
    if not have("pdftoppm"):
        sys.exit("error: pdftoppm (poppler) is not on PATH. Install poppler-utils.")
    prefix = out_dir / "page"
    cmd = ["pdftoppm", "-r", str(dpi), "-png", "-f", str(first), "-l", str(last), str(pdf), str(prefix)]
    p = run(cmd)
    if p.returncode != 0:
        sys.exit(f"error: pdftoppm failed. The stderr follows.\n{p.stderr}")
    pngs = sorted(out_dir.glob("page-*.png"))
    if not pngs:
        sys.exit(f"error: pdftoppm produced no PNGs in {out_dir}")
    return pngs


def soffice_works() -> bool:
    """Tell whether the soffice command really runs.

    A Homebrew cask can leave a symlink on PATH that points to an app that is
    not installed. `which` finds that symlink, but running the command fails.
    The old check only asked `which`, so the error said "soffice failed to
    convert" and hid the real cause.
    """
    if shutil.which("soffice") is None:
        return False
    return run(["soffice", "--version"]).returncode == 0


def pptx_to_pdf(pptx: Path, work: Path) -> Path:
    if not soffice_works():
        sys.exit(
            "error: LibreOffice is not usable on this machine.\n"
            "The soffice command on PATH does not run. A Homebrew cask can leave a\n"
            "symlink that points to an app that is not installed.\n"
            "Install LibreOffice, or use --mode pptx-media to take the pictures\n"
            "embedded in the slide without rendering the slide."
        )
    out_pdf = work / (pptx.stem + ".pdf")
    cmd = ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(work), str(pptx)]
    p = run(cmd)
    if p.returncode != 0 or not out_pdf.exists():
        sys.exit(f"error: soffice failed to convert {pptx}. The stderr follows.\n{p.stderr}")
    return out_pdf


def crop_png(src: Path, bbox: tuple[int, int, int, int], dst: Path) -> None:
    """Crop src PNG to bbox (x, y, w, h in pixels) and save as dst."""
    with Image.open(src) as im:
        x, y, w, h = bbox
        if x + w > im.width or y + h > im.height:
            sys.exit(
                f"error: bbox {bbox} exceeds image size {im.width}x{im.height} of {src.name}"
            )
        cropped = im.crop((x, y, x + w, y + h))
        cropped.save(dst)


def fetch_url(url: str, out: Path) -> None:
    """Download a URL to out. Streams to disk for memory safety on big images."""
    req = urllib.request.Request(url, headers={"User-Agent": "extract_figure/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        with out.open("wb") as fh:
            shutil.copyfileobj(resp, fh)


def resolve_out(out_arg: Path, source: Path, page: int | None, suffix: str = "png") -> Path:
    """Derive a file name when out_arg is a directory. Otherwise use it as-is."""
    if out_arg.exists() and out_arg.is_dir():
        suffix = out_arg.suffix.lstrip(".") or suffix
        stem = source.stem.replace(" ", "_")
        page_part = f"_p{page}" if page is not None else ""
        return out_arg / f"{stem}{page_part}.{suffix}"
    if out_arg.suffix == "":
        out_arg = out_arg.with_suffix("." + suffix)
    out_arg.parent.mkdir(parents=True, exist_ok=True)
    return out_arg


def mode_pdf(args: argparse.Namespace) -> Path:
    pdf = Path(args.source).resolve()
    if not pdf.exists():
        sys.exit(f"error: pdf not found: {pdf}")
    first, last = parse_page(args.page)
    out = resolve_out(Path(args.out), pdf, first)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        pngs = render_pdf_pages(pdf, first, last, args.dpi, td_p)
        if args.bbox:
            bbox = parse_bbox(args.bbox)
            crop_png(pngs[0], bbox, out)
        elif last is not None and first == last and len(pngs) == 1:
            shutil.copyfile(pngs[0], out)
        else:
            # multi-page range -> combine vertically
            imgs = [Image.open(p) for p in pngs]
            max_w = max(im.width for im in imgs)
            total_h = sum(im.height for im in imgs)
            combined = Image.new("RGB", (max_w, total_h), "white")
            y = 0
            for im in imgs:
                combined.paste(im, (0, y))
                y += im.height
            combined.save(out)
    return out


def mode_pptx(args: argparse.Namespace) -> Path:
    pptx = Path(args.source).resolve()
    if not pptx.exists():
        sys.exit(f"error: pptx not found: {pptx}")
    slide, _ = parse_page(args.page)
    if slide is None:
        sys.exit("error: --page is required for pptx mode")
    out = resolve_out(Path(args.out), pptx, slide)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        pdf = pptx_to_pdf(pptx, td_p)
        pngs = render_pdf_pages(pdf, slide, slide, args.dpi, td_p)
        if args.bbox:
            bbox = parse_bbox(args.bbox)
            crop_png(pngs[0], bbox, out)
        else:
            shutil.copyfile(pngs[0], out)
    return out


def mode_pptx_media(args: argparse.Namespace) -> Path:
    """Take the pictures embedded in one slide. Needs no LibreOffice.

    A slide that holds a diagram holds it as a picture. Taking that picture
    gives the figure without the slide frame, and it works on a machine where
    LibreOffice is missing.
    """
    pptx = Path(args.source).resolve()
    if not pptx.exists():
        sys.exit(f"error: pptx not found: {pptx}")
    slide_number, _ = parse_page(args.page)
    if slide_number is None:
        sys.exit("error: --page is required for pptx-media mode")
    try:
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
    except ImportError:
        sys.exit("error: python-pptx is not installed. Run: pip3 install python-pptx")

    presentation = Presentation(str(pptx))
    if slide_number < 1 or slide_number > len(presentation.slides):
        sys.exit(f"error: slide {slide_number} is out of range, the deck has {len(presentation.slides)} slides")
    slide = presentation.slides[slide_number - 1]
    pictures = [shape for shape in slide.shapes if shape.shape_type == MSO_SHAPE_TYPE.PICTURE]
    if not pictures:
        sys.exit(f"error: slide {slide_number} holds no picture")

    out = Path(args.out)
    written: list[Path] = []
    for index, shape in enumerate(pictures, 1):
        suffix = shape.image.ext or "png"
        if len(pictures) == 1:
            target = resolve_out(out, pptx, slide_number, suffix=suffix)
        else:
            out.mkdir(parents=True, exist_ok=True)
            stem = pptx.stem.replace(" ", "_")
            target = out / f"{stem}_p{slide_number}_{index}.{suffix}"
        target.write_bytes(shape.image.blob)
        written.append(target)
    return written[0]


def mode_local(args: argparse.Namespace) -> Path:
    src = Path(args.source).resolve()
    if not src.exists():
        sys.exit(f"error: local file not found: {src}")
    if src.suffix.lower() not in SUPPORTED_IMG_EXT:
        sys.exit(f"error: unsupported local image extension: {src.suffix}")
    out = resolve_out(Path(args.out), src, None, suffix=src.suffix.lstrip("."))
    shutil.copyfile(src, out)
    return out


def mode_url(args: argparse.Namespace) -> Path:
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fetch_url(args.source, out)
    return out


def detect_mode(args: argparse.Namespace) -> str:
    if args.mode:
        return args.mode
    src = args.source
    if src.startswith(("http://", "https://")):
        return "url"
    p = Path(src)
    if not p.exists():
        sys.exit(f"error: source not found and not a URL: {src}")
    suf = p.suffix.lower()
    if suf == ".pdf":
        return "pdf-page"
    if suf in {".ppt", ".pptx"}:
        return "pptx-slide"
    if suf in SUPPORTED_IMG_EXT:
        return "local"
    sys.exit(f"error: cannot infer mode from source {src}. Pass --mode explicitly.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True, help="PDF/PPTX path, local image path, or http(s) URL")
    ap.add_argument("--page", help="page (PDF) or slide (PPTX) number, or range like 3-5")
    ap.add_argument("--bbox", help="crop region 'x,y,w,h' in pixels (post-render)")
    ap.add_argument("--dpi", type=int, default=200, help="render DPI for PDF/PPTX (default 200)")
    ap.add_argument("--mode", choices=["pdf-page", "pptx-slide", "pptx-media", "local", "url"],
                    help="force mode; otherwise inferred from --source")
    ap.add_argument("--out", required=True, help="output PNG path (or directory)")
    args = ap.parse_args()

    mode = detect_mode(args)
    handlers = {
        "pdf-page": mode_pdf,
        "pptx-slide": mode_pptx,
        "pptx-media": mode_pptx_media,
        "local": mode_local,
        "url": mode_url,
    }
    out = handlers[mode](args)
    size = out.stat().st_size
    print(f"wrote {out} ({mode}, {size} bytes)")


if __name__ == "__main__":
    main()
