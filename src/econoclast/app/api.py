"""The bridge between the window and the engine.

The app's window calls these methods directly (``window.pywebview.api.<name>``); there is
no HTTP API. Every return value is plain JSON. The same object also backs the developer
preview server (``econoclast app --browser``) so the UI can be inspected in a browser.
"""

from __future__ import annotations

import base64
import json
import locale
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from econoclast import world
from econoclast.case.store import Case, home, list_cases
from econoclast.config import Settings
from econoclast.formats import TABLES
from econoclast.log import get_logger
from econoclast.version import __version__

log = get_logger("app")

WEB = Path(__file__).parent / "web"
_MAX_EVENTS = 600


class Api:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or Settings.load()
        self._window = None  # set by the window launcher; underscore keeps pywebview from exposing it
        self._batch_folders: dict[str, tuple[int, str, Path]] = {}

    # -------------------------------------------------------------- boot
    def hello(self) -> dict[str, Any]:
        from econoclast.sicarius import reap_orphans

        reap_orphans()
        return {
            "version": __version__,
            "world": world.as_dict(),
            "doctor": self.doctor(),
            "lang": self._default_lang(),
            "prefs": self._prefs(),
            "cases": list_cases(40),
            "native": self._window is not None,
        }

    def doctor(self) -> dict[str, Any]:
        from econoclast import fabrica

        s = self._settings
        claude, codex = s.claude_path(), s.codex_path()
        picked = s.pick_backend()
        return {
            "claude": claude,
            "codex": codex,
            "backend": picked[0] if picked else None,
            "preference": s.backend,
            "permissions": s.permissions,
            "browser_mcp": bool(s.browser_mcp and shutil.which("npx")),
            "fabrica": fabrica.status(),
            "home": str(home()),
        }

    def _default_lang(self) -> str:
        if self._settings.lang in ("en", "zh"):
            return self._settings.lang
        loc = (os.environ.get("LANG") or "").lower()
        if not loc:
            try:
                loc = (locale.getlocale()[0] or "").lower()
            except ValueError:
                loc = ""
        if not loc and sys.platform == "darwin":
            try:
                out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True,
                                     text=True, timeout=3).stdout
                loc = out.lower()
            except (OSError, subprocess.TimeoutExpired):
                loc = ""
        return "zh" if "zh" in loc else "en"

    # ------------------------------------------------------------ prefs
    def _prefs_path(self) -> Path:
        return home() / "prefs.json"

    def _prefs(self) -> dict[str, Any]:
        try:
            return json.loads(self._prefs_path().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def set_pref(self, key: str, value: Any) -> dict[str, Any]:
        prefs = self._prefs()
        prefs[str(key)] = value
        self._prefs_path().write_text(json.dumps(prefs, ensure_ascii=False), encoding="utf-8")
        return prefs

    # ------------------------------------------------------------ cases
    def list_cases(self) -> list[dict[str, Any]]:
        return list_cases(60)

    def open_case(self, case_id: str) -> dict[str, Any]:
        from econoclast.case.tabula import tabula_data

        case = Case.load(case_id)
        meta = case.meta()
        data = tabula_data(case)
        data.update({"meta": meta, "status": meta.get("status"), "n_events": len(case.events())})
        return data

    def events(self, case_id: str, since: int = 0) -> dict[str, Any]:
        case = Case.load(case_id)
        evs = case.events(int(since))[:_MAX_EVENTS]
        meta = case.meta()
        return {"events": evs, "status": meta.get("status"), "waiting_plea": meta.get("waiting_plea")}

    def begin(self, params: dict[str, Any]) -> dict[str, Any]:
        """Start a hunt. params: paper (URL/DOI/title/path), paper_file, paper_upload {name,b64},
        data_file, data_upload, claim, lang, backend, depth."""
        from econoclast.sicarius import NoAgent, launch_detached

        p = params or {}
        paper = str(p.get("paper") or "").strip()
        if not paper and not p.get("paper_file") and not p.get("paper_upload"):
            return {"ok": False, "error": "no_paper"}
        backend = self._settings.choose_backend(p.get("backend")) if p.get("research", True) is True else p.get("backend")
        use_max = backend in (None, "", "auto", "codex")
        settings = self._settings.astra_max() if use_max else self._settings
        if settings.pick_backend("codex" if use_max else backend) is None:
            return {"ok": False, "error": "no_agent"}
        label = paper or Path(str(p.get("paper_file") or (p.get("paper_upload") or {}).get("name", ""))).name
        case = Case.create(paper=label, claim=str(p.get("claim") or "").strip(),
                           lang=str(p.get("lang") or self._default_lang()),
                           backend=str(backend or "auto"), depth=str(p.get("depth") or "thorough"))
        local_paper = self._take(case, "paper", p.get("paper_file"), p.get("paper_upload"))
        local_data = self._take(case, "offerings", p.get("data_file"), p.get("data_upload"))
        updates: dict[str, Any] = {"astra_max": use_max, "research": use_max and p.get("research", True) is True}
        if local_paper:
            updates["paper_input"] = f"{local_paper} (a local file the traveller provided" + \
                                     (f"; they also said: {paper}" if paper else "") + ")"
        if local_data:
            updates["data_input"] = local_data
        if updates:
            case.update_meta(**updates)
        try:
            launch_detached(case)
        except NoAgent:
            return {"ok": False, "error": "no_agent"}
        return {"ok": True, "case_id": case.id}

    def pick_papers(self) -> list[str]:
        if self._window is None:
            return []
        import webview

        dialog = getattr(webview, "FileDialog", None)
        files = self._window.create_file_dialog(dialog.OPEN if dialog else webview.OPEN_DIALOG,
                                                allow_multiple=True,
                                                file_types=("Papers (*.pdf;*.tex;*.txt;*.md;*.html)",))
        return list(files or [])

    def pick_batch_folder(self, index: int, paper: str) -> dict | None:
        """Bind a native selection to one paper and row. The web form never supplies a data path."""
        if self._window is None or type(index) is not int or index < 0 or not isinstance(paper, str) or not paper:
            return None
        import webview

        dialog = getattr(webview, "FileDialog", None)
        paths = self._window.create_file_dialog(dialog.FOLDER if dialog else webview.FOLDER_DIALOG,
                                                allow_multiple=False)
        if not paths:
            return None
        folder = Path(paths if isinstance(paths, str) else paths[0])
        if not folder.is_absolute() or folder.is_symlink() or not folder.is_dir():
            return {"error": "batch_folder_error"}
        folder = folder.resolve()
        if str(folder) != str(folder).strip():
            return {"error": "batch_folder_error"}
        token = secrets.token_urlsafe(18)
        self._batch_folders[token] = (index, paper, folder)
        return {"token": token, "name": folder.name}

    def forget_batch_folder(self, token: str) -> None:
        self._batch_folders.pop(token, None)

    def begin_batch(self, params: dict[str, Any]) -> dict:
        from econoclast import batch

        papers = params.get("papers")
        if not isinstance(papers, list) or not papers or not all(isinstance(p, str) for p in papers):
            return {"error": "no_paper"}
        backend = params.get("backend") or "auto"
        screen = params.get("screen") is True
        astra_max = params.get("astra_max", not screen and backend != "claude") is True
        entries = [{"paper": p} for p in papers]
        folders = params.get("folder_tokens")
        if folders is not None:
            if (self._window is None or not astra_max or screen or not isinstance(folders, list)
                    or len(folders) != len(entries)):
                return {"error": "batch_folder_error"}
            for i, token in enumerate(folders):
                if token is None:
                    continue
                picked = self._batch_folders.get(token) if isinstance(token, str) else None
                if not picked or picked[:2] != (i, papers[i]):
                    return {"error": "batch_folder_error"}
                folder = picked[2]
                if not folder.is_dir() or folder.resolve() != folder:
                    return {"error": "batch_folder_error"}
                entries[i]["data"] = str(folder)
        settings = self._settings
        if astra_max:
            settings, backend = settings.astra_max(), "codex"
        if not screen and not settings.pick_backend(backend):
            return {"error": "no_agent"}
        try:
            plan = batch.create(entries, Path.cwd(),
                                lang=params.get("lang") or self._default_lang(), backend=backend,
                                depth=params.get("depth") or "thorough", screen=screen, astra_max=astra_max,
                                research=params.get("research", astra_max) is True)
            for token in folders or []:
                self._batch_folders.pop(token, None)
            return batch.start(plan["id"], detached=True)
        except (ValueError, OSError) as exc:
            return {"error": str(exc)}

    def batch_status(self, batch_id: str = "") -> dict | None:
        from econoclast import batch

        return batch.status(batch_id) if batch_id else batch.latest()

    def resume_batch(self, batch_id: str) -> dict:
        from econoclast import batch

        return batch.start(batch_id, detached=True)

    def pause_batch(self, batch_id: str) -> dict:
        from econoclast import batch

        return batch.pause(batch_id)

    # ----------------------------------------------------------- stemmata
    def begin_stemma(self, params: dict[str, Any]) -> dict[str, Any]:
        """A scholar's papers (name, institution) or a whole institution's (institution alone)."""
        from econoclast.sicarius import launch_detached
        from econoclast.stemma import Stemma
        from econoclast.stemma.agent import begin

        p = params or {}
        name, place = str(p.get("name") or "").strip(), str(p.get("institution") or "").strip()
        if not name and not place:
            return {"error": "stemma_empty"}
        st = Stemma.start(name=name, institution=place, lang=str(p.get("lang") or self._default_lang()),
                          backend=str(p.get("backend") or "auto"), since=_number(p.get("since")), limit=_number(p.get("limit")))
        if problem := begin(st, self._settings):
            shutil.rmtree(st.root)
            return {"error": problem}
        launch_detached(st)
        return {"id": st.id}

    def list_stemmata(self) -> list[dict[str, Any]]:
        from econoclast.stemma import list_stemmata

        return list_stemmata()

    def stemma(self, stemma_id: str, since: int = 0) -> dict[str, Any]:
        """How a stemma stands: counts, the tree as SVG, and the events after ``since``."""
        from econoclast.stemma import Stemma
        from econoclast.stemma.draw import tree

        st = Stemma.load(stemma_id)
        meta, d = st.meta(), st.data()
        return {**st.summary(), "summary": meta.get("summary"), "paused": meta.get("paused"), "tree": tree(meta, d),
                "events": st.events(int(since))[-_MAX_EVENTS:]}

    def pause_stemma(self, stemma_id: str) -> dict[str, Any]:
        from econoclast.sicarius import stop
        from econoclast.stemma import Stemma

        stop(Stemma.load(stemma_id))
        return {"id": stemma_id}

    def resume_stemma(self, stemma_id: str) -> dict[str, Any]:
        from econoclast.sicarius import launch_detached
        from econoclast.stemma import Stemma
        from econoclast.stemma.agent import begin

        st = Stemma.load(stemma_id)
        st.reopen()
        if st.meta().get("status") == "attached":  # begun in somebody's own session, gone on with here
            begin(st, self._settings)
            st.update_meta(status="aborted")
        if not st.claim():
            return {"error": "running"}
        launch_detached(st, resume=True)
        return {"id": stemma_id}

    def open_stemma(self, stemma_id: str, what: str = "page") -> dict[str, Any]:
        from econoclast.stemma import Stemma

        st = Stemma.load(stemma_id)
        if what == "page":
            st.publish()
        _open(st.path("papers") if what == "papers" else st.path("index.html"))
        return {"ok": True}

    def stemma_papers(self, stemma_id: str) -> list[str]:
        """The downloaded PDFs, ready for the batch form."""
        from econoclast.stemma import Stemma

        st = Stemma.load(stemma_id)
        return [str(st.path("papers", p["file"])) for p in sorted(st.data()["papers"], key=lambda p: -(p.get("year") or 0)) if p.get("file")]

    def _take(self, case: Case, sub: str, path: Any, upload: Any) -> str:
        """Copy a picked file or an uploaded blob into the case; return its case-relative path."""
        dest_dir = case.path(sub)
        if path:
            src = Path(str(path)).expanduser()
            if src.is_file():
                name = _safe(src.name)
                dst = dest_dir / ("input.txt" if sub == "paper" and name.lower() in {"source.txt", "paper.txt"} else name)
                shutil.copy2(src, dst)
                return str(dst.relative_to(case.root))
            if src.is_dir():
                from econoclast.batch import stage_directory

                dst = dest_dir / _safe(src.name)
                stage_directory(src, dst)
                return str(dst.relative_to(case.root))
        if isinstance(upload, dict) and upload.get("b64"):
            name = _safe(str(upload.get("name") or "upload.bin"))
            dst = dest_dir / ("input.txt" if sub == "paper" and name.lower() in {"source.txt", "paper.txt"} else name)
            dst.write_bytes(base64.b64decode(upload["b64"].split(",")[-1]))
            return str(dst.relative_to(case.root))
        return ""

    def resume(self, case_id: str) -> dict[str, Any]:
        """Take up a hunt that stopped before its verdict: same agent session, data back from the vault."""
        from econoclast.sicarius import NoAgent, launch_detached

        case = Case.load(case_id)
        meta = case.meta()
        if meta.get("screen_only") or meta.get("status") == "screened":
            return {"ok": False, "error": "screen_only"}
        if meta.get("status") in ("running", "starting"):
            return {"ok": False, "error": "running"}
        if case.verdict() is not None:
            return {"ok": False, "error": "done"}
        if self._settings.pick_backend(meta.get("backend_used") or meta.get("backend")) is None:
            return {"ok": False, "error": "no_agent"}
        if not case.claim():  # one locked step: a second press finds it starting
            return {"ok": False, "error": "running"}
        try:
            launch_detached(case, resume=True)
        except (NoAgent, OSError):
            case.update_meta(status="failed")
            return {"ok": False, "error": "no_agent"}
        return {"ok": True, "case_id": case.id}

    def abort(self, case_id: str) -> dict[str, Any]:
        from econoclast.sicarius import stop

        stop(Case.load(case_id))
        return {"ok": True}

    def answer_plea(self, case_id: str, plea_id: str, answer: dict[str, Any]) -> dict[str, Any]:
        case = Case.load(case_id)
        a = answer or {}
        files = []
        for path in a.get("files") or []:
            rel = self._take(case, "offerings", path, None)
            if rel:
                files.append(str(case.root / rel))
        for up in a.get("uploads") or []:
            rel = self._take(case, "offerings", None, up)
            if rel:
                files.append(str(case.root / rel))
        case.answer_plea(plea_id, files=files, url=str(a.get("url") or ""), note=str(a.get("note") or ""),
                         declined=bool(a.get("declined")))
        return {"ok": True, "files": [Path(f).name for f in files]}

    def forget(self, case_id: str) -> dict[str, Any]:
        """Delete a finished case folder (asked for explicitly in the archive)."""
        case = Case.load(case_id)
        if case.meta().get("status") in ("running", "starting", "attached"):
            return {"ok": False, "error": "running"}
        trash = home() / ".trash"
        trash.mkdir(exist_ok=True)
        shutil.move(str(case.root), str(trash / case.id))
        return {"ok": True}

    # ------------------------------------------------------------ native
    def pick_file(self, kind: str = "paper") -> str | None:
        if self._window is None:
            return None
        import webview

        types = {
            "paper": ("Papers (*.pdf;*.tex;*.txt;*.md;*.html)", "All files (*.*)"),
            "data": ("Data (" + ";".join(f"*{x}" for x in (*TABLES, ".zip")) + ")", "All files (*.*)"),
        }.get(kind, ("All files (*.*)",))
        dialog = getattr(webview, "FileDialog", None)
        mode = dialog.OPEN if dialog else webview.OPEN_DIALOG
        res = self._window.create_file_dialog(mode, allow_multiple=False, file_types=types)
        return str(res[0]) if res else None

    def reveal(self, case_id: str, rel: str = "") -> dict[str, Any]:
        case = Case.load(case_id)
        target = (case.root / rel) if rel else case.root
        if not target.resolve().is_relative_to(case.root.resolve()):
            return {"ok": False}
        _open(target, reveal=bool(rel))
        return {"ok": True}

    def open_external(self, case_id: str, rel: str) -> dict[str, Any]:
        case = Case.load(case_id)
        target = (case.root / rel).resolve()
        if not target.is_relative_to(case.root.resolve()) or not target.exists():
            return {"ok": False}
        _open(target)
        return {"ok": True}

    def open_pdf(self, case_id: str) -> dict[str, Any]:
        """Open the academic report, typesetting it first for a case from before there was one."""
        case = Case.load(case_id)
        if not case.path("tabula.pdf").is_file():
            from econoclast.case.tabula import write_tabula

            write_tabula(case)
        return self.open_external(case_id, "tabula.pdf")

    def read_artifact(self, case_id: str, rel: str) -> dict[str, Any]:
        case = Case.load(case_id)
        target = (case.root / rel).resolve()
        if not target.is_relative_to(case.root.resolve()):
            return {"ok": False}
        if not target.is_file():
            packed = any(rel == f.get("path") for f in self._vault_files(case))
            return {"ok": False, "packed": packed}
        if target.stat().st_size > 8 * 1024 * 1024:
            return {"ok": False, "error": "too large"}
        data = target.read_bytes()
        if target.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".svg"):
            mime = {"svg": "image/svg+xml", "jpg": "image/jpeg"}.get(target.suffix[1:].lower(),
                                                                      f"image/{target.suffix[1:].lower()}")
            return {"ok": True, "data_url": f"data:{mime};base64,{base64.b64encode(data).decode()}"}
        return {"ok": True, "text": data.decode("utf-8", errors="replace")[:200000]}

    def _vault_files(self, case: Case) -> list[dict]:
        try:
            return json.loads(case.path("vault.json").read_text()).get("files", [])
        except (OSError, json.JSONDecodeError):
            return []

    def unpack(self, case_id: str) -> dict[str, Any]:
        from econoclast.case.vault import unpack

        return {"ok": True, "files": unpack(Case.load(case_id))}

    def demo(self, lang: str = "en") -> dict[str, Any]:
        """The recorded demonstration hunt, in the traveller's language when one was recorded."""
        for name in (f"card-krueger.{lang}.json", "card-krueger.en.json", "card-krueger.zh.json"):
            path = WEB / "demo" / name
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
        return {"events": []}


def _number(value: Any) -> int:
    digits = re.sub(r"\D", "", str(value or ""))
    return int(digits[:6]) if digits else 0


def _safe(name: str) -> str:
    name = re.sub(r"[^\w.\- ]+", "_", name).strip() or "file"
    return name[:120]


def _open(path: Path, reveal: bool = False) -> None:
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path)] if reveal else ["open", str(path)])
    elif os.name == "nt":
        os.startfile(str(path))  # type: ignore[attr-defined]  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(path.parent if reveal else path)])
