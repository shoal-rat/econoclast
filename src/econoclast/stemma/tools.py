"""What the agent does to a tree: find people, hang papers on them, bring in the ones the downloader could not."""

from __future__ import annotations

import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

from econoclast.stemma import Stemma, _ids, sources
from econoclast.stemma import download as porter


class Genealogy:
    def __init__(self, st: Stemma | None = None) -> None:
        self._st = st

    @property
    def st(self) -> Stemma:
        if self._st is None:
            raise ValueError("No tree is open. Call open_stemma(name, institution) first.")
        return self._st

    def open(self, name: str = "", institution: str = "", since: int = 0, limit: int = 0, lang: str = "en") -> dict[str, Any]:
        from econoclast.stemma.agent import brief, orders

        self._st = Stemma.start(name=name, institution=institution, since=since, limit=limit, lang=lang, note="mcp")
        self._st.update_meta(status="attached")
        return {"stemma": self._st.id, "folder": str(self._st.root), "standing_orders": orders(self._st, "tree"), "brief": brief(self._st, "tree"),
                "after_the_tree": "download_papers brings the papers in, one after another. Then follow these orders:\n" + orders(self._st, "chase")}

    # ------------------------------------------------------------------ people
    def find_institution(self, name: str) -> dict[str, Any]:
        return {"candidates": sources.find_institutions(name)}

    def find_scholar(self, name: str, institution: str = "") -> dict[str, Any]:
        return sources.find_scholars(name, institution or self.st.meta().get("institution", ""))

    def match_roster(self, institution_id: str, fields: list[str] | None = None, names: list[str] | None = None) -> dict[str, Any]:
        names = names or [p["name"] for p in self.st.data()["people"] if p.get("collect") and not p["ids"].get("openalex")]
        if not names:
            return {"error": "Nobody left to match: record_people the roster first, or pass names."}
        found = sources.match_people(names, institution_id, fields)
        return {"matched": {n: rows[:5] for n, rows in found.items() if rows}, "not_found": [n for n, rows in found.items() if not rows],
                "next": "Read the candidates: record_people with ids for those who fit (all entries of one person), find_scholar for the rest."}

    def record_people(self, people: list[dict[str, Any]], links: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        out = self.st.record_people(people, links)
        self.st.publish()
        return out

    # ------------------------------------------------------------------ papers
    def gather_works(self, person: str = "", papers: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        st = self.st
        if papers:
            if not person:
                return {"error": "Say whose papers these are."}
            out = st.add_papers(person, papers)
            st.publish()
            return out
        d = st.data()
        if person:
            who = st.person(d, person)
            if who is None:
                return {"error": f"Nobody on the tree is called {person!r}, or several people are: use the id."}
            people = [who]
        else:
            people = [p for p in d["people"] if p.get("collect") and not p.get("gathered") and (p["ids"].get("openalex") or p["ids"].get("s2"))]
        if not people:
            return {"error": "Nobody to gather for: record_people with ids (openalex or s2) first."}

        def fetch(p: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
            got, trouble = [], ""
            try:
                if p["ids"].get("openalex"):
                    got = sources.works(p["ids"]["openalex"])
            except (sources.OutOfBudget, httpx.HTTPError) as exc:
                trouble = str(exc)[:240]
            if p["ids"].get("s2") and (trouble or not got):
                try:
                    got, trouble = sources.s2_works(p["ids"]["s2"]), ""
                except httpx.HTTPError as exc:
                    trouble = f"{trouble} Semantic Scholar: {str(exc)[:200]}".strip()
            return p, got, trouble

        out, troubles = [], {}
        with ThreadPoolExecutor(3) as pool:
            for p, got, trouble in pool.map(fetch, people):
                if trouble:
                    troubles[p["name"]] = trouble
                    continue
                res = st.add_papers(p["id"], got)
                with st.edit() as d:
                    st.person(d, p["id"])["gathered"] = True  # type: ignore[index]
                years = [w["year"] for w in got if w.get("year")]
                row = {"person": p["id"], "name": p["name"], "found": len(got), "new_on_tree": res["added"],
                       "years": f"{min(years)}-{max(years)}" if years else "",
                       "fields": dict(Counter(w["field"] for w in got if w.get("field")).most_common(4))}
                odd = sources.odd_ones(got, 25 if person else 4)
                if odd:
                    ids = {x: w["id"] for w in st.data()["papers"] for x in (w["title"], *w["dois"])}
                    row["unlike_the_rest"] = [f"{ids.get(w['title']) or ids.get((w['dois'] or [''])[0], '?')} {w['title'][:90]} ({w['field']})"
                                              for w in odd]
                out.append(row)
        older = st.trim()
        st.publish()
        return {"people": out, **({"left_out_as_older": older} if older else {}), "papers_on_tree": st.counts()["papers"], **({"trouble": troubles} if troubles else {}),
                "next": "unlike_the_rest is where a namesake's papers show first: drop_papers what is not theirs."}

    def list_papers(self, person: str = "", state: str = "", offset: int = 0, limit: int = 80) -> dict[str, Any]:
        d = self.st.data()
        who = self.st.person(d, person) if person else None
        if person and who is None:
            return {"error": f"Nobody on the tree is called {person!r}."}
        rows = [p for p in sorted(d["papers"], key=lambda p: (-(p.get("citations") or 0), -(p.get("year") or 0)))
                if (not who or who["id"] in p["by"]) and (not state or p["state"] == state)]
        return {"total": len(rows), "counts": self.st.counts(d), "papers": [
            {"id": p["id"], "year": p.get("year"), "title": p["title"][:160], "venue": p.get("venue"), "authors": p["authors"][:4],
             "state": p["state"], **({"doi": p["dois"][0]} if p["dois"] else {}), **({"why": p["why"]} if p.get("why") else {})}
            for p in rows[offset:offset + min(limit, 200)]]}

    def drop_papers(self, ids: list[str], why: str = "", person: str = "") -> dict[str, Any]:
        return self.st.drop_papers(ids, why, person)

    # ---------------------------------------------------------------- the files
    def download_papers(self, minutes: float = 10, limit: int = 0) -> dict[str, Any]:
        begun = time.time()
        counts = porter.download(self.st, seconds=min(max(minutes, 0.5), 60) * 60, limit=limit)
        if not counts["pending"]:
            self.st.update_meta(phase="chase")
        return {**counts, "minutes": round((time.time() - begun) / 60, 1), "folder": str(self.st.path("papers")),
                "next": "Call it again until pending is 0." if counts["pending"] else "Everything has been tried once."}

    def attach_paper(self, paper_id: str, source: str) -> dict[str, Any]:
        """A PDF the agent found, by address or as a file it saved."""
        paper = next((p for p in self.st.data()["papers"] if p["id"] == paper_id), None)
        if paper is None:
            return {"error": f"No paper {paper_id} on this tree."}
        if source.startswith(("http://", "https://")):
            try:
                pdf = porter.Porter(gap=1).pdf(source)
            except (RuntimeError, ValueError, httpx.HTTPError, httpx.InvalidURL) as exc:
                return {"ok": False, "why": str(exc)[:300]}
        else:
            f = Path(source).expanduser()
            f = f if f.is_absolute() else self.st.root / f
            if not f.is_file():
                return {"ok": False, "why": f"no such file: {f}"}
            pdf = f.read_bytes()
            if b"%PDF" not in pdf[:1024]:
                return {"ok": False, "why": "not a PDF (perhaps a login or error page saved under a .pdf name)"}
        right = porter.looks_right(pdf, paper["title"])
        got = porter.keep(self.st, paper_id, pdf, source, sure=right)
        c = self.st.counts()
        self.st.emit("stemma.paper", id=paper_id, title=paper["title"][:200], year=paper.get("year"), state=got["state"], file=got["file"],
                     saved=c["ok"] + c["doubtful"], left=c["blocked"])
        return {"ok": True, "state": got["state"], "file": got["file"],
                **({"note": "Its first pages do not carry this title. When it is the same paper under an earlier title, confirm_papers it."}
                   if right is False else {})}

    def confirm_papers(self, ids: list[str]) -> dict[str, Any]:
        with self.st.edit() as d:
            hit = [p for p in d["papers"] if p["id"] in set(_ids(ids)) and p.get("file")]
            for p in hit:
                p["state"] = "ok"
        return {"confirmed": len(hit), **self.st.counts()}

    def close(self, summary: str) -> dict[str, Any]:
        """The agent's part is done: the tree is drawn, or the last papers have been chased."""
        st = self.st
        phase = st.meta().get("phase", "tree")
        d = st.data()
        st.update_meta(**{f"{phase}_done": True}, summary=summary.strip()[:3000])
        if st.meta().get("status") == "attached":  # nobody runs this tree but the session that opened it
            st.update_meta(**({"phase": "download"} if phase == "tree" else {"status": "done"}))
        st.publish()
        c = st.counts(d)
        st.emit("stemma.closed", phase=phase, summary=summary.strip()[:600], **c)
        lost = [p["name"] for p in d["people"] if p.get("collect") and not any(p["id"] in w["by"] for w in d["papers"])]
        return {"ok": True, **c, **({"without_papers": lost[:60]} if lost else {}), "page": str(st.path("index.html"))}


def add_tools(mcp, g: Genealogy, ask, *, attached: bool) -> None:  # noqa: ANN001
    """The tree's tools on an MCP server. ``attached``: somebody's own session, which opens trees itself."""
    if attached:
        @mcp.tool()
        async def open_stemma(name: str = "", institution: str = "", since: int = 0, limit: int = 0, lang: str = "en") -> dict:
            """Collect every paper of a scholar (name, and institution to tell namesakes apart) or of everyone at an institution
            (institution alone). Returns your standing orders: build the family tree, gather the publication lists, then
            download the papers one after another. since: earliest year; limit: newest N papers only."""
            return await ask(g.open, name, institution, since, limit, lang)

        @mcp.tool()
        async def download_papers(minutes: float = 10, limit: int = 0) -> dict:
            """Fetch the tree's pending papers into its papers/ folder, one at a time, for up to this many minutes. Goes on where
            it stopped. limit: at most this many now."""
            return await ask(g.download_papers, minutes, limit)

    @mcp.tool()
    async def find_institution(name: str) -> dict:
        """OpenAlex entries for a university, school, institute or company, with their ids (I...) for match_roster."""
        return await ask(g.find_institution, name)

    @mcp.tool()
    async def find_scholar(name: str, institution: str = "") -> dict:
        """Everyone the databases know under a name: ids, present and past affiliations, topics, number of works. One person
        is often split over several entries. Try other spellings and name orders when the right one is missing."""
        return await ask(g.find_scholar, name, institution)

    @mcp.tool()
    async def match_roster(institution_id: str, fields: list[str] | None = None, names: list[str] | None = None) -> dict:
        """Look a whole roster up at once: for everyone on the tree without an id (or for names), the authors who ever
        published from this institution under that name. Much cheaper than one find_scholar each. fields narrows a big
        university: economics, business, social sciences, psychology, decision sciences, arts and humanities, medicine,
        environmental science, computer science, mathematics."""
        return await ask(g.match_roster, institution_id, fields, names)

    @mcp.tool()
    async def record_people(people: list[dict[str, Any]], links: list[dict[str, Any]] | None = None) -> dict:
        """Put people on the tree, or complete them. people: [{name, role, unit, homepage, source, note, aliases: [other spellings],
        ids: {openalex: [...], s2: [...], orcid, repec}, collect: true when their papers are wanted, false for kin such as
        advisors and students, id: "p3" to change someone already there, not_ids: [ids to take off, a namesake's]}]. links: [{from: advisor, to: student,
        kind: "advisor", source: where you read it}], by name or id."""
        return await ask(g.record_people, people, links)

    @mcp.tool()
    async def gather_works(person: str = "", papers: list[dict[str, Any]] | None = None) -> dict:
        """Hang publication lists on the tree. Without arguments: for everyone recorded with ids whose list is still missing.
        person: one of them, again. papers: [{title, year, authors, doi, url, venue, data}] adds papers you read on a CV or
        homepage that the databases miss. Versions of one paper are merged; paper lists stay out of your context."""
        return await ask(g.gather_works, person, papers)

    @mcp.tool()
    async def list_papers(person: str = "", state: str = "", offset: int = 0, limit: int = 80) -> dict:
        """The papers on the tree, most cited first. state: pending | ok | doubtful (downloaded, but its title page says
        something else) | blocked (no open copy found) | network."""
        return await ask(g.list_papers, person, state, offset, limit)

    @mcp.tool()
    async def drop_papers(ids: list[str], why: str, person: str = "") -> dict:
        """Take papers off the tree: a namesake's, an index entry that is no paper. person: only off this person."""
        return await ask(g.drop_papers, ids, why, person)

    @mcp.tool()
    async def attach_paper(paper_id: str, source: str) -> dict:
        """File a PDF you found under its paper: a web address or a file you saved. It is checked to be a PDF and its first
        pages are compared with the title."""
        return await ask(g.attach_paper, paper_id, source)

    @mcp.tool()
    async def confirm_papers(ids: list[str]) -> dict:
        """You looked at these doubtful files and they are the right papers (a scan, another title, another language)."""
        return await ask(g.confirm_papers, ids)

    @mcp.tool()
    async def close_stemma(summary: str) -> dict:
        """Your part is done. summary: two to five sentences for the traveller: who is on the tree, how you made sure they
        are the right people, what is missing and why."""
        return await ask(g.close, summary)
