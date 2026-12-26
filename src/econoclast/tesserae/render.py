"""Rasterize one supplied page in memory. Coordinates refer to its displayed top left."""

from __future__ import annotations

import io
import math
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageOps

_MAX_BYTES = 64 * 1024 * 1024
_MAX_PIXELS = 20_000_000
_PDF_EDGE = 2400


def _raster(data: bytes, fmt: str) -> Image.Image:
    # Restrict Pillow's plugin selection. Never dispatch to document or script readers.
    with Image.open(io.BytesIO(data), formats=[fmt]) as im:
        w, h = im.size
        if min(w, h) < 1 or max(w, h) > 16_384 or w * h > _MAX_PIXELS:
            raise ValueError("Image exceeds pixel limits")
        if getattr(im, "is_animated", False):
            raise ValueError("Supply a single still image")
        im.verify()
    with Image.open(io.BytesIO(data), formats=[fmt]) as im:
        ImageOps.exif_transpose(im, in_place=True)
        if "A" in im.getbands() or "transparency" in im.info:
            rgba = im.convert("RGBA")
            white = Image.new("RGB", im.size, "white")
            white.paste(rgba, mask=rgba.getchannel("A"))
            return white
        return im.convert("RGB")


def _scale(width: float, height: float) -> float:
    if not all(1 <= d <= 14_400 for d in (width, height)):
        raise ValueError("Invalid PDF page bounds")
    return _PDF_EDGE / max(width, height)


def _quartz(q, data: bytes, page: int) -> tuple[Image.Image, int]:
    provider = q.CGDataProviderCreateWithCFData(data)
    doc = q.CGPDFDocumentCreateWithProvider(provider)
    if not doc or q.CGPDFDocumentIsEncrypted(doc):
        raise ValueError("Invalid or encrypted PDF")
    count = q.CGPDFDocumentGetNumberOfPages(doc)
    if not page <= count <= 10_000:
        raise ValueError("Invalid PDF page number or page count")
    pg = q.CGPDFDocumentGetPage(doc, page)
    if not pg:
        raise ValueError("Missing PDF page")
    crop = q.kCGPDFCropBox
    rect = q.CGPDFPageGetBoxRect(pg, crop)
    width, height = rect.size.width, rect.size.height
    scale = _scale(width, height)
    if q.CGPDFPageGetRotationAngle(pg) % 180:
        width, height = height, width
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    pixels = bytearray(4 * w * h)
    ctx = q.CGBitmapContextCreate(pixels, w, h, 8, w * 4, q.CGColorSpaceCreateDeviceRGB(),
                                  q.kCGImageAlphaNoneSkipLast | q.kCGBitmapByteOrder32Big)
    if not ctx:
        raise ValueError("Cannot allocate PDF bitmap")
    dest = q.CGRectMake(0, 0, w, h)
    q.CGContextSetRGBFillColor(ctx, 1, 1, 1, 1)
    q.CGContextFillRect(ctx, dest)
    # Quartz centres an undersized page without enlarging it. Scale explicitly and
    # let the PDF transform handle the crop origin and the page's intrinsic rotation.
    q.CGContextScaleCTM(ctx, w / width, h / height)
    points = q.CGRectMake(0, 0, width, height)
    q.CGContextConcatCTM(ctx, q.CGPDFPageGetDrawingTransform(pg, crop, points, 0, True))
    q.CGContextDrawPDFPage(ctx, pg)
    return Image.frombytes("RGB", (w, h), bytes(pixels), "raw", "RGBX"), count


def _pdf(data: bytes, page: int) -> tuple[Image.Image, int | None, str]:
    if sys.platform == "darwin":
        try:
            import Quartz
        except ImportError:
            pass
        else:
            im, count = _quartz(Quartz, data, page)
            return im, count, "Quartz"
    try:
        import fitz
    except ImportError:
        # Never resolve a binary from an untrusted working directory or accept a file argument.
        exe = shutil.which("pdftoppm", path=os.defpath + ":/opt/homebrew/bin:/usr/local/bin")
        if not exe:
            raise ValueError("No supported PDF renderer available") from None
        result = subprocess.run(
            [exe, "-q", "-singlefile", "-f", str(page), "-l", str(page), "-cropbox",
             "-scale-to", str(_PDF_EDGE), "-hide-annotations", "-png", "-"],
            input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, check=True,
        )
        return _raster(result.stdout, "PNG"), None, "pdftoppm"
    with fitz.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass or doc.is_repaired or not page <= doc.page_count <= 10_000:
            raise ValueError("Invalid or encrypted PDF or missing page")
        pg = doc[page - 1]
        scale = _scale(pg.rect.width, pg.rect.height)
        pix = pg.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB,
                            alpha=False, annots=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples), doc.page_count, "fitz"


def render_panel(data: bytes, page: int = 1, box: list[float] | None = None) -> tuple[Image.Image, dict]:
    """Return a white-backed RGB crop and JSON metadata. Pixel right/bottom edges are exclusive."""
    if not isinstance(data, bytes) or not 0 < len(data) <= _MAX_BYTES:
        raise ValueError("Expected up to 64 MiB of PDF, JPEG or PNG bytes")
    if type(page) is not int or not 1 <= page <= 10_000:
        raise ValueError("Use a positive, one-based page number")
    box = [0, 0, 1, 1] if box is None else box
    if (not isinstance(box, list) or len(box) != 4
            or not all(type(n) in (int, float) and 0 <= n <= 1 for n in box)
            or box[0] >= box[2] or box[1] >= box[3]):
        raise ValueError("Use [left, top, right, bottom] fractions with positive area in [0,1]")
    try:
        if data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"):
            fmt = "PDF"
            im, count, engine = _pdf(data, page)
        else:
            if page != 1:
                raise ValueError("Image files have only one page")
            if data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB\x60\x82"):
                fmt = "PNG"
            elif data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
                fmt = "JPEG"
            else:
                raise ValueError("Unsupported format or truncated input")
            im, count, engine = _raster(data, fmt), 1, "Pillow"
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not safely render this page") from exc
    w, h = im.size
    pixels = [math.floor(w * box[0]), math.floor(h * box[1]),
              math.ceil(w * box[2]), math.ceil(h * box[3])]
    panel = im if pixels == [0, 0, w, h] else im.crop(tuple(pixels))
    panel.info.clear()  # do not forward EXIF, text chunks or embedded profiles to derived files
    return panel, {"format": fmt, "engine": engine, "page": page, "page_count": count,
                   "page_size": [w, h], "box": list(box), "pixel_box": pixels,
                   "size": list(panel.size), "width": panel.width, "height": panel.height}
