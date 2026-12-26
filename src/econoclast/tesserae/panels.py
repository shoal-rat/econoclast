"""Read published evidence without microdata. No score or misconduct label is generated here."""

from __future__ import annotations

import io
import json
import uuid
from typing import TYPE_CHECKING

from econoclast.case.grounding import _open_artifact, artifact_ref
from econoclast.case.store import Case

if TYPE_CHECKING:
    from PIL import Image


def compare_panels(first: Image.Image, second: Image.Image) -> dict:
    """Compare *user-selected* plots. Exclude shared white space and disclose the transformation search."""
    import numpy as np
    from PIL import Image

    def rgb(panel: Image.Image) -> np.ndarray:
        return np.asarray(panel.convert("RGB").resize((256, 256), Image.Resampling.LANCZOS), dtype=float)

    def edges(x: np.ndarray) -> np.ndarray:
        dx = np.abs(np.diff(x, axis=1)).max(axis=2)
        dy = np.abs(np.diff(x, axis=0)).max(axis=2)
        # Symmetric local contrast + pooling to tolerate small registration differences.
        dx = np.maximum(np.pad(dx, ((0, 0), (1, 0))), np.pad(dx, ((0, 0), (0, 1))))
        dy = np.maximum(np.pad(dy, ((1, 0), (0, 0))), np.pad(dy, ((0, 1), (0, 0))))
        return np.maximum(0, np.maximum(dx, dy) - 8).reshape(128, 2, 128, 2).max(axis=(1, 3))

    a, b = rgb(first), rgb(second)
    x, y = edges(a), edges(b)
    exact = first.size == second.size and first.convert("RGB").tobytes() == second.convert("RGB").tobytes()
    result = {"identical_rendered_pixels": exact, "metric": "pooled RGB edges, weighted Jaccard at 128x128",
              "limits": "Scores describe edge overlap. Shared axes, templates and authorized reuse can match."}
    if min(np.count_nonzero(x), np.count_nonzero(y)) < 32:
        return {**result, "status": "insufficient_detail"}
    transforms = {"identity": lambda z: z, "mirror_x": np.fliplr, "mirror_y": np.flipud,
                  "rotate180": lambda z: np.rot90(z, 2), "rotate90ccw": np.rot90, "rotate90cw": lambda z: np.rot90(z, 3)}
    scores = {}
    for name, fn in transforms.items():
        transformed = fn(y)
        scores[name] = round(float(np.minimum(x, transformed).sum() / np.maximum(x, transformed).sum()), 6)
    best = max(scores, key=scores.get)
    # Localize differences in a fixed grid, including color-only changes. Coordinates refer to first panel.
    delta = np.abs(a - transforms[best](b)).max(axis=2)
    tiles = delta.reshape(8, 32, 8, 32).mean(axis=(1, 3))
    regions = []
    for idx in np.argsort(-tiles, axis=None)[:3]:
        i, j = divmod(int(idx), 8)
        if tiles[i, j] > 0:
            regions.append({"box": [j / 8, i / 8, (j + 1) / 8, (i + 1) / 8],
                            "mean_max_channel_difference_255": round(float(tiles[i, j]), 4)})
    return {**result, "status": "compared", "scores": scores, "best_transform_of_second": best,
            "largest_differences_in_first": regions}


def _save(case: Case, stem: str, data: bytes) -> dict:
    folder = case.path("out")
    if folder.is_symlink() or folder.resolve() != case.root.resolve() / "out":
        raise ValueError("Invalid diagnostic output directory")
    path = folder / stem
    with path.open("xb") as stream:
        stream.write(data)
    return artifact_ref(case.root, "out/" + stem)


def _record(case: Case, test: str, locator: str, result: dict, manifest: list[dict]) -> dict:
    entry = {"test": test, "locator": locator[:480], "sources": list(manifest), **result}
    record = _save(case, test + "-" + uuid.uuid4().hex[:16] + ".json",
                   json.dumps(entry, ensure_ascii=False, indent=2, allow_nan=False).encode())
    case.emit("intel", about="diagnostic", test=test, locator=entry["locator"],
              manifest=[*manifest, record], status=result["status"])
    return {**entry, "artifact": record["path"]}


def check_table(case: Case, locator: str, **values) -> dict:
    from econoclast.tesserae.constraints import check_constraints

    if not locator.strip():
        raise ValueError("Cite the original page, table, row, units and basis for the limits.")
    result = check_constraints(**values)
    return _record(case, "table_constraints", locator, {"inputs": values, **result}, [])


def inspect(case: Case, path: str, page: int = 1, box: list[float] | None = None,
            other: str = "", other_page: int = 1, other_box: list[float] | None = None) -> tuple[dict, list[bytes]]:
    """Inspect authorized PDFs or images by case-relative or absolute path. Save crops in the case."""
    from econoclast.tesserae.render import render_panel

    if not other and (other_box is not None or other_page != 1):
        raise ValueError("Supply other, repeating the first path to compare panels in the same file.")
    inputs = [(path, page, box)]
    if other:
        inputs.append((other, other_page, other_box))
    manifest, panels, views, images = [], [], [], []
    for name, number, crop in inputs:
        with _open_artifact(case.root, name) as (local, stream):
            data = stream.read(64 * 1024 * 1024 + 1)
            if not data or len(data) > 64 * 1024 * 1024:
                raise ValueError("Use a nonempty PDF or image of at most 64 MiB.")
        manifest.append({"path": local, "bytes": len(data)})
        panel, meta = render_panel(data, number, crop)
        panels.append(panel)
        png = io.BytesIO()
        panel.save(png, "PNG")
        record = _save(case, "panel-" + uuid.uuid4().hex[:16] + ".png", png.getvalue())
        manifest.append(record)
        # The case stores the original render. Serve a smaller preview for high-entropy panels.
        preview = panel.copy()
        preview.thumbnail((1440, 1440))
        png = io.BytesIO()
        preview.save(png, "PNG")
        if png.tell() > 1_800_000:
            preview.thumbnail((720, 720))
            png = io.BytesIO()
            preview.save(png, "PNG")
        images.append(png.getvalue())
        views.append({**meta, "input": local, "pdf_page": number, "region": crop, "png": record["path"]})
    output = {"panels": views, "status": "rendered",
              "next": "Compare axes, units, legend, points and intervals with the text. For reuse, compare "
                      "plot interiors and trace originals, credits, dates and rights."}
    if other:
        output.update(compare_panels(*panels))
    title = " ↔ ".join(f"{v['input']} p.{v['pdf_page']} {v['region'] or 'full'}" for v in views)
    return _record(case, "inspect_figure", title, output, manifest), images
