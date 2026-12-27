"""mille_viae with an estimator the agent wrote: the same grid, summary and design checks, fitted by its ``fit``.

Runs inside the workshop, never in Econoclast's own process: roads.py spec.json result.json
"""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path


def plain(x):  # noqa: ANN001, ANN201
    """numpy numbers and arrays as JSON."""
    return x.item() if getattr(x, "ndim", None) == 0 else x.tolist() if hasattr(x, "tolist") else str(x)


def main(spec_file: str, out_file: str) -> None:
    from econoclast.viae import SpecConfig, run_replication

    spec = json.loads(Path(spec_file).read_text(encoding="utf-8"))
    script = Path(spec["estimator"])
    sys.path.insert(0, str(script.parent))
    fit = runpy.run_path(str(script)).get("fit")
    if not callable(fit):
        raise SystemExit(f"{script.name} has no fit(df, spec)")
    result = run_replication(SpecConfig.from_dict(spec), fit=fit)
    Path(out_file).write_text(json.dumps(result, default=plain), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:3])
