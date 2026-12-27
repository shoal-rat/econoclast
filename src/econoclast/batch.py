"""A bounded queue of independent, resumable hunts. No shared case or agent session."""

from __future__ import annotations

import csv
import html
import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

from econoclast.case.store import Case, _locked, home, new_case_id
from econoclast.sicarius import _alive, _self_cmd, launch_detached, stop
from econoclast.stemma import data_for

PAPER_TYPES = {".txt", ".md", ".pdf", ".tex", ".latex", ".html", ".htm"}
ACTIVE = {"running", "queued"}


def read_list(source: Path) -> list[dict[str, str]]:
    """One paper per line, CSV with paper[,data,claim], or a flat folder of papers."""
    source = source.expanduser().absolute()
    if source.is_dir():
        return [{"paper": str(p)} for p in sorted(source.iterdir())
                if not p.name.startswith(".") and p.is_file() and p.suffix.lower() in PAPER_TYPES]
    if source.suffix.lower() not in {".txt", ".csv"}:
        raise ValueError("Choose a .txt list, .csv manifest or directory.")
    with source.open(encoding="utf-8-sig", newline="") as fh:
        if source.suffix.lower() == ".csv":
            reader = csv.DictReader(fh)
            if (not reader.fieldnames or "paper" not in reader.fieldnames
                    or len(reader.fieldnames) != len(set(reader.fieldnames))
                    or set(reader.fieldnames) - {"paper", "data", "claim"}):
                raise ValueError("Expected CSV header paper,data,claim (data and claim optional).")
            entries = []
            for row in reader:
                if None in row:
                    raise ValueError(f"Too many CSV fields at line {reader.line_num}")
                entries.append({k: (v or "").strip() for k, v in row.items()})
            return entries
        return [{"paper": s} for line in fh if (s := line.strip()) and not s.startswith("#")]


def _input(value: str, base: Path, *, data: bool = False) -> Path | None:
    if re.match(r"^(https?://|doi:|arxiv:|10\.\d{4,9}/)", value, re.I):
        return None
    local = base / Path(value).expanduser()
    if not data and not value.startswith(("/", ".", "~")) and local.suffix.lower() not in PAPER_TYPES:
        return None  # free text stays a title, including one matching an unrelated local filename
    if data and local.is_dir() and not local.is_symlink():
        return local.resolve()
    if local.is_symlink() or not local.is_file() or not local.stat().st_size:
        raise ValueError("Missing, empty or linked input file")
    if not data and local.suffix.lower() not in PAPER_TYPES:
        raise ValueError("Unsupported paper format")
    return local


def folder(batch_id: str) -> Path:
    if not re.fullmatch(r"[a-z0-9-]+", batch_id):
        raise ValueError("Invalid batch ID")
    return home() / "batches" / batch_id


def _write(batch: dict) -> None:
    root = folder(batch["id"])
    path = root / "summary.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(batch, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    lines = ["<!doctype html><meta charset=utf-8><title>Econoclast</title>",
             "<style>body{font:16px system-ui;margin:4%;color:#14254b}td,th{padding:.7em;text-align:left;"
             "border-bottom:1px solid #ccc;overflow-wrap:anywhere}table{width:100%;border-collapse:collapse}</style>",
             f"<h1>Econoclast · {batch['id']}</h1>",
             "<table><tr><th>#</th><th>论文 / Paper</th><th>造假判定 / Ruling</th><th>状态 / Status</th>"
             "<th>报告 / Report</th></tr>"]
    for i, row in enumerate(batch["rows"], 1):
        link = ""
        if row.get("report"):
            if isinstance(row.get("score"), (float, int)):
                link = f"{row['score']:.1f} / 100 · "
            link += f'<a href="{html.escape(row["report"])}">Tabula</a>'
            if (home() / "cases" / str(row.get("case_id")) / "tabula.pdf").is_file():
                link += f' · <a href="{html.escape(row["report"].removesuffix("html"))}pdf">PDF</a>'
        ruling = row.get("ruling") or {}
        verdict = f"<b>{html.escape(ruling['zh'])} / {html.escape(ruling['en'])}</b>" if ruling else ""
        if ruling.get("confidence") is not None:
            verdict += f" {ruling['confidence']:.0%}"
        detail = row.get("error", "")
        if row.get("priority"):
            detail = f"{row['priority']} 道重伤 / deep wounds"
        if row.get("flags") is not None:
            detail = f"{row['flags']} 处异常 / flags"
        lines.append(f"<tr><td>{i}</td><td>{html.escape(row['paper'])}</td><td>{verdict}</td>"
                     f"<td>{html.escape(row['status'])}<br><small>{html.escape(detail)}</small></td><td>{link}</td></tr>")
    tmp = root / "index.tmp"
    tmp.write_text("\n".join(lines + ["</table>"]), encoding="utf-8")
    tmp.replace(root / "index.html")


