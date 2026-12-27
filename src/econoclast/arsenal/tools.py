"""What the Sicarius carries: plain functions over a Case, wrapped as MCP tools in server.py.

Every tool does real work (reading, downloading, estimating) *and* leaves an event in the
case log, which is what moves the figures on the mosaic. Keeping them plain functions
means the tests can call them without an MCP transport.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

from econoclast.arsenal.guidance import GUIDES, focus_checks, station_orders, target_checks
from econoclast.case.audit import CLASSES, claim_review, close_audit, inquiry
from econoclast.case.grounding import artifact_ref, check_quote, paper_version
from econoclast.case.models import Parry, Wound
from econoclast.case.score import compute_fragility, read_odds, rule
from econoclast.case.store import Case
from econoclast.log import get_logger
from econoclast.tesserae.sanitize import locate_quote
from econoclast.world import BLADE_KEYS, FRAUD_KEYS, RULING_KEYS, STATION_KEYS, blade

log = get_logger("arsenal")


class Arsenal:
    def __init__(self, case: Case) -> None:
        self.case = case
        self._paper = None

    # ------------------------------------------------------------ helpers
    def _resolve(self, path: str) -> Path:
        if os.environ.get("ECONOCLAST_CASE_MATERIALS") == "1":
            root = self.case.root.resolve()
            folder = (root / Path(path).expanduser()).resolve()
            if folder.is_dir() and folder.is_relative_to(root):
                return folder
            return self.case.root / artifact_ref(self.case.root, path)["path"]
        p = Path(path).expanduser()
        return p if p.is_absolute() else self.case.root / p

    def _rel(self, p: Path) -> str:
        try:
            return str(p.resolve().relative_to(self.case.root.resolve()))
        except ValueError:
            return str(p)

    def paper(self):  # noqa: ANN201
        if self._paper is None:
            cached = self.case.path("paper", "source.txt")
            if cached.exists():
                self._paper = _load(str(self._resolve(cached.read_text(encoding="utf-8").strip())))
        return self._paper

    # ------------------------------------------------------------- walk
    def proclaim(self, station: str, note: str = "", focus: str = "") -> dict[str, Any]:
        station = station.strip().lower()
        if station not in STATION_KEYS:
            return {"error": f"unknown station {station!r}; use one of {', '.join(STATION_KEYS)}"}
        meta = self.case.meta()
        checks = focus_checks(focus)
        self.case.emit("station", station=station, note=note[:400], focus=list(checks))
        self.case.update_meta(station=station)
        local = os.environ.get("ECONOCLAST_CASE_MATERIALS") == "1" or bool(
            meta.get("case_materials_only") or (meta.get("astra_max") and not meta.get("research")))
        given = {k for e in self.case.events()[:-1] if e["kind"] == "station" for k in e.get("focus") or []}
        if focus.strip().lower().startswith("again"):
            given = set()
        checks = {k: (v if k not in given else "You have this one already. To read it again: focus=\"again " + k + "\".")
                  for k, v in checks.items()}
        return {"station": station, "orders": station_orders(station, local), "checks": checks,
                **({"topics": list(GUIDES)} if focus.strip() and not checks else {})}

    # ------------------------------------------------------------ classis
    def fetch_paper(self, url_or_doi: str) -> dict[str, Any]:
        from econoclast.tesserae.fetch import FetchBlocked, resolve_source

        try:
            source = url_or_doi.strip()
            if re.match(r"^(?:doi:)?10\.\d{4,9}/", source, re.I):
                source = "https://doi.org/" + re.sub(r"(?i)^doi:", "", source)
            elif source.lower().startswith("arxiv:"):
                source = "https://arxiv.org/abs/" + source[6:].strip()
            local = resolve_source(source, cache_dir=str(self.case.path("paper")))
        except FetchBlocked as exc:
            self.case.emit("acquired", what="paper", ok=False, note=str(exc)[:300])
            return {"ok": False, "blocked": True, "message": str(exc)}
        except Exception as exc:  # noqa: BLE001
            self.case.emit("acquired", what="paper", ok=False, note=str(exc)[:300])
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        p = Path(local)
        kind = p.suffix.lower().lstrip(".")
        self.case.emit("acquired", what="paper", ok=True, file=self._rel(p), filetype=kind)
        hint = ("This is the text of a landing page, not the paper: check it, then get the PDF."
                if kind == "txt" else "Now read_paper(path).")
        return {"ok": True, "path": self._rel(p), "kind": kind, "next": hint}

    # -------------------------------------------------------- scriptorium
    def read_paper(self, path: str, detail: bool = False) -> dict[str, Any]:
        from econoclast.bibliotheca.datalinks import find_dataset_links
        from econoclast.tesserae.designs import detect_designs, detect_methods

        src = self._resolve(path)
        # The two generated files must never replace a user-supplied original of the same name.
        if src in (self.case.path("paper", "source.txt"), self.case.path("paper", "paper.txt")):
            return {"error": "Reserved extraction path. Read the original input, not a generated file."}
        paper = _load(str(src))
        version = {**paper_version(paper), "location": self._rel(src)}
        meta = self.case.meta()
        compact = meta.get("audit_protocol") == "adaptive_v1" and not detail
        self._paper = paper
        self.case.path("paper", "source.txt").write_text(str(src), encoding="utf-8")
        self.case.path("paper", "paper.txt").write_bytes(paper.text.encode("utf-8"))
        designs = sorted(detect_designs(paper.text))
        methods = sorted(detect_methods(paper.text))
        links = [{"kind": d.kind, "url": d.url, "context": d.context} for d in find_dataset_links(paper)[:8]]
        injections = paper.meta.get("injection_warnings") or []
        outline = [{"i": i, "name": s.name, "chars": len(s.text)} for i, s in enumerate(paper.sections)]
        # Expanding the outline of the selected edition preserves the target.
        if meta.get("audit_protocol") != "adaptive_v1" or meta.get("paper_version") != version:
            self.case.update_meta(title=paper.title, paper_version=version)
            self.case.emit("intel", about="paper", version=version, title=paper.title, abstract=paper.abstract[:900],
                           designs=designs, methods=methods, n_stats=len(paper.claims),
                           n_tables=len(paper.tables), n_sections=len(paper.sections),
                           n_pages=paper.meta.get("n_pages"), n_chars=len(paper.text),
                           data_links=[link["url"] for link in links], injections=len(injections))
        return {
            "title": paper.title, "version": version,
            "abstract": paper.abstract[:650 if compact else 2000],
            "full_text": "paper/paper.txt",
            "outline": outline[:10] if compact else outline, "section_count": len(outline),
            "designs_detected": designs,
            "methods_detected": methods,
            "n_statistics_extracted": len(paper.claims),
            "sample_statistics": [c.short() for c in paper.claims[:3 if compact else 25]],
            "data_links_in_text": links[:2] if compact else links,
            "hidden_instructions_found": injections,
            "next": "Read paper/paper.txt, then mark_target the headline claim and the number it rests on.",
        }

    def paper_section(self, index: int) -> dict[str, Any]:
        paper = self.paper()
        if paper is None:
            return {"error": "read_paper first"}
        if not 0 <= index < len(paper.sections):
            return {"error": f"index out of range (0..{len(paper.sections) - 1})"}
        s = paper.sections[index]
        return {"name": s.name, "text": s.text[:30000]}

    def mark_target(self, claim: str, design: str = "", table: str = "", coefficient: float | None = None,
                    std_error: float | None = None, outcome: str = "", treatment: str = "",
                    sample: str = "", estimator: str = "", data_availability: str = "",
                    paper_title: str = "", decisive_test: str = "", focus: str = "") -> dict[str, Any]:
        if not claim.strip():
            return {"error": "Specify a testable claim"}
        checks = focus_checks(focus, design, estimator)
        if paper_title.strip():
            self.case.update_meta(title=paper_title.strip()[:300])
        tgt = {k: v for k, v in {
            "claim": claim, "paper_title": paper_title.strip(), "design": design, "table": table, "coefficient": coefficient,
            "std_error": std_error, "outcome": outcome, "treatment": treatment, "sample": sample,
            "estimator": estimator, "data_availability": data_availability,
            "decisive_test": decisive_test[:800], "focus": ",".join(checks)}.items() if v not in ("", None)}
        request = self.case.meta().get("claim") or ""
        checks = target_checks(checks, data_availability, request, claim, table, decisive_test)
        if checks:
            tgt["focus"] = ",".join(checks)
        previous = next((e for e in reversed(self.case.events()) if e.get("about") in ("paper", "target")), {})
        repeated = (previous.get("about") == "target" and
                    {k: v for k, v in previous.items() if k not in ("kind", "ts", "seq", "about")} == tgt)
        if not repeated:
            self.case.emit("intel", about="target", **tgt)
            self.case.update_meta(target=claim[:300])
        return {"recorded": True, "target": tgt, "checks": checks, "reused": repeated}

    def verify_quote(self, quote: str) -> dict[str, Any]:
        paper = self.paper()
        if paper is None:
            return {"error": "read_paper first"}
        out = check_quote(paper, quote, self.case.meta().get("paper_version", {}), root=self.case.root)
        if out.get("reason") == "not_found":
            out["closest"] = _closest(paper.text, quote)
            out["source"] = "paper/paper.txt"
        return out

    def abacus(self, cells: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        from econoclast.tesserae.abacus import check, from_cells
        from econoclast.tesserae.identities import table_checks

        if cells:  # the agent read the table; only the arithmetic is left
            claims, computed = from_cells(cells)
            flags = check(claims)
            self._save("abacus_cells.json", {"cells": cells, "computed": computed, "flags": flags})
            self.case.emit("intel", about="abacus", n_checked=len(cells), n_flags=len(flags))
            return {"checked": len(cells), "computed": computed, "flags": flags, "artifact": "out/abacus_cells.json",
                    "next": "A number that cannot exist is an abacus wound. Several bent the same way point to falsum."}

        paper = self.paper()
        if paper is None:
            return {"error": "read_paper first"}
        flags = check(paper.claims)
        identities = table_checks(paper.text)
        for item in identities:
            if item["inconsistent"]:
                flags.append({**item, "issue": f"Check {item['test']} against the original cells and rounding.",
                              "hint": "medium"})
        result = {"checked": len(paper.claims), "identities": identities, "flags": flags,
                  "version": self.case.meta().get("paper_version")}
        self._save("abacus.json", result)
        self.case.emit("intel", about="abacus", n_checked=len(paper.claims), n_flags=len(flags))
        return {"checked": len(paper.claims), "table_checks": len(identities), "flags": flags[:40],
                "artifact": "out/abacus.json",
                "next": "This is the program's own reading of the page, and layouts fool it. Read the tables yourself, then hand "
                        "over the cells that matter: abacus(cells=[...]). A number that cannot exist is an abacus "
                        "wound. Several bent the same way point to falsum."}

    # ----------------------------------------------------- integrity (falsum, fucus, palimpsestus)
    def forensics_paper(self) -> dict[str, Any]:
        from econoclast.tesserae.forensics import abstract_numbers, scan

        paper = self.paper()
        if paper is None:
            return {"error": "read_paper first"}
        res = scan(paper.claims, paper.text)
        spot = locate_quote(paper.text, paper.abstract) if paper.abstract else {"found": False}
        if spot["found"]:
            res["abstract_numbers"] = abstract_numbers(paper.abstract, paper.text[:spot["start_char"]] + paper.text[spot["end_char"]:])
        else:
            res["abstract_numbers"] = {"ran": False, "reason": "no abstract recognised: check its numbers against the tables yourself",
                                       "not_in_body": []}
        self._save("forensics_paper.json", res)
        self.case.emit("intel", about="forensics", scope="paper", n_flags=len(res["flags"]),
                       tests=[f["test"] for f in res["flags"]],
                       abstract_missing=len(res["abstract_numbers"]["not_in_body"]))
        res["artifact"] = "out/forensics_paper.json"
        res["next"] = ("Go to the table behind each flag. Ask who gains from the number as printed and what an honest "
                       "table would show, then record falsum or fucus.")
        return res

    def forensics_data(self, path: str, treatment: str = "", covariates: list[str] | None = None,
                       id_columns: list[str] | None = None, columns: list[str] | None = None,
                       outcome: str = "") -> dict[str, Any]:
        from econoclast.viae.forensics import scan
        from econoclast.viae.io import load_table

        p = self._resolve(path)
        try:
            df = load_table(str(p))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        res = scan(df, treatment=treatment, covariates=covariates or [], id_cols=id_columns or [],
                   columns=columns)
        from econoclast.case.evidence import spell
        from econoclast.viae.seeds import scan as replay
        from econoclast.viae.tampering import scan as tampering

        found = tampering(df, treatment=treatment, outcome=outcome, id_cols=id_columns or [], path=p)
        tapes = replay(df, treatment=treatment, id_cols=id_columns or [], path=p)
        weight = {"high": 0, "medium": 1, "low": 2}
        res["flags"] = sorted([*tapes["flags"], *found["flags"], *res["flags"]], key=lambda f: weight.get(f["hint"], 3))
        res["workbook"] = found["workbook"]
        for m in (m for f in res["flags"] for m in f.get("marks", [])):
            m["rows"] = spell(m["rows"], most=0)
        name = f"forensics_data_{p.stem}.json"
        self._save(name, res)  # with every cell a flag points to: mark_evidence takes them from here
        res["flags"] = [{k: v for k, v in f.items() if k not in ("marks", "beside", "beside_column")} for f in res["flags"]]
        self.case.emit("intel", about="forensics", scope="data", file=self._rel(p), n_flags=len(res["flags"]),
                       tests=[f["test"] for f in res["flags"]])
        res["artifact"] = f"out/{name}"
        res["next"] = ("Open the rows behind every flag. Rerun the headline estimate without them: when the result "
                       "lives in those rows, that is falsum, and you name the act. mark_evidence colours them in the authors' "
                       "own table." if res["flags"] else
                       "Nothing flagged. How much is that worth here? plant_fakes forges copies of this very file and shows what "
                       "these screens would have missed.")
        return res

    def plant_fakes(self, path: str, treatment: str = "", outcome: str = "", id_columns: list[str] | None = None,
                    seconds: float = 90) -> dict[str, Any]:
        """What the screens could and could not have seen in this very file."""
        from econoclast.viae.io import load_table
        from econoclast.viae.planting import limits
        from econoclast.world import PLANTS

        p = self._resolve(path)
        try:
            res = limits(load_table(str(p)), treatment=treatment, outcome=outcome, id_cols=id_columns or [],
                         seconds=max(10, min(float(seconds), 600)))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        for f in res["forgeries"]:
            f["what"] = PLANTS.get(f["forgery"], (f["forgery"], ""))[0]
        name = f"plant_fakes_{p.stem}.json"
        self._save(name, res)
        tried = [f for f in res["forgeries"] if f["status"] == "tested"]
        keep = ("forgery", "seen_from", "hidden", "largest_tried", "hidden_moves_headline_by_se")
        self.case.emit("intel", about="planted", file=self._rel(p), rows=res["rows"], n_tried=len(tried),
                       n_seen=sum(f["seen_from"] is not None for f in tried),
                       forgeries=[{k: f[k] for k in keep if k in f} for f in tried])
        res["artifact"] = f"out/{name}"
        res["next"] = ("A forgery that shows from a few rows on, and was not there, is one you can rule out: say so in fraud_reasons, with the "
                       "number of rows. One this file hides is still possible, and hidden_moves_headline_by_se says what it could "
                       "have bought. Go after those another way: an earlier version, an official source, the raw survey, a test of your own.")
        return res

    def mark_evidence(self, path: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
        """The authors' own table, with the rows behind each finding in colour."""
        from econoclast.case import evidence
        from econoclast.viae.io import load_table
        from econoclast.world import SCREENS

        p = self._resolve(path)
        try:
            df = load_table(str(p))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        zh = self.case.meta().get("lang") == "zh"
        source = p if p.exists() else Path(str(p).rpartition("#")[0])
        saved = self.case.path("out", f"forensics_data_{p.stem}.json")
        flags = json.loads(saved.read_text(encoding="utf-8"))["flags"] if saved.is_file() else []
        flags = [f for f in flags if f.get("marks")]
        wanted: list[dict[str, Any]] = []
        for f in findings:
            title, test = str(f.get("title") or "").strip(), str(f.get("test") or "").strip()
            if test:
                same = [x for x in flags if x["test"] == test]
                if not same:
                    return {"ok": False, "message": f"No rows on record for {test!r}. Tests with rows for this file: "
                                                    f"{', '.join(sorted({x['test'] for x in flags})) or 'none, run forensics_data on it first'}."}
                wanted += [{"title": title or (SCREENS[test][1] if zh and test in SCREENS else x["issue"]),
                            "marks": [{**m, "rows": evidence.rows_of(m["rows"])} for m in x["marks"]],
                            "beside": x.get("beside"), "beside_column": x.get("beside_column") or {}} for x in same]
                continue
            rows = evidence.rows_of(f.get("rows"))
            beside = {str(k): (v if isinstance(v, dict) else dict(zip(rows, v, strict=False))) for k, v in (f.get("beside") or {}).items()}
            wanted.append({"title": title or "Finding", "beside": beside,
                           "marks": [{"rows": rows, "columns": [str(c) for c in f.get("columns") or []], "note": f.get("note") or title}]})
        if not any(m["rows"] for f in wanted for m in f["marks"]):
            return {"ok": False, "message": "Give each finding the rows it rests on: {title, rows: \"300-319, 355\", columns: [...], note}, "
                                            "or {title, test} for a flag forensics_data raised."}
        name = "marked_" + re.sub(r"[^\w.-]+", "_", p.stem) + ".xlsx"
        done = evidence.mark(source, df, wanted, self.case.path("out", name), zh=zh)
        self.case.emit("intel", about="evidence", file=f"out/{name}", source=self._rel(source), rows=done["marked_rows"],
                       findings=[f["title"][:200] for f in wanted])
        return {"ok": True, "file": f"out/{name}", **done,
                "next": "Cite this file among the artifacts of the wound it supports. The report links to it."}

    def table_forensics(self, locator: str, **cells: Any) -> dict[str, Any]:
        """No data needed: whether the printed cells can all be true, and whether chance would print them."""
        from econoclast.tesserae.ledger import check

        res = {"locator": locator, "cells": {k: v for k, v in cells.items() if v}, **check(**cells)}
        if not res["ran"]:
            return {"error": "Give at least one set of cells: summary_rows, percentages, totals, groups with pooled, "
                             "balance_rows or independent_estimates."}
        n = len(list(self.case.path("out").glob("ledger_*.json"))) + 1
        res["artifact"] = f"out/ledger_{n:02d}.json"
        self._save(f"ledger_{n:02d}.json", res)
        self.case.emit("intel", about="forensics", scope="table", file=locator, n_flags=len(res["flags"]),
                       tests=[f["test"] for f in res["flags"]])
        res["next"] = ("Find who gains from each impossible cell. One stray slip is an error; several that all help the "
                       "headline are the forger's hand." if res["flags"] else
                       "These cells hold. Try the next table, then hold its numbers against official statistics.")
        return res

    def match_source(self, path: str, other: str, other_label: str = "") -> dict[str, Any]:
        """Whether this paper, or its data, was taken from another source."""
        from econoclast.tesserae import matching

        a, b = self._resolve(path), self._resolve(other)
        papers = {".pdf", ".tex", ".html", ".htm", ".md"}
        plain = {p for p in (a, b) if p.suffix.lower() == ".txt"}
        try:
            if a.suffix.lower() in papers or b.suffix.lower() in papers or plain == {a, b}:
                res = matching.texts(*(_load(str(p)).text if p.suffix.lower() in papers - {".md"}
                                       else p.read_text(encoding="utf-8", errors="replace") for p in (a, b)))
            else:
                from econoclast.viae.io import load_table

                res = matching.tables(load_table(str(a)), load_table(str(b)))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        label = other_label or b.name
        n = len(list(self.case.path("out").glob("match_*.json"))) + 1
        res = {"path": self._rel(a), "other": label, **res, "artifact": f"out/match_{n:02d}.json"}
        self._save(f"match_{n:02d}.json", res)
        self.case.emit("intel", about="match", source=label, hits=res["hits"], what=res["kind"])
        res["next"] = ("Read the matches side by side. Same authors or a cited source can explain them, and waves of one panel ought "
                       "to match; a source the paper never names cannot. That is falsum with act_status copying." if res["hits"] else
                       "Nothing shared with this one. Search the paper's rarest numbers and phrases for the next candidate.")
        return res

    def audit_selection(self, path: str, unit: str, used: list[str], outcome: str, treatment: str,
                        controls: list[str] | None = None, time: str = "", unit_effects: bool = False,
                        time_effects: bool = False, claimed_sign: int = 0) -> dict[str, Any]:
        """Put the countries, years or firms the authors left out back in."""
        from econoclast.viae.io import load_table
        from econoclast.viae.selection import audit_selection

        p = self._resolve(path)
        try:
            res = audit_selection(load_table(str(p)), unit, used, outcome, treatment, controls, time, unit_effects,
                                  time_effects, claimed_sign)
        except Exception as exc:  # noqa: BLE001
            return {"ran": False, "reason": f"{type(exc).__name__}: {exc}"}
        if not res["ran"]:
            return res
        self._save("selection.json", res)
        self.case.emit("intel", about="selection", unit=unit, used=res["used"]["units"],
                       available=res["everything_available"]["units"], suspect=res["suspect"],
                       share=res["share_of_random_samples_at_least_as_favourable"],
                       estimates={k: res[k] for k in ("used", "everything_available", "left_out") if res[k]})
        res["artifact"] = "out/selection.json"
        res["next"] = ("Read what the paper says about each unit it left out. No reason given, and the result needs them "
                       "gone: canistrum, act_status omission, with the re-estimate as the artifact." if res["suspect"] else
                       "The choice of sample does not carry the result. Try the years, then the variables.")
        return res

    def compare_versions(self, earlier: str, later: str, earlier_label: str = "earlier",
                         later_label: str = "later") -> dict[str, Any]:
        from econoclast.tesserae.versions import compare

        try:
            manifest = [artifact_ref(self.case.root, src) for src in (earlier, later)]
        except ValueError as exc:
            return {"error": str(exc)}
        texts = []
        for src in (earlier, later):
            p = self._resolve(src)
            if p.suffix.lower() in (".pdf", ".tex", ".html", ".htm") or not p.suffix:
                texts.append(_load(str(p)).text)
            else:
                texts.append(p.read_text(encoding="utf-8", errors="replace"))
        res = compare(texts[0], texts[1], old_label=earlier_label, new_label=later_label)
        res.update(manifest=manifest, identical_text=texts[0] == texts[1])
        self._save("versions.json", res)
        self.case.emit("intel", about="versions", manifest=manifest, earlier=earlier_label, later=later_label,
                       rewritten=len(res["rewritten"]), removed=len(res["removed"]), added=len(res["added"]),
                       estimates_changed=len(res["estimates_only_in_old"]))
        res["artifact"] = "out/versions.json"
        res["next"] = ("Look for the switch that made the headline: a new primary outcome, a vanished null, a new "
                       "sample cut, a hypothesis that arrived after the result. Record palimpsestus.")
        return res

    def audit_code(self, folder: str = "data") -> dict[str, Any]:
        from econoclast.bibliotheca.codeaudit import audit

        res = audit(self._resolve(folder))
        self._save("code_audit.json", res)
        self.case.emit("intel", about="code", n_files=res["n_files"], n_steps=len(res["steps"]),
                       by_kind=res["by_kind"])
        res["artifact"] = "out/code_audit.json"
        res["next"] = ("Rerun the headline without each step the paper never mentions. A silent step that carries the "
                       "result is a speculum wound quoting the code line.")
        return res

    def _save(self, name: str, obj: Any) -> None:
        self.case.path("out").mkdir(exist_ok=True)
        self.case.path("out", name).write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                                               encoding="utf-8")

    # ------------------------------------------------------- bibliotheca
    def search_literature(self, query: str, limit: int = 8) -> dict[str, Any]:
        from econoclast.bibliotheca.literature import LiteratureSearcher

        refs = LiteratureSearcher().search(query, limit=max(1, min(limit, 20)))
        self.case.emit("intel", about="literature", query=query[:200], n=len(refs))
        return {"results": [{"title": r.title, "authors": r.authors[:4], "year": r.year,
                             "venue": r.venue, "doi": r.doi, "url": r.url, "citations": r.citations,
                             "abstract": r.abstract[:700]} for r in refs]}

    def check_references(self, limit: int = 30, references: list[str] | None = None) -> dict[str, Any]:
        from econoclast.tesserae.references import extract_references, verify_references

        paper = self.paper()
        if paper is None:
            return {"error": "read_paper first"}
        refs = [str(r) for r in references or []] or paper.references or extract_references(paper)
        checks = verify_references(refs, max_refs=max(1, min(limit, 60)))
        if not refs:
            self.case.emit("intel", about="references", n=0, unresolved=0)
            return {"checked": 0, "unresolved": [], "next": "No entries were recognised in this paper's reference list, so nothing was "
                    "checked. Read the list in paper/paper.txt and pass it in: check_references(references=[...])."}
        bad = [c for c in checks if not c.resolved]
        self.case.emit("intel", about="references", n=len(checks), unresolved=len(bad))
        return {"checked": len(checks),
                "unresolved": [{"reference": c.text[:300], "best_match": c.matched_title, "score": c.score,
                                "reason": c.reason} for c in bad[:25]],
                "next": "Search each unresolved title. A reference that exists nowhere was invented: that is falsum. "
                        "For the ones that exist, check that they say what the paper claims."}

    # -------------------------------------------------------------- forum
    def field_notes(self, field: str, setting: str, actors: list[str] | None = None,
                    claimed_mechanism: str = "", real_mechanism: str = "", institutions: str = "",
                    magnitudes: str = "", theory: str = "", theory_assumptions: list[str] | None = None,
                    rival_explanations: list[str] | None = None, sources: list[str] | None = None) -> dict[str, Any]:
        notes = {"field": field.strip(), "setting": setting.strip(), "actors": list(actors or []),
                 "claimed_mechanism": claimed_mechanism.strip(), "real_mechanism": real_mechanism.strip(),
                 "institutions": institutions.strip(), "magnitudes": magnitudes.strip(), "theory": theory.strip(),
                 "theory_assumptions": list(theory_assumptions or []),
                 "rival_explanations": list(rival_explanations or []), "sources": list(sources or [])}
        d = self.case.path("notes")
        d.mkdir(exist_ok=True)
        (d / "field.json").write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")
        md = [f"# {notes['field']}", "", notes["setting"], ""]
        for key, title in (("claimed_mechanism", "Mechanism the paper claims"), ("real_mechanism",
                           "How the real actors behave"), ("institutions", "Institutions and timing"),
                           ("magnitudes", "Magnitudes"), ("theory", "Theory")):
            if notes[key]:
                md += [f"## {title}", "", notes[key], ""]
        for key, title in (("actors", "Actors"), ("theory_assumptions", "Theory's key assumptions"),
                           ("rival_explanations", "Rival explanations"), ("sources", "Sources")):
            if notes[key]:
                md += [f"## {title}", ""] + [f"- {x}" for x in notes[key]] + [""]
        (d / "field.md").write_text("\n".join(md), encoding="utf-8")
        self.case.emit("intel", about="field", field=notes["field"], setting=notes["setting"][:300],
                       actors=notes["actors"][:8], rivals=len(notes["rival_explanations"]),
                       n_sources=len(notes["sources"]))
        return {"recorded": "notes/field.md",
                "next": "Test the strongest rival explanation."}

    def novacula(self, data: str, outcome: str, simple_terms: list[str], extra_terms: list[str],
                 cluster: str = "", folds: int = 5) -> dict[str, Any]:
        """Occam's razor on the data: what does the paper's extra machinery buy over the plain model?"""
        from econoclast.viae.razor import compare_models

        try:
            res = compare_models(str(self._resolve(data)), outcome, simple_terms, extra_terms,
                                 cluster=cluster, folds=folds)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        self._save("novacula.json", res)
        self.case.emit("intel", about="razor", verdict=res["verdict"], extra=len(extra_terms),
                       delta_bic=res["delta_bic"], cv_gain=res["cv_rmse_gain"])
        res["artifact"] = "out/novacula.json"
        res["next"] = ("If the extra terms add little (BIC prefers the plain model, no out-of-sample gain), the "
                       "theory's machinery is not doing work: a novacula computation wound citing the artifact. "
                       "If they earn their keep, parry novacula.")
        return res

    # ------------------------------------------------------------ horreum
    def find_data_links(self) -> dict[str, Any]:
        from econoclast.bibliotheca.datalinks import find_dataset_links

        paper = self.paper()
        if paper is None:
            return {"error": "read_paper first"}
        links = find_dataset_links(paper)
        return {"links": [{"kind": d.kind, "ref": d.ref, "url": d.url, "context": d.context,
                           "needs_login": not d.supported} for d in links[:12]]}

    def fetch_dataset(self, url: str) -> dict[str, Any]:
        from econoclast.bibliotheca.acquire import acquire_dataset, tabular_files
        from econoclast.bibliotheca.datalinks import DataLink, classify_url

        kind, ref = classify_url(url)
        link = DataLink(kind=kind, ref=ref, url=url, supported=kind != "icpsr")
        try:
            dest = self.case.path("data", "bundle-" + uuid.uuid4().hex)
            if dest.parent.is_symlink():
                raise ValueError("Download directory is linked")
            files = acquire_dataset(link, dest)
            if not files:
                raise ValueError("No files retrieved from this source")
        except Exception as exc:  # noqa: BLE001
            self.case.emit("acquired", what="data", ok=False, url=url, note=str(exc)[:300])
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}",
                    "next": "Try the browser, curl with cookies, the authors' pages, or another repository."}
        tables = tabular_files(files)
        bundle = self._rel(dest)
        self.case.emit("acquired", what="data", ok=True, url=url, n_files=len(files), bundle=bundle,
                       tables=[self._rel(t) for t in tables[:12]])
        return {"ok": True, "bundle": bundle, "files": [self._rel(f) for f in files[:80]],
                "scripts": [self._rel(f) for f in files if f.suffix.lower() in (".py", ".sh", ".r")],
                "tables": [self._rel(t) for t in tables[:30]], "n_files": len(files)}

    def public_series(self, source: str, series: str, countries: str = "all", start: str = "",
                      end: str = "") -> dict[str, Any]:
        from econoclast.bibliotheca.public import fred_series, worldbank_indicator

        dest = self.case.path("data", "public")
        try:
            if source.lower() == "fred":
                out = fred_series(series, dest, start=start, end=end)
            elif source.lower() in ("worldbank", "world_bank", "wb"):
                out = worldbank_indicator(series, dest, countries=countries, start=start, end=end)
            else:
                return {"ok": False, "message": "source must be 'fred' or 'worldbank'"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        self.case.emit("acquired", what="data", ok=True, url=f"{source}:{series}", n_files=1,
                       tables=[self._rel(out)])
        return {"ok": True, "path": self._rel(out)}

    def inspect_dataset(self, path: str, include_rows: bool = False) -> dict[str, Any]:
        from econoclast.viae.io import labels as labels_of
        from econoclast.viae.io import load_table

        p = self._resolve(path)
        try:
            df = load_table(str(p))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}
        cols = []
        for c in list(df.columns)[:120]:
            s = df[c]
            entry: dict[str, Any] = {"name": str(c), "dtype": str(s.dtype),
                                     "missing": round(float(s.isna().mean()), 3),
                                     "unique": int(s.nunique(dropna=True))}
            if include_rows and entry["unique"] <= 12:
                entry["values"] = [str(v) for v in s.dropna().unique()[:12]]
            elif str(s.dtype).startswith(("int", "float")):
                d = s.describe()
                entry.update({"mean": _f(d.get("mean")), "min": _f(d.get("min")), "max": _f(d.get("max"))})
            cols.append(entry)
        try:
            labels = labels_of(str(p))
        except Exception:  # noqa: BLE001
            labels = {}
        self.case.emit("intel", about="dataset", file=self._rel(p), rows=int(len(df)), cols=int(df.shape[1]))
        return {"ok": True, "path": self._rel(p), "rows": int(len(df)), "n_columns": int(df.shape[1]),
                "columns": cols, "variable_labels": dict(list(labels.items())[:120]),
                **({"unread": df.attrs["unread"]} if df.attrs.get("unread") else {}),
                "head": df.head(5).to_dict(orient="records") if include_rows else []}

    # ------------------------------------------------------------ fabrica
    def fabrica_build(self, extra_packages: list[str] | None = None) -> dict[str, Any]:
        from econoclast import fabrica

        self.case.emit("forge", step="build", status="start", extra=extra_packages or [])
        res = fabrica.build(extra_packages)
        self.case.emit("forge", step="build", status="done", ok=res["ready"], seconds=res["seconds"],
                       missing=res["missing"])
        res["how_to_run"] = ("Write scripts under code/ and run them with fabrica_run('code/x.py'), or "
                             f"directly with {res['python']}.")
        return res

    def fabrica_run(self, script: str, timeout_sec: int = 900, args: list[str] | None = None) -> dict[str, Any]:
        from econoclast import fabrica

        try:
            script_record = artifact_ref(self.case.root, script)
        except ValueError as exc:
            return {"ok": False, "message": str(exc)}
        script = script_record["path"]
        self.case.emit("forge", step="run", status="start", script=script, script_record=script_record)
        res: dict[str, Any] = {"ok": False}
        try:
            res = fabrica.run_script(script, cwd=self.case.root, timeout=float(timeout_sec), args=args)
            return res
        finally:  # the hammer on the wall stops whatever happened
            self.case.emit("forge", step="run", status="done", script=script, ok=res.get("ok", False), script_record=script_record,
                           seconds=res.get("seconds"), new_files=res.get("new_files", [])[:10])

    def instruments(self) -> dict[str, Any]:
        """What the agent's scripts can import, and what earlier hunts left on the shelf."""
        from econoclast import fabrica
        from econoclast.fabrica import kernel

        return {"forged": kernel.kept(), "built_in": kernel.built_in(), "python": str(fabrica.python_path()),
                "source": str(kernel.lib() / "econoclast"),
                "how": "Import these from any script you run with fabrica_run, read their source, change them, or write what is missing. "
                       "Read a forged instrument before you rely on it."}

    def keep_instrument(self, script: str, name: str, purpose: str, trial: str = "") -> dict[str, Any]:
        from econoclast.fabrica import kernel

        try:
            source, check = (artifact_ref(self.case.root, x) if x else None for x in (script, trial))
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        assert source is not None
        res = kernel.keep(self._resolve(source["path"]), name, purpose, case=self.case.id, cwd=self.case.root,
                          check=self._resolve(check["path"]) if check else None)
        if res["ok"]:
            self.case.emit("forge", step="keep", status="done", name=res["name"], purpose=res["purpose"], ok=res["trial"] != "failed",
                           trial=res["trial"], script=source["path"])
            res["next"] = {"passed": "On the shelf for every later hunt.",
                           "failed": "On the shelf, marked as failing its trial. Fix it and keep it again under the same name.",
                           "none": "On the shelf, untried. A trial on a simulated fake and a simulated honest dataset tells the next hunt "
                                   "how far to trust it."}[res["trial"]]
        return res

    def reproduce(self, what: str, paper_value: float, reproduced_value: float,
                  paper_se: float | None = None, reproduced_se: float | None = None,
                  script: str = "", note: str = "", inputs: list[str] | None = None, output: str = "",
                  command: str = "", environment: str = "", seed: str = "", tolerance: float | None = None) -> dict[str, Any]:
        numbers = (paper_value, reproduced_value, paper_se, reproduced_se, tolerance)
        if any(v is not None and not math.isfinite(v) for v in numbers) or min(paper_se or 0, reproduced_se or 0, tolerance or 0) < 0:
            return {"error": "Use finite values, nonnegative SEs and absolute tolerance."}
        manifest, missing = self._evidence([f for f in [script, *(inputs or []), output] if f])
        gap = reproduced_value - paper_value
        rel = abs(gap / paper_value) if paper_value else None
        same_sign = (paper_value > 0) == (reproduced_value > 0) and (paper_value < 0) == (reproduced_value < 0)
        # Explicit precision overrides the legacy relative heuristic. Counts default to exact.
        exact = tolerance is not None or all(float(x).is_integer() for x in (paper_value, reproduced_value))
        if abs(gap) <= (tolerance or 0) or (not exact and rel is not None and rel <= 0.02):
            verdict = "match"
        elif not exact and rel is not None and rel <= 0.15 and same_sign:
            verdict = "close"
        else:
            verdict = "mismatch"
        ran_as = {script, manifest[0]["path"] if manifest else ""} - {""}
        runs = [e for e in self.case.events() if e["kind"] == "forge" and e.get("step") == "run"
                and e.get("status") == "done" and script and ran_as & {e.get("script"), e.get("alias")}]
        ran = bool(runs and runs[-1]["ok"])
        rec = {"what": what, "paper_value": paper_value, "reproduced_value": reproduced_value,
               "paper_se": paper_se, "reproduced_se": reproduced_se, "relative_gap": rel,
               "same_sign": same_sign, "verdict": verdict, "script": script, "note": note[:400],
               "absolute_gap": abs(gap), "tolerance": tolerance, "inputs": inputs or [], "output": output,
               "command": command, "environment": environment, "seed": seed, "manifest": manifest,
               "script_run_observed": ran,
               "missing": missing}
        self.case.emit("speculum", **rec)
        if empty := [f["path"] for f in manifest if f.get("bytes") == 0]:
            rec["warning"] = f"Empty file(s), so this proves nothing yet: {', '.join(empty)}"
        rec["next"] = ("The paper's own data does not give the paper's number. Find the row, filter or edit that does, "
                       "then record speculum, or falsum when the data was changed. If the text or another table prints your number, "
                       "or two digits changed places, it is a misprint: abacus, low, decision error." if verdict == "mismatch" else
                       "It reproduces: this file gives this number. Tampered and invented data do that too, so now ask whether the file "
                       "is real: forensics_data, then mille_viae.")
        return rec

    # --------------------------------------------------------------- aula
    def mille_viae(self, spec: dict[str, Any]) -> dict[str, Any]:
        from econoclast.viae import SpecConfig, run_replication, viae_wounds
        from econoclast.viae.models import SpecCurve
        from econoclast.viae.plot import plot_spec_curve

        spec = dict(spec)
        try:
            dataset = artifact_ref(self.case.root, spec.get("data", ""))
        except ValueError as exc:
            return {"ok": False, "message": str(exc)}
        spec["data"] = str(self._resolve(dataset["path"]))
        own = str(spec.get("estimator") or "").endswith(".py")
        script_ref = None
        if own:
            try:
                script_ref, spec["estimator"] = self._own_script(spec["estimator"])
            except ValueError as exc:
                return {"ok": False, "message": str(exc)}
        self.case.emit("viae", status="start", outcome=spec.get("outcome"), treatment=spec.get("treatment"))
        try:
            cfg = SpecConfig.from_dict(spec)
            result = self._own_roads(spec) if own else run_replication(cfg)
            result["input"] = dataset
        except Exception as exc:  # noqa: BLE001
            self.case.emit("viae", status="failed", note=str(exc)[:300])
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}",
                    "next": "Fix the spec (column names, filters) and call mille_viae again."}
        out_dir = self.case.path("out")
        (out_dir / "viae.json").write_text(json.dumps(result, default=str, indent=1), encoding="utf-8")
        curve = SpecCurve.from_dict(result["spec_curve"])
        png = plot_spec_curve(curve, str(out_dir / "spec_curve.png"), zh=self.case.meta().get("lang") == "zh")
        wounds = viae_wounds(result, artifact="out/viae.json")
        manifest = [dataset, *([script_ref] if script_ref else []), artifact_ref(self.case.root, "out/viae.json")]
        theirs = self.case.meta().get("lang") == "zh"  # the report is in Chinese: the agent writes these itself
        for w in wounds if not theirs else []:
            w.data = {**w.data, "manifest": manifest, "version": self.case.meta().get("paper_version")}
            self._record(w, verified=True)
        summary = result["spec_curve"]["summary"]
        points = sorted(result["spec_curve"]["results"], key=lambda r: r["coef"])
        step = max(1, len(points) // 400)
        pts = [{"c": r["coef"], "se": r["se"], "p": r["p"]} for r in points[::step]]
        pref = result["spec_curve"].get("preferred") or {}
        design = {k: v for k, v in result.items() if k != "spec_curve"}
        if png and self.case.meta().get("audit_protocol") == "adaptive_v1":
            manifest.append(artifact_ref(self.case.root, "out/spec_curve.png"))
        self.case.emit("viae", status="done", manifest=manifest, summary=summary, points=pts, plot_written=bool(png),
                       preferred={"c": pref.get("coef"), "se": pref.get("se"), "p": pref.get("p")},
                       design_checks=sorted(design), n_wounds=len(wounds))
        return {"ok": True, "summary": summary, "design_checks": _brief_design(design),
                "plot": self._rel(Path(png)) if png else None,
                "wounds_recorded": [] if theirs else [w.title for w in wounds],
                **({"findings": [{"blade": w.blade, "severity": w.severity, "title": w.title, "detail": w.detail} for w in wounds],
                    "record": "Nothing is on record yet. inflict_wound what holds, in Chinese, with artifacts=[\"out/viae.json\"]."}
                   if theirs and wounds else {}),
                "next": "Compare the paper's road with its neighbours. When only that road works, the authors picked it."
                        + (" The wound above is yours to judge: when the paper itself admits this, record it again under the same "
                           "title with a lower severity." if wounds and not theirs else "")}

    def _own_script(self, name: str) -> tuple[dict | None, str]:
        """The agent's estimator, from this case or from the shelf of forged instruments."""
        from econoclast.fabrica import kernel

        if self.case.meta().get("case_materials_only"):
            raise ValueError("This hunt keeps your code inside its own sandbox. Call run_multiverse(SpecConfig(...), fit=fit) from "
                             "econoclast.viae in a script of yours, and give its output file to inflict_wound.")
        if name.startswith("forged/") and (shelf := kernel.forged() / Path(name).name).is_file():
            return None, str(shelf)
        ref = artifact_ref(self.case.root, name)
        return ref, str(self._resolve(ref["path"]))

    def _own_roads(self, spec: dict[str, Any]) -> dict[str, Any]:
        """The thousand roads with the agent's estimator, run in the workshop."""
        from econoclast import fabrica
        from econoclast.fabrica import kernel

        plan, answer = self.case.path("out", "viae_spec.json"), self.case.path("out", "viae.json")
        plan.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        answer.unlink(missing_ok=True)
        if not fabrica.python_path().exists():
            fabrica.build()
        kernel.install(fabrica.venv_dir())
        res = fabrica.run_script(kernel.lib() / "econoclast" / "fabrica" / "roads.py", cwd=self.case.root,
                                 args=[str(plan), str(answer)], timeout=3600)
        if not res["ok"] or not answer.exists():
            raise RuntimeError((res.get("error") or res.get("stderr_tail") or "it stopped without a result")[-900:])
        return json.loads(answer.read_text(encoding="utf-8"))

    def _evidence(self, paths: list[str] | None) -> tuple[list[dict], list[str]]:
        """The files that exist, with their sizes, and the names of those that do not."""
        found, missing = [], []
        for path in paths or []:
            try:
                if (folder := self._resolve(path)).is_dir():
                    found.append({"path": self._rel(folder), "bytes": sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())})
                    continue
                found.append(artifact_ref(self.case.root, path))
            except (ValueError, OSError):
                missing.append(str(path))
        return found, missing

    def review_claim(self, track: str, axes: dict, alternative: str = "", falsifier: str = "", uncertainty: str = "",
                     reconciliation: str = "", quote: str = "", sources: list[dict] | None = None,
                     review_mode: str = "single", reviews: list[dict] | None = None) -> dict:
        review = claim_review(self.case, track, axes, alternative, falsifier, uncertainty, sources or [],
                              review_mode, reviews or [], reconciliation,
                              self.verify_quote(quote) if quote else {}, quote)
        self.case.emit("intel", about="claim_review", review=review)
        return {"recorded": True, "sources_found": sum(s["found"] for s in review["sources"]),
                "review_mode": review_mode}

    def inflict_wound(self, blade_key: str, title: str, severity: str, detail: str,
                      confidence: float = 0.6, quote: str = "", location: str = "", remedy: str = "",
                      evidence_kind: str = "text", artifacts: list[str] | None = None,
                      classification: str = "", investigation: dict | None = None) -> dict[str, Any]:
        if blade_key not in BLADE_KEYS:
            return {"error": f"unknown blade {blade_key!r}; use one of {', '.join(BLADE_KEYS)}"}
        anchor = self.verify_quote(quote) if quote.strip() else {}
        manifest, missing = self._evidence(artifacts)
        assessment = inquiry(self.case, investigation)
        traced = any(t["found"] for t in assessment.get("traces", {}).values())
        w = Wound(blade=blade_key, title=title, severity=severity, detail=detail, confidence=confidence,
                  quote=quote, location=location, remedy=remedy, evidence_kind=evidence_kind,
                  artifacts=[f["path"] for f in manifest],
                  data={"anchor": anchor, "manifest": manifest, "traced": traced, "inquiry": assessment,
                        "classification": classification if classification in CLASSES else "",
                        "version": self.case.meta().get("paper_version")})
        self._record(w, verified=bool(anchor.get("found")) if quote.strip() else (bool(manifest) or traced or None))
        score = compute_fragility(self.case.wounds())
        out: dict[str, Any] = {"id": w.id, "verified": w.verified, "conduct": w.conduct,
                               "decision": assessment["decision"], "act_status": assessment.get("act_status", ""),
                               "effective_confidence": round(w.effective_confidence, 2),
                               "running_score": score["score"], "running_band": score["band_en"],
                               "seal": score["seal_en"]}
        if assessment["probability"]["calibrated"]:
            out["probability"] = assessment["probability"]
        notes = [assessment.get("note", "")]
        if quote.strip() and not anchor.get("found"):
            notes.append("The paper does not contain this quote as written. Copy the passage from paper/paper.txt and "
                         "record the wound again under the same title. Closest: " + str(anchor.get("closest", "")))
        if missing:
            notes.append("Not found on disk: " + ", ".join(missing))
        if w.effective_confidence < w.confidence:
            notes.append("Attach the script or output, or a quote, and this wound counts in full.")
        if any(notes):
            out["warning"] = " ".join(n for n in notes if n)
        return out

    def _record(self, w: Wound, *, verified: bool | None) -> None:
        w.verified = verified
        b = blade(w.blade)
        self.case.emit("wound", wound=w.to_dict(), blade_latin=b.latin if b else w.blade)

    def parry(self, blade_key: str, note: str, quote: str = "") -> dict[str, Any]:
        blades = [b for b in re.split(r"[\s,;，、；|]+", blade_key.strip()) if b]
        if strange := [b for b in blades if b not in BLADE_KEYS]:
            return {"error": f"unknown blade {', '.join(strange)}; use {', '.join(BLADE_KEYS)}"}
        for b in blades:
            self.case.emit("parry", parry=Parry(blade=b, note=note[:600], quote=quote[:400]).to_dict())
        return {"recorded": blades}

    # ------------------------------------------------------------- plea
    def plea_open(self, what: str, why: str, accept: str = "file", where: str = "") -> str:
        plea_id = uuid.uuid4().hex[:8]
        self.case.emit("plea", plea_id=plea_id, what=what[:300], why=why[:600], accept=accept, where=where[:400])
        self.case.update_meta(waiting_plea=plea_id)
        return plea_id

    def plea_poll(self, plea_id: str) -> dict[str, Any] | None:
        path = self.case.offering_path(plea_id)
        if not path.exists():
            return None
        try:
            ans = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        self.case.update_meta(waiting_plea=None)
        ans["files"] = [self._rel(Path(f)) for f in ans.get("files", [])]
        return ans

    def plea_timeout(self, plea_id: str) -> dict[str, Any]:
        self.case.emit("plea.answered", plea_id=plea_id, timeout=True)
        self.case.update_meta(waiting_plea=None)
        return {"status": "timeout", "next": "No answer. Continue with what you have and say so in the verdict."}

    # ----------------------------------------------------------- verdict
    def pronounce_verdict(self, headline: str, assessment: str, change_my_mind: str,
                          survived: list[str] | None = None, fraud_call: str = "",
                          fraud_confidence: float | None = None, fraud_case: str = "",
                          fraud_odds: dict[str, float] | None = None,
                          fraud_reasons: dict[str, str] | None = None, public_comment: str = "") -> dict[str, Any]:
        from econoclast.case.tabula import write_tabula

        fraud_call = fraud_call.strip().lower()
        fraud_call = {"fabrication": "fabricated", "copying": "fabricated", "fraud": "fabricated", "fake": "fabricated",
                      "manipulation": "manipulated", "alteration": "manipulated", "omission": "manipulated",
                      "suspected": "suspicious", "error": "clean", "honest": "clean", "genuine": "clean"}.get(fraud_call, fraud_call)
        if fraud_call and fraud_call not in RULING_KEYS:
            return {"error": f"fraud_call is one of {', '.join(RULING_KEYS)}"}
        if fraud_call and set(read_odds(fraud_odds)) != set(FRAUD_KEYS):
            return {"error": f"fraud_odds needs a probability from 0 to 1 for each of {', '.join(FRAUD_KEYS)}"}
        silent = [k for k in FRAUD_KEYS if fraud_call and not str((fraud_reasons or {}).get(k) or "").strip()]
        if silent:
            return {"error": f"fraud_reasons needs a sentence or two on why, for: {', '.join(silent)}"}
        wounds = self.case.wounds()
        audit = close_audit(self.case, wounds)
        ruling = rule(wounds, fraud_call, fraud_confidence, fraud_case, fraud_odds, fraud_reasons)
        if audit.get("protocol") == "adaptive_v1":
            target = self.case.target()
            audit["route"] = {
                "decisive_test": target.get("decisive_test", ""),
                "focus": target.get("focus", ""),
                "visits": [{"station": e["station"], "focus": e.get("focus", []), "seq": e["seq"]}
                           for e in self.case.events() if e["kind"] == "station"],
            }
        frag = compute_fragility(wounds)
        if self.case.meta().get("status") == "attached":  # no runner closes a case opened over MCP
            self.case.update_meta(status="done", ended=time.time())
        verdict = {
            "fragility": frag, "ruling": ruling, "audit": audit, "findings": [w.to_dict() for w in wounds],
            "headline": headline.strip(),
            "assessment": assessment.strip(),
            "change_my_mind": change_my_mind.strip(),
            "survived": [s for s in (survived or []) if s],
            "public_comment": public_comment.strip(),
            "n_parries": len(self.case.parries()),
            "pronounced": time.time(),
        }
        self.case.path("verdict.json").write_text(json.dumps(verdict, ensure_ascii=False, indent=2),
                                                  encoding="utf-8")
        files = write_tabula(self.case)
        self.case.emit("verdict", verdict=verdict)
        return {"score": frag["score"], "band": frag["band_en"], "latin": frag["band_latin"],
                "seal": frag["seal_en"], "ruling": {k: ruling.get(k) for k in ("call", "confidence")},
                "report": files, "gaps": audit["gaps"],
                "next": f"Tell the traveller where the PDF report is: {self.case.path(files['pdf'])}" if files.get("pdf") else ""}


