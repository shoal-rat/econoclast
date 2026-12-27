"""The Stemma: the family tree of a scholar or a whole institution, and every paper hanging from it.

A name and a workplace are enough to start one, or a workplace alone. The agent works out who the people are, who
taught whom, and which papers are really theirs. The program fetches the publication lists in bulk, merges the
versions of one paper, and then downloads the papers one after another without spending a token.

Everything lives in one folder: ``stemma.json`` (people, links, papers), ``papers/`` (the PDFs), ``papers.csv`` (what
``econoclast batch`` takes) and ``index.html`` (the tree and the list, to look at).
"""

from __future__ import annotations

import csv
import json
import re
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from econoclast.case.store import Case, _locked, home, new_case_id

# What a paper can be on its way into papers/.
STATES = ("pending", "ok", "doubtful", "blocked", "network")


def root() -> Path:
    p = home() / "stemmata"
    p.mkdir(parents=True, exist_ok=True)
    return p


def fold(text: str) -> str:
    """Letters and digits only, accents and case gone: how titles and names are compared."""
    text = unicodedata.normalize("NFKD", text or "")
    return re.sub(r"[\W_]+", " ", "".join(c for c in text if not unicodedata.combining(c)).casefold()).strip()


def title_key(title: str) -> str:
    return fold(re.sub(r"<[^>]+>", "", title or "")).replace(" ", "")


def same_person(a: str, b: str) -> bool:
    """The same name in any order, middle names and initials allowed: "Zhang Wei" is "Wei Zhang", "E. Duflo" may be
    "Esther Duflo". Whether two people share it is for the agent to settle."""
    x, y = fold(a).split(), fold(b).split()
    if not x or not y:
        return False
    if any("".join(x[i:] + x[:i]) == "".join(y) for i in range(len(x))):
        return True  # Li Xiao-Ming, Xiaoming Li
    short, long = sorted((x, y), key=len)
    if not any(len(t) > 1 and t in long for t in short):
        return False  # they must share one name written out in full
    left = list(long)
    for t in short:
        hit = next((o for o in left if o == t), None) or next(
            (o for o in left if (len(t) == 1 or len(o) == 1) and o[0] == t[0]), None)
        if hit is None:
            return False
        left.remove(hit)
    return True


