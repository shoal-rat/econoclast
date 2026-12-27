"""Who wrote what: OpenAlex first, Semantic Scholar where OpenAlex is out of budget or does not know the person.

Neither needs a key. Without one OpenAlex gives each network 1000 credits a day (a page of 200 records costs 1, a
search 10), enough for several departments; ``openalex_key`` in the config or OPENALEX_API_KEY raises that. The calls
here are chosen to be cheap: a department's authors are listed by field and matched by name on this machine.
"""

from __future__ import annotations

import os
import re
import time
from collections import Counter
from typing import Any

import httpx

from econoclast.log import get_logger
from econoclast.stemma import fold, same_person, title_key

log = get_logger("stemma")

_API = "https://api.openalex.org"
_S2 = "https://api.semanticscholar.org/graph/v1"
_UA = {"User-Agent": "Econoclast (research-integrity tool)"}
_AUTHOR = "id,display_name,display_name_alternatives,orcid,works_count,cited_by_count,last_known_institutions,affiliations,topics"
_WORK = "id,doi,title,publication_year,type,authorships,locations,primary_topic,cited_by_count,is_retracted"

PAPERS = ("article", "preprint", "report", "review", "dissertation", "book-chapter")
FIELDS = {"economics": 20, "business": 14, "social sciences": 33, "psychology": 32, "decision sciences": 18,
          "arts and humanities": 12, "medicine": 27, "environmental science": 23, "computer science": 17,
          "mathematics": 26, "agricultural and biological sciences": 11, "health professions": 36}


class OutOfBudget(RuntimeError):
    """OpenAlex's free allowance for today is used up."""


def _key() -> str:
    from econoclast.config import Settings

    return os.getenv("OPENALEX_API_KEY") or str(Settings.load().raw.get("openalex_key") or "")


def _get(url: str, params: dict[str, Any] | None = None, *, tries: int = 4) -> dict[str, Any]:
    """One JSON answer. A dropped connection or a busy service is tried again; an empty allowance is said plainly."""
    params = dict(params or {})
    if url.startswith(_API) and _key():
        params["api_key"] = _key()
    for n in range(tries):
        try:
            r = httpx.get(url, params=params, headers=_UA, timeout=40, follow_redirects=True)
        except httpx.TransportError:
            if n == tries - 1:
                raise
            time.sleep(1.5 * (n + 1))
            continue
        if r.status_code == 429 and url.startswith(_API) and r.headers.get("x-ratelimit-remaining", "1") in ("0", "0.0"):
            raise OutOfBudget("OpenAlex's free allowance for today is used up. It resets at midnight UTC; a free key "
                              "(openalex_key in ~/.econoclast/config.yaml) gives ten times as much.")
        if r.status_code in (429, 500, 502, 503, 504) and n < tries - 1:
            time.sleep(min(float(r.headers.get("retry-after") or 2 ** (n + 1)), 20))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("unreachable")


def _pages(kind: str, flt: str, select: str, sort: str):  # noqa: ANN202
    """All records of a list, 200 at a time. Numbered pages need no key and reach the first 10,000."""
    for page in range(1, 51):
        rows = _get(f"{_API}/{kind}", {"filter": flt, "per-page": 200, "page": page, "select": select, "sort": sort})["results"]
        yield from rows
        if len(rows) < 200:
            return


def _short(openalex_id: str | None) -> str:
    return (openalex_id or "").rstrip("/").split("/")[-1]


# ---------------------------------------------------------------- people and places
def find_institutions(name: str, limit: int = 6) -> list[dict[str, Any]]:
    rows = _get(f"{_API}/institutions", {"search": name, "per-page": limit})["results"]
    return [{"id": _short(r["id"]), "name": r["display_name"], "country": r.get("country_code"), "type": r.get("type"),
             "works": r.get("works_count"), "homepage": r.get("homepage_url")} for r in rows]


def _scholar(r: dict[str, Any]) -> dict[str, Any]:
    past = sorted(r.get("affiliations") or [], key=lambda a: -max(a.get("years") or [0]))
    return {"openalex": _short(r["id"]), "name": r["display_name"], "orcid": _short(r.get("orcid")) or None,
            "works": r.get("works_count"), "cited": r.get("cited_by_count"),
            "now": [i["display_name"] for i in r.get("last_known_institutions") or []][:3],
            "before": [f"{a['institution']['display_name']} {min(a['years'])}-{max(a['years'])}" for a in past[:5]
                       if a.get("years")],
            "topics": [t["display_name"] for t in (r.get("topics") or [])[:3]]}


def find_scholars(name: str, institution: str = "", limit: int = 8) -> dict[str, Any]:
    """Everyone the databases know under this name. One person is often split over several entries, and one entry
    sometimes mixes namesakes: the agent decides."""
    try:
        rows = [_scholar(r) for r in _get(f"{_API}/authors", {"search": name, "per-page": 25, "select": _AUTHOR})["results"]]
        want = set(fold(institution).split()) - {"university", "of", "the", "college", "school", "institute", "department"}

        def here(r: dict[str, Any]) -> int:
            return len(want & set(fold(" ".join([*r["now"], *r["before"]])).split()))

        rows.sort(key=lambda r: (-here(r), -(r["works"] or 0)))
        return {"source": "openalex", "candidates": rows[:limit]}
    except (OutOfBudget, httpx.HTTPError) as exc:
        rows = _get(f"{_S2}/author/search", {"query": name, "limit": limit,
                                             "fields": "name,affiliations,paperCount,citationCount,homepage"}).get("data", [])
        return {"source": "semantic_scholar", "note": str(exc)[:200], "candidates": [
            {"s2": r["authorId"], "name": r["name"], "works": r.get("paperCount"), "cited": r.get("citationCount"),
             "now": r.get("affiliations") or [], "homepage": r.get("homepage")} for r in rows]}


