"""The quant kernel, open to the agent's own scripts, and the instruments it forged itself.

No toolbox knows every paper. So the estimators and forensic tests Econoclast ships can be imported, combined and
rewritten from any script in the workshop, and whatever a hunt had to invent can be kept for the hunts after it.
Both live in ``~/.econoclast/fabrica/lib``: ``econoclast/`` is a copy of the package (renewed when the app changes),
``forged/`` holds the agent's instruments and is only ever added to.
"""

from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

import econoclast
from econoclast.case.store import _locked

PACKAGE = Path(econoclast.__file__).parent
# Where the numbers are worked out. Everything public in these modules is an instrument.
SHELVES = ("viae.tampering", "viae.seeds", "viae.generators", "viae.planting", "viae.forensics", "viae.selection", "viae.multiverse", "viae.estimators", "viae.staggered",
           "viae.did", "viae.rdd", "viae.razor", "viae.io", "tesserae.matching", "tesserae.constraints", "tesserae.identities")
_NAME = re.compile(r"[a-z][a-z0-9_]{2,48}")


def lib() -> Path:
    from econoclast import fabrica

    return fabrica.root() / "lib"


def forged() -> Path:
    p = lib() / "forged"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _sources() -> list[Path]:
    return [p for p in sorted(PACKAGE.rglob("*.py")) if p.relative_to(PACKAGE).parts[0] != "app"]


def copy_into(dest: Path) -> None:
    """Put an importable copy of the package into ``dest``. A copy, because Python writes caches next to what it
    imports and the app's own folder is signed."""
    dest.mkdir(parents=True, exist_ok=True)
    files = _sources()
    seal = hashlib.sha256("\n".join(f"{p.relative_to(PACKAGE)} {p.stat().st_size} {p.stat().st_mtime_ns}"
                                    for p in files).encode()).hexdigest()
    target = dest / "econoclast"
    with _locked(dest / ".kernel.lock"):  # hunts of one batch come here together
        if (target / ".seal").exists() and (target / ".seal").read_text() == seal:
            return
        fresh = Path(tempfile.mkdtemp(prefix=".kernel-", dir=dest))
        for p in files:
            to = fresh / p.relative_to(PACKAGE)
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, to)
        (fresh / ".seal").write_text(seal)
        shutil.rmtree(target, ignore_errors=True)
        fresh.rename(target)


def install(venv: Path) -> None:
    """Make the kernel and the forged instruments importable for every script the workshop runs."""
    copy_into(lib())
    forged()
    for site in [*venv.glob("lib/python*/site-packages"), *venv.glob("Lib/site-packages")]:
        pth = site / "econoclast-kernel.pth"
        if not pth.exists() or pth.read_text(encoding="utf-8").strip() != str(lib()):
            pth.write_text(f"{lib()}\n", encoding="utf-8")


# ------------------------------------------------------------------ the shelf
def built_in() -> dict[str, dict[str, str]]:
    """Every function a script can import, by module, with its signature and what it does."""
    shelf: dict[str, dict[str, str]] = {}
    for name in SHELVES:
        module = importlib.import_module(f"econoclast.{name}")
        for f in vars(module).values():
            if inspect.isfunction(f) and f.__module__ == module.__name__ and not f.__name__.startswith("_"):
                takes = ", ".join(p.name if p.default is p.empty else f"{p.name}={p.default!r}"
                                  for p in inspect.signature(f).parameters.values())
                says = " ".join((inspect.getdoc(f) or "").split("\n\n")[0].split())
                shelf.setdefault(f"econoclast.{name}", {})[f"{f.__name__}({takes})"] = says[:220]
    return shelf


def kept() -> list[dict[str, Any]]:
    out = []
    for note in sorted(forged().glob("*.json")):
        try:
            entry = json.loads(note.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if (forged() / f"{note.stem}.py").is_file():
            out.append({"name": note.stem, "import": f"from forged import {note.stem}",
                        "file": str(forged() / f"{note.stem}.py"), **entry})
    return out


def keep(script: Path, name: str, purpose: str, *, check: Path | None, cwd: Path, case: str = "") -> dict[str, Any]:
    """Shelve a script for later hunts and run its trial: a script that turns it loose on a simulated fake and a
    simulated honest dataset. The outcome is written next to it, whatever it is."""
    from econoclast import fabrica

    name = name.strip().lower().removesuffix(".py").replace("-", "_")
    if not _NAME.fullmatch(name):
        return {"ok": False, "error": "Name it like a Python module: lower-case letters, digits and _, 3 to 49 long."}
    if script.suffix != ".py":
        return {"ok": False, "error": "Keep a .py module: that is what later scripts import."}
    home, source = forged() / f"{name}.py", script.read_bytes()
    if home.exists() and home.read_bytes() != source:  # an instrument that worked before stays recoverable
        (forged() / "older").mkdir(exist_ok=True)
        home.rename(forged() / "older" / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}.py")
    home.write_bytes(source)
    trial: dict[str, Any] = {"trial": "none"}
    if check is not None:
        res = fabrica.run_script(check, cwd=cwd, timeout=900)
        said = (res.get("stdout_tail") or "") + (res.get("stderr_tail") or "") + res.get("error", "")
        trial = {"trial": "passed" if res["ok"] else "failed", "trial_said": said[-1200:]}
        shutil.copyfile(check, forged() / f"{name}.trial")
    entry = {"purpose": " ".join(purpose.split())[:500], **trial, "from_case": case, "kept": time.strftime("%Y-%m-%d")}
    (forged() / f"{name}.json").write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "name": name, "import": f"from forged import {name}", "file": str(home), **entry}


def forget(name: str) -> bool:
    gone = False
    for f in (forged() / f"{name}{ext}" for ext in (".py", ".json", ".trial")) if _NAME.fullmatch(name) else ():
        gone = gone or f.exists()
        f.unlink(missing_ok=True)
    return gone