class Stemma(Case):
    """A case folder that holds a tree. The runner, the region guard and the event log work on it as on any case."""

    @classmethod
    def start(cls, *, name: str = "", institution: str = "", lang: str = "en", backend: str = "auto",
              since: int = 0, limit: int = 0, note: str = "") -> Stemma:
        if not name.strip() and not institution.strip():
            raise ValueError("Name a scholar, an institution, or both.")
        st = cls(root() / new_case_id(name or institution))
        st.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        for d in ("papers", "out", "offerings"):
            (st.root / d).mkdir()
        st.write_meta({"id": st.id, "kind": "stemma", "created": time.time(), "name": name.strip(),
                       "institution": institution.strip(), "lang": lang if lang in ("en", "zh") else "en",
                       "backend": backend, "since": int(since or 0), "limit": int(limit or 0), "note": note,
                       "status": "new", "phase": "tree"})
        st._write({"people": [], "links": [], "papers": []})
        return st

    @classmethod
    def load(cls, stemma_id: str) -> Stemma:
        if not re.fullmatch(r"[a-z0-9-]+", stemma_id or ""):
            raise ValueError("Invalid stemma ID")
        path = root() / stemma_id
        if path.is_symlink() or not (path / "stemma.json").is_file():
            raise FileNotFoundError(stemma_id)
        return cls(path)

    def verdict(self) -> dict[str, Any] | None:
        """What the runner waits for: the agent has closed the phase it is in."""
        meta = self.meta()
        return {"phase": meta.get("phase")} if meta.get(f"{meta.get('phase')}_done") else None

    def reopen(self) -> None:
        """Take up a finished tree again: everything still missing is tried once more (a campus network opens what a home
        connection could not, files put into papers/ are taken in), then the agent looks for the rest."""
        if self.meta().get("status") != "done" or self.meta().get("phase") != "chase":
            return
        with self.edit() as d:
            for p in d["papers"]:
                if p["state"] in ("blocked", "network"):
                    p["state"] = "pending"
        self.update_meta(phase="download", chase_done=False)

    @property
    def label(self) -> str:
        meta = self.meta()
        return " · ".join(x for x in (meta.get("name"), meta.get("institution")) if x)

    # ---------------------------------------------------------------- the tree
    def data(self) -> dict[str, Any]:
        return json.loads(self.path("stemma.json").read_text(encoding="utf-8"))

    def _write(self, d: dict[str, Any]) -> None:
        tmp = self.path("stemma.json.tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path("stemma.json"))

    @contextmanager
    def edit(self):  # noqa: ANN201
        """The agent's tools and the downloader both write here, so every change is one locked step."""
        with _locked(self.path(".stemma.lock")):
            d = self.data()
            yield d
            self._write(d)

    def person(self, d: dict[str, Any], who: str) -> dict[str, Any] | None:
        """By id, else by name when only one person carries it."""
        hit = next((p for p in d["people"] if p["id"] == who), None)
        if hit:
            return hit
        named = [p for p in d["people"] if fold(p["name"]) == fold(who)] or \
                [p for p in d["people"] if any(same_person(n, who) for n in (p["name"], *p.get("aliases", [])))]
        return named[0] if len(named) == 1 else None

    def record_people(self, people: list[dict[str, Any]], links: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Add people or complete the ones already there, then the links between them."""
        new, unknown = 0, []
        with self.edit() as d:
            for raw in people:
                name = str(raw.get("name") or "").strip()
                have = next((p for p in d["people"] if p["id"] == raw.get("id")), None) if raw.get("id") else None
                if have is None and name:
                    have = next((p for p in d["people"] if fold(p["name"]) == fold(name)
                                 and (not p.get("unit") or not raw.get("unit") or fold(p["unit"]) == fold(raw["unit"]))),
                                None)
                if have is None:
                    if not name:
                        continue
                    have = {"id": f"p{len(d['people']) + 1}", "name": name, "collect": True, "ids": {}}
                    d["people"].append(have)
                    new += 1
                for k in ("name", "role", "unit", "homepage", "note", "source", "institution"):
                    if raw.get(k):
                        have[k] = str(raw[k]).strip()[:400]
                if "collect" in raw:
                    have["collect"] = bool(raw["collect"])
                if raw.get("aliases"):
                    have["aliases"] = list(dict.fromkeys([*have.get("aliases", []), *map(str, raw["aliases"])]))
                for k, v in (raw.get("ids") or {}).items():
                    have["ids"][k] = list(dict.fromkeys([*have["ids"].get(k, []), *_ids(v)]))
                wrong = set(_ids(raw.get("not_ids")))  # a namesake's
                have["ids"] = {k: kept for k, v in have["ids"].items() if (kept := [x for x in v if x not in wrong])}
            for link in links or []:
                a, b = self.person(d, str(link.get("from", ""))), self.person(d, str(link.get("to", "")))
                if not a or not b or a is b:
                    unknown.append(link)
                    continue
                entry = {"from": a["id"], "to": b["id"], "kind": str(link.get("kind") or "advisor"),
                         "source": str(link.get("source") or "")[:300]}
                if not any(x["from"] == a["id"] and x["to"] == b["id"] and x["kind"] == entry["kind"] for x in d["links"]):
                    d["links"].append(entry)
            out = {"people": [{"id": p["id"], "name": p["name"]} for p in d["people"]][-min(len(people), 200):] if people else [],
                   "new": new, "total": len(d["people"]), "links": len(d["links"])}
        if unknown:
            out["links_not_understood"] = unknown[:20]
        self.emit("stemma.people", new=new, total=out["total"], links=out["links"])
        return out

    # -------------------------------------------------------------- the papers
    def add_papers(self, person: str, papers: list[dict[str, Any]]) -> dict[str, Any]:
        """Hang papers on a person. Versions of one paper (same DOI or same title) become one entry, and a paper that
        two people wrote together is kept once."""
        added = merged = 0
        with self.edit() as d:
            who = self.person(d, person)
            if who is None:
                return {"error": f"Nobody on the tree is called {person!r}. record_people first."}
            by_doi = {doi: p for p in d["papers"] for doi in p.get("dois", [])}
            by_title: dict[str, dict] = {}
            for p in d["papers"]:
                by_title.setdefault(title_key(p["title"]), p)
            top = max((int(p["id"][1:]) for p in d["papers"]), default=0)
            for raw in papers:
                title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(raw.get("title") or ""))).strip()
                if not title:
                    continue
                dois = [x.lower() for x in _ids(raw.get("dois") or raw.get("doi"))]
                dois = [re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", x) for x in dois]
                key = title_key(title)
                have = next((by_doi[x] for x in dois if x in by_doi), None)
                if have is None and len(key) > 12:  # "Introduction" and "Comment" are not a match
                    have = by_title.get(key)
                if have is None:
                    top += 1
                    have = {"id": f"w{top}", "title": title, "year": raw.get("year"), "dois": [], "authors": [], "by": [],
                            "urls": [], "state": "pending"}
                    d["papers"].append(have)
                    by_title.setdefault(key, have)
                    added += 1
                else:
                    merged += 1
                    if raw.get("year") and (raw.get("citations") or 0) > (have.get("citations") or 0):
                        have["year"] = raw["year"]  # databases date odd copies oddly: the version people cite counts
                for k in ("type", "venue", "field"):
                    if raw.get(k) and not (k in have and raw.get("type") in ("preprint", "report")):
                        have[k] = raw[k]
                if raw.get("citations") is not None:
                    have["citations"] = max(have.get("citations") or 0, int(raw["citations"]))
                if raw.get("retracted"):
                    have["retracted"] = True
                have["dois"] = list(dict.fromkeys([*have["dois"], *dois]))
                have["authors"] = max(have["authors"], [str(a) for a in raw.get("authors") or []], key=len)[:60]
                have["urls"] = list(dict.fromkeys([*have["urls"], *map(str, raw.get("urls") or _ids(raw.get("url")))]))
                if raw.get("data"):
                    have["data"] = list(dict.fromkeys([*have.get("data", []), *_ids(raw["data"])]))
                if who["id"] not in have["by"]:
                    have["by"].append(who["id"])
                for doi in have["dois"]:
                    by_doi[doi] = have
            name, total = who["name"], len(d["papers"])
        self.emit("stemma.works", person=name, added=added, merged=merged, total=total)
        return {"person": name, "added": added, "merged": merged, "total": total}

    def drop_papers(self, ids: list[str], why: str = "", person: str = "") -> dict[str, Any]:
        """Take papers off the tree, or off one person when a namesake wrote them."""
        with self.edit() as d:
            who = self.person(d, person) if person else None
            if person and who is None:
                return {"error": f"Nobody on the tree is called {person!r}."}
            gone = 0
            for p in [p for p in d["papers"] if p["id"] in set(ids)]:
                gone += 1
                if who and who["id"] in p["by"]:
                    p["by"].remove(who["id"])
                if not who or not p["by"]:
                    d["papers"].remove(p)
                    if p.get("file"):
                        self.path("papers", p["file"]).unlink(missing_ok=True)
            total = len(d["papers"])
        self.emit("stemma.dropped", n=gone, why=why[:300], total=total)
        return {"dropped": gone, "total": total}

    def trim(self) -> int:
        """Leave out what is older than the traveller asked for. Only after merging: an old paper's repository copy may
        carry this year's date."""
        since = int(self.meta().get("since") or 0)
        if not since:
            return 0
        with self.edit() as d:
            keep = [p for p in d["papers"] if (p.get("year") or since) >= since or p.get("file")]
            gone, d["papers"] = len(d["papers"]) - len(keep), keep
        return gone

    def counts(self, d: dict[str, Any] | None = None) -> dict[str, int]:
        d = d or self.data()
        out = {s: sum(1 for p in d["papers"] if p["state"] == s) for s in STATES}
        return {**out, "papers": len(d["papers"]), "people": sum(1 for p in d["people"] if p.get("collect")),
                "kin": sum(1 for p in d["people"] if not p.get("collect"))}

    def queue(self, d: dict[str, Any], states: tuple[str, ...] = ("pending",)) -> list[dict[str, Any]]:
        """Newest first, the most cited first within a year, and no more than the traveller asked for."""
        papers = sorted(d["papers"], key=lambda p: (-(p.get("year") or 0), -(p.get("citations") or 0)))
        limit = self.meta().get("limit") or 0
        return [p for p in (papers[:limit] if limit else papers) if p["state"] in states]

    # ---------------------------------------------------------------- the files
    def publish(self) -> None:
        """Write what people and ``econoclast batch`` read: index.html and papers.csv."""
        from econoclast.stemma.draw import page

        d = self.data()
        tmp = self.path("index.tmp")
        tmp.write_text(page(self.meta(), d), encoding="utf-8")
        tmp.replace(self.path("index.html"))
        with open(self.path("papers.csv"), "w", encoding="utf-8", newline="") as fh:
            out = csv.writer(fh)
            out.writerow(["paper", "data"])
            for p in sorted(d["papers"], key=lambda p: -(p.get("year") or 0)):
                if p.get("file"):
                    out.writerow([str(self.path("papers", p["file"])), (p.get("data") or [""])[0]])

    def summary(self) -> dict[str, Any]:
        meta = self.meta()
        return {"id": self.id, "created": meta.get("created"), "status": meta.get("status"), "phase": meta.get("phase"),
                "name": meta.get("name"), "institution": meta.get("institution"), "label": self.label,
                "failure": meta.get("failure"), **self.counts()}


def _ids(value: Any) -> list[str]:
    if not value:
        return []
    return [str(v).strip() for v in (value if isinstance(value, (list, tuple)) else [value]) if str(v).strip()]


def is_stemma(case: Case) -> bool:
    return case.meta().get("kind") == "stemma"


def list_stemmata(limit: int = 30) -> list[dict[str, Any]]:
    folders = sorted((p for p in root().iterdir() if (p / "stemma.json").is_file()), key=lambda p: p.name, reverse=True)
    return [Stemma(p).summary() for p in folders[:limit]]


def data_for(paper: Path) -> str:
    """The replication package already found for a paper that came out of a stemma."""
    try:
        folder = paper.resolve().parent
        if folder.name != "papers" or folder.parent.parent != root().resolve():
            return ""
        hit = next((p for p in Stemma(folder.parent).data()["papers"] if p.get("file") == paper.name), {})
        return (hit.get("data") or [""])[0]
    except (OSError, ValueError):
        return ""