def match_people(names: list[str], institution_id: str, fields: list[str] | None = None) -> dict[str, list[dict[str, Any]]]:
    """For each name, the authors at one institution who could be that person. The institution's authors are listed once
    (1 credit for 200) instead of searching for every name (10 credits each)."""
    flt = f"affiliations.institution.id:{institution_id}"
    wanted = [str(FIELDS.get(f.lower(), f)) for f in fields or []]
    if wanted:
        flt += ",topics.field.id:" + "|".join(wanted)
    found: dict[str, list[dict[str, Any]]] = {n: [] for n in names}
    tokens = {n: {t for t in fold(n).split() if len(t) > 1} for n in names}
    for r in _pages("authors", flt, _AUTHOR, "works_count:desc"):
        labels = [r["display_name"], *(r.get("display_name_alternatives") or [])]
        have = set(fold(" ".join(labels)).split()) | {fold(x).replace(" ", "") for x in labels}
        for n in names:
            if (tokens[n] & have or fold(n).replace(" ", "") in have or not tokens[n]) and any(same_person(n, x) for x in labels):
                found[n].append(_scholar(r))
    for rows in found.values():
        rows.sort(key=lambda r: -(r["works"] or 0))
    return found


# ------------------------------------------------------------------------- papers
def _open_urls(w: dict[str, Any]) -> list[str]:
    """Open PDFs first, then open pages, then whatever else has a PDF link."""
    locs = w.get("locations") or []
    first = [loc["pdf_url"] for loc in locs if loc.get("is_oa") and loc.get("pdf_url")]
    then = [loc["landing_page_url"] for loc in locs if loc.get("is_oa") and loc.get("landing_page_url")]
    last = [loc["pdf_url"] for loc in locs if loc.get("pdf_url")]
    return list(dict.fromkeys([*first, *then, *last]))


def _dois(w: dict[str, Any]) -> list[str]:
    pages = [w.get("doi") or "", *(loc.get("landing_page_url") or "" for loc in w.get("locations") or [])]
    return list(dict.fromkeys(m[1].lower() for p in pages if (m := re.search(r"doi\.org/(10\.\d{4,9}/\S+)", p))))


def _paper(w: dict[str, Any]) -> dict[str, Any]:
    venue = next((loc["source"]["display_name"] for loc in w.get("locations") or [] if (loc.get("source") or {}).get("display_name")), "")
    topic = w.get("primary_topic") or {}
    return {"title": w.get("title"), "year": w.get("publication_year"), "type": w.get("type"), "venue": venue,
            "dois": _dois(w), "urls": _open_urls(w), "citations": w.get("cited_by_count"), "retracted": bool(w.get("is_retracted")),
            "authors": [a["author"]["display_name"] for a in w.get("authorships") or [] if (a.get("author") or {}).get("display_name")],
            "field": (topic.get("field") or {}).get("display_name")}


def works(author_ids: list[str]) -> list[dict[str, Any]]:
    """Every paper under these OpenAlex author ids. A replication package that is listed as a work of its own is
    attached to its paper, which is where a hunt wants it."""
    papers, packages = [], []
    for i in range(0, len(author_ids), 40):
        flt = "author.id:" + "|".join(author_ids[i:i + 40]) + ",type:" + "|".join((*PAPERS, "dataset"))
        for w in _pages("works", flt, _WORK, "publication_date:desc"):
            (packages if w.get("type") == "dataset" else papers).append(w)
    out = [_paper(w) for w in papers if w.get("title")]
    keyed = {title_key(p["title"]): p for p in out if len(title_key(p["title"])) > 12}
    for w in packages:
        name = title_key(w.get("title") or "")
        hit = next((p for k, p in keyed.items() if k in name), None)
        if hit is not None:
            hit.setdefault("data", []).append(w.get("doi") or w["id"])
    return out


def s2_works(author_ids: list[str]) -> list[dict[str, Any]]:
    out = []
    for a in author_ids:
        offset: int | None = 0
        while offset is not None:
            d = _get(f"{_S2}/author/{a}/papers", {
                "limit": 500, "offset": offset,
                "fields": "title,year,venue,externalIds,openAccessPdf,authors.name,citationCount,publicationTypes,s2FieldsOfStudy"})
            for w in d.get("data", []):
                if not w.get("title") or "Dataset" in (w.get("publicationTypes") or []):
                    continue
                ids, pdf = w.get("externalIds") or {}, (w.get("openAccessPdf") or {}).get("url")
                arxiv = f"https://arxiv.org/pdf/{ids['ArXiv']}" if ids.get("ArXiv") else None
                out.append({"title": w["title"], "year": w.get("year"), "venue": w.get("venue"), "type": "article",
                            "doi": ids.get("DOI"), "urls": [u for u in (arxiv, pdf) if u], "citations": w.get("citationCount"),
                            "authors": [x["name"] for x in w.get("authors") or []],
                            "field": next((f["category"] for f in w.get("s2FieldsOfStudy") or []), None)})
            offset = d.get("next")
    return out


def odd_ones(papers: list[dict[str, Any]], limit: int = 25) -> list[dict[str, Any]]:
    """Papers outside the fields this person usually writes in: where a namesake's work shows first."""
    fields = Counter(p.get("field") for p in papers if p.get("field"))
    total = sum(fields.values())
    rare = {f for f, n in fields.items() if n <= max(1, total * 0.05)}
    return [p for p in papers if p.get("field") in rare][:limit] if total >= 8 else []