# ---------------------------------------------------------------- helpers
def _load(path: str):  # noqa: ANN202
    from econoclast.tesserae.paper import load_paper

    return load_paper(path)


def _f(x: Any) -> float | None:
    try:
        v = float(x)
        return round(v, 4)
    except (TypeError, ValueError):
        return None


def _closest(text: str, quote: str, window: int = 220) -> str:
    """The stretch of the paper sharing the most words with the quote (a hint, not a match)."""
    import re

    words = [w for w in re.findall(r"[a-z0-9]{4,}", quote.lower())][:12]
    if len(words) < 3 and re.search(r"[一-鿿]", quote):  # Chinese has no spaces: go by runs of characters
        flat = re.sub(r"[^\w]", "", quote)
        words = [flat[i:i + 4].lower() for i in range(0, max(1, len(flat) - 3), 4)][:12]
    if not words:
        return ""
    low = text.lower()
    best, best_hits = 0, -1
    for m in re.finditer("|".join(map(re.escape, words[:4])), low):
        seg = low[max(0, m.start() - 40): m.start() + window]
        hits = sum(1 for w in words if w in seg)
        if hits > best_hits:
            best, best_hits = m.start(), hits
    return re.sub(r"\s+", " ", text[max(0, best - 40): best + window]).strip() if best_hits > 0 else ""


def _brief_design(design: dict[str, Any]) -> dict[str, Any]:
    out = {}
    for k, v in design.items():
        if isinstance(v, dict):
            out[k] = {kk: vv for kk, vv in v.items() if not isinstance(vv, (list, dict))}
    return out
