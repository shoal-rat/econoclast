"""Raster geometry and input validation. The optional PDF check uses a published paper."""

import io
import json
from pathlib import Path

import pytest
from PIL import Image

from econoclast.tesserae.render import render_panel


def encoded(im, fmt="PNG"):
    stream = io.BytesIO()
    im.save(stream, fmt)
    return stream.getvalue()


def test_transparent_top_right_crop():
    im = Image.new("RGBA", (8, 4), (0, 0, 0, 0))
    im.putpixel((7, 0), (10, 20, 30, 255))
    crop, meta = render_panel(encoded(im), box=[.5, 0, 1, .5])
    assert crop.mode == "RGB" and crop.size == (4, 2)
    assert crop.getpixel((3, 0)) == (10, 20, 30)
    assert crop.getpixel((0, 1)) == (255, 255, 255)
    assert json.loads(json.dumps(meta))["pixel_box"] == [4, 0, 8, 2]
    assert meta["page_size"] == [8, 4] and not crop.info


def test_jpeg():
    data = encoded(Image.new("L", (10, 8), 127), "JPEG")
    im, meta = render_panel(data)
    assert im.mode == "RGB" and im.size == (10, 8)
    assert meta["format"] == "JPEG" and meta["box"] == [0, 0, 1, 1]
    with pytest.raises(ValueError):
        render_panel(data, page=2)
    with pytest.raises(ValueError):
        render_panel(data[:-4])


@pytest.mark.parametrize("box", [[], [0, 0, 1], [0, 0, 1, 2], [True, 0, 1, 1],
                                 [0, 0, float("nan"), 1], [0, 1, 1, 1], [.6, 0, .5, 1]])
def test_invalid_box(box):
    with pytest.raises(ValueError):
        render_panel(encoded(Image.new("RGB", (1, 1))), box=box)


@pytest.mark.parametrize("data", [b"", b"<svg/>", b"%PDF-1.5\n%%EOF", b"\xff\xd8\xff\xff\xd9",
                                  encoded(Image.new("L", (16_385, 1)))])
def test_reject_invalid_or_oversize(data):
    with pytest.raises(ValueError):
        render_panel(data)


def test_published_figure():
    path = Path(__file__).resolve().parents[1] / "dist/real-audit/sources/h.pdf"
    if not path.is_file():
        pytest.skip("Local AER reference is not part of the repository")
    data = path.read_bytes()
    im, meta = render_panel(data, 21, [0.06, 0.07, 0.94, 0.59])
    assert meta["page"] == 21 and max(meta["page_size"]) == 2400
    assert im.mode == "RGB" and im.size == tuple(meta["size"])
    # Figure 2 on journal page 1956 has two scatterplots across the top row.
    for x in (0, im.width // 2):
        assert im.crop((x, 0, x + im.width // 2, im.height // 2)).convert("L").getextrema()[0] < 150
    with pytest.raises(ValueError):
        render_panel(data, 40)