def _skip_unselected(folder: str, names: list[str]) -> list[str]:
    skipped = []
    for name in names:
        src = Path(folder, name)
        if (name.startswith(".") or src.is_symlink() or not (src.is_file() or src.is_dir())
                or name.lower().endswith((".pem", ".key", ".p12", ".pfx"))
                or name.lower() in {"credentials.json", "id_rsa", "id_ed25519"}):
            skipped.append(name)
    return skipped


def stage_directory(source: Path, destination: Path) -> None:
    """Import the same user-selected directory contents for one paper or a queue."""
    origin = source.resolve()
    if source.is_symlink() or home().resolve().is_relative_to(origin) or destination.resolve().is_relative_to(origin):
        raise ValueError("Select a submission directory separate from the case store")
    shutil.copytree(origin, destination, ignore=_skip_unselected, dirs_exist_ok=True)


def create(entries: list[dict[str, str]], base: Path, *, lang: str, backend: str, depth: str,
           screen: bool = False, astra_max: bool | None = None, research: bool | None = None) -> dict:
    if astra_max is None:
        astra_max = not screen and backend != "claude"
    if research is None:
        research = astra_max
    if research and not astra_max:
        raise ValueError("--research requires --astra-max")
    if astra_max:
        if screen or backend == "claude":
            raise ValueError("Astra Max requires a Codex audit.")
        backend = "codex"
    if not entries:
        raise ValueError("Empty paper list")
    if backend not in ("auto", "claude", "codex") or lang not in ("en", "zh") or depth not in ("swift", "thorough"):
        raise ValueError("Invalid backend, language or depth")
    batch_id = new_case_id("batch")
    folder(batch_id).mkdir(mode=0o700, parents=True, exist_ok=False)
    rows: list[dict[str, Any]] = []
    seen = set()
    for entry in entries:
        paper, data, claim = (entry.get(k, "").strip() for k in ("paper", "data", "claim"))
        row: dict[str, Any] = {"paper": paper, "case_id": "", "status": "pending"}
        rows.append(row)
        case = None
        try:
            if not paper:
                raise ValueError("Missing paper")
            p = _input(paper, base)
            if screen and p is None:
                raise ValueError("Local screen needs a paper file")
            if screen:
                data = ""  # it reads the paper alone, so one list serves for screening and for hunting
            elif p and not data and not (astra_max and not research):
                data = data_for(p)
            d = _input(data, base, data=True) if data else None
            if d and d.is_dir():
                if not astra_max:
                    raise ValueError("Data directories require --astra-max")
                if not d.name or home().resolve().is_relative_to(d):
                    raise ValueError("Select a submission folder separate from the case store")
            if astra_max and not research and (p is None or (data and d is None)):
                raise ValueError("Astra Max supplied-file review requires local files")
            key = (p.resolve() if p else paper, d.resolve() if d else data, claim)
            if p:
                row["paper"] = p.name
            if key in seen:
                row["status"] = "duplicate"
                continue
            case = Case.create(paper=row["paper"], claim=claim, lang=lang, backend=backend, depth=depth)
            if p:
                # Reserve paper.txt and source.txt for the extracted text and source pointer.
                path = case.path("paper", "input" + p.suffix.lower())
                shutil.copyfile(p, path)
                paper = f"paper/{path.name} (local file: {p.name})"
            if d:
                destination = case.path("offerings", d.name)
                if d.is_dir():
                    stage_directory(d, destination)
                else:
                    shutil.copyfile(d, destination)
                data = f"offerings/{d.name}"
            case.update_meta(batch_id=batch_id, screen_only=screen, astra_max=astra_max, research=research,
                             status="pending", paper_input=paper, data_input=data,
                             local_paper=str(path.relative_to(case.root)) if p else None)
            row["case_id"] = case.id
            seen.add(key)
        except (OSError, ValueError, RuntimeError) as exc:
            if case:
                case.update_meta(status="failed", failure="invalid_input")
            row.update(status="invalid", error=str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
    batch = {"id": batch_id, "status": "paused", "rows": rows, "screen": screen, "astra_max": astra_max,
             "research": research}
    _write(batch)
    return batch


def status(batch_id: str) -> dict:
    batch = json.loads((folder(batch_id) / "summary.json").read_text(encoding="utf-8"))
    if batch["status"] in ACTIVE and not _alive(batch.get("pid")):
        batch["status"] = "interrupted"
    batch["pause_requested"] = (folder(batch_id) / "pause").exists()
    return batch


def latest() -> dict | None:
    paths = (home() / "batches").glob("*/summary.json")
    path = max(paths, key=lambda p: p.stat().st_mtime, default=None)
    return status(path.parent.name) if path else None


def pause(batch_id: str) -> dict:
    root = folder(batch_id)
    (root / "pause").touch()
    return status(batch_id)


def start(batch_id: str, *, detached: bool = False, jobs: int = 1) -> dict:
    """Reserve one worker for the whole queue. A second click cannot schedule a second run."""
    root = folder(batch_id)
    with _locked(root / ".lock"):
        batch = status(batch_id)
        if batch["status"] in ACTIVE or batch["status"] == "done":
            return batch
        if not 1 <= jobs <= 3 or (jobs > 1 and not batch.get("astra_max")):
            raise ValueError("Use 1 job, or 2–3 simultaneous Astra Max cases")
        batch["jobs"] = jobs
        (root / "pause").unlink(missing_ok=True)
        pid = os.getpid()
        if detached:
            with (root / "runner.log").open("a") as log:
                proc = subprocess.Popen(_self_cmd("batch-run", batch_id), stdin=subprocess.DEVNULL,
                                        stdout=log, stderr=log, start_new_session=True,
                                        env={**os.environ, "ECONOCLAST_HOME": str(home().resolve())})
            pid = proc.pid
        batch.update(status="queued", pid=pid, pause_requested=False)
        _write(batch)
    return batch if detached else run(batch_id)


def _refresh(row: dict, case: Case) -> None:
    meta = case.meta()
    row["status"] = meta.get("status", "missing")
    row.pop("error", None)
    if row["status"] == "done":
        verdict = case.verdict()
        if not verdict or not case.path("tabula.html").is_file():
            row.update(status="failed", error="missing_report")
            return
        row.update(report=f"../../cases/{case.id}/tabula.html", score=verdict.get("fragility", {}).get("score"),
                   ruling=verdict.get("ruling") or {},
                   priority=len(verdict.get("audit", {}).get("priority", [])),
                   gaps=verdict.get("audit", {}).get("gaps", []))
    elif meta.get("failure"):
        row["error"] = meta["failure"]


def _screen(case: Case, row: dict) -> None:
    """No model or external parser. Leave candidates for review, without scoring the paper."""
    from econoclast.arsenal.tools import Arsenal
    from econoclast.case.tabula import write_tabula

    if row["status"] != "screened" or not case.path("tabula.html").is_file():
        a = Arsenal(case)
        a.proclaim("scriptorium", "Local arithmetic screen")
        a.read_paper(case.meta()["local_paper"])
        abacus, exploratory = a.abacus(), a.forensics_paper()
        # The tool reply previews up to 40 candidates. Keep the entire saved analysis.
        complete = json.loads(case.path("out/abacus.json").read_text(encoding="utf-8"))
        data = {"checked": abacus["checked"], "table_checks": abacus["table_checks"],
                "flags": [*complete["flags"], *exploratory["flags"]], "version": case.meta()["paper_version"]}
        case.update_meta(status="screened", screen=data, failure=None)
        write_tabula(case)
    row.pop("error", None)
    flags = case.meta()["screen"]["flags"]
    row.update(status="screened", flags=len(flags), report=f"../../cases/{case.id}/tabula.html",
               gaps=[])


def _one(row: dict, batch: dict) -> None:
    cid = row["case_id"]
    if not cid or not re.fullmatch(r"[a-z0-9-]+", cid):
        return
    case = Case.load(cid)
    if case.meta().get("batch_id") != batch["id"]:
        raise ValueError("Unrelated case")
    _refresh(row, case)
    if row["status"] in {"running", "starting"}:
        # A previous controller may have exited while its detached hunt was still alive.
        while case.meta().get("status") in {"running", "starting"}:
            meta = case.meta()
            if not any(_alive(meta.get(k)) for k in ("runner_pid", "pid")):
                if meta.get("status") == "starting" and time.time() - meta.get("claimed", 0) < 60:
                    time.sleep(0.5)
                    continue
                case.update_meta(status="interrupted")
                break
            time.sleep(0.5)
        else:
            _refresh(row, case)
            return
    if case.verdict():
        if not case.path("tabula.html").is_file():
            from econoclast.case.tabula import write_tabula

            write_tabula(case)
        case.update_meta(status="done", resumable=False)
        _refresh(row, case)
        return
    if batch.get("screen"):
        if row["status"] == "screened" and case.path("tabula.html").is_file():
            _screen(case, row)
            return
        row["status"] = "running"
        _write(batch)
        try:
            _screen(case, row)
        except Exception:
            case.update_meta(status="failed", failure="screen_failed")
            raise
        return
    if not case.claim(batch_jobs=batch.get("jobs", 1)):
        return
    row.update(status="running")
    if batch.get("jobs", 1) == 1:
        _write(batch)
    try:
        pid = launch_detached(case, resume=bool(case.meta().get("started")))
        while True:
            try:
                if os.waitpid(pid, os.WNOHANG)[0]:
                    break
            except ChildProcessError:
                if not _alive(pid):
                    break
            time.sleep(0.25)
    except KeyboardInterrupt:
        stop(case)
        raise
    finally:
        if case.meta().get("status") in {"starting", "running"} and not _alive(case.meta().get("runner_pid")):
            case.update_meta(status="interrupted", failure="interrupted")
        _refresh(row, case)


def _parallel(batch: dict, root: Path) -> None:
    """One writer, bounded in-flight papers, no agent fan-out inside parallel jobs."""
    pending = iter(r for r in batch["rows"] if r.get("case_id") and r["status"] != "done")
    active = {}
    stopped = False
    with ThreadPoolExecutor(max_workers=batch["jobs"]) as pool:
        try:
            while True:
                stopped = stopped or (root / "pause").exists()
                while not stopped and len(active) < batch["jobs"]:
                    row = next(pending, None)
                    if row is None:
                        break
                    work = row.copy()
                    active[pool.submit(_one, work, batch)] = (row, work)
                    row["status"] = "running"
                    _write(batch)
                if not active:
                    break
                finished, _ = wait(active, return_when=FIRST_COMPLETED)
                for future in finished:
                    row, work = active.pop(future)
                    try:
                        future.result()
                    except Exception as exc:
                        work.update(status="failed", error=type(exc).__name__)
                    row.clear()
                    row.update(work)
                    if row.get("error") in {"model_unavailable", "limit", "tool_permission"}:
                        stopped = True
                    _write(batch)
        except KeyboardInterrupt:
            (root / "pause").touch()
            for row, _ in active.values():
                stop(Case.load(row["case_id"]))
            raise
    ok = all(r["status"] in {"done", "duplicate"} for r in batch["rows"])
    batch["status"] = "done" if ok else "paused" if stopped else "partial"


def run(batch_id: str) -> dict:
    root = folder(batch_id)
    with _locked(root / ".lock"):
        batch = status(batch_id)
        if batch.get("pid") != os.getpid() or batch["status"] != "queued":
            raise ValueError("Batch not reserved by this process")
        batch["status"] = "running"
        _write(batch)
    if batch.get("screen"):
        # A standalone CLI command or dedicated worker, never the UI process.
        os.environ.pop("ECONOCLAST_GROBID_URL", None)
    try:
        if batch.get("jobs", 1) > 1 and batch.get("astra_max"):
            _parallel(batch, root)
            return batch
        for row in batch["rows"]:
            if (root / "pause").exists():
                batch["status"] = "paused"
                break
            try:
                _one(row, batch)
            except Exception as exc:  # every row has its own outcome, even on a runner error
                row.update(status="failed", error=type(exc).__name__)
            if row.get("error") in {"model_unavailable", "tool_permission", "limit"}:
                # A service-wide configuration error affects every remaining paper.
                batch["status"] = "paused"
                break
            _write(batch)
        else:
            ok = all(r["status"] in {"done", "duplicate", "screened"} for r in batch["rows"])
            batch["status"] = "done" if ok else "partial"
    except KeyboardInterrupt:
        batch["status"] = "paused"
    finally:
        batch.pop("pid", None)
        _write(batch)
    return batch
