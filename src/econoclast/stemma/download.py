"""One paper after another into papers/. No agent, no tokens, and never two requests at once.

For each paper: every open copy the databases know, then the copies that follow from an identifier (arXiv, NBER),
then the journal's own page, which opens on a campus network that subscribes. A file counts when it really is a PDF; its
first pages are read to see whether it is this paper. What stays shut is left for the agent, then for the traveller.
"""

from __future__ import annotations

import io
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from econoclast.log import get_logger
from econoclast.stemma import Stemma, fold
from econoclast.tesserae.fetch import _HEADERS, _find_pdf_link

log = get_logger("stemma")

GAP_S = 3.0  # between two requests to one host
PATIENCE_S = 90.0  # for one file, however slowly it drips in
REFUSALS = 3  # in a row, and a host is left alone for the rest of the round
SILENCES = 2  # connections lost in a row, and a host has to wait for the second round
OFFLINE = 5  # papers in a row without one answer: it is this machine's connection
MAX_BYTES = 80 * 1024 * 1024


class _Refused(RuntimeError):
    """The host answered, and not with the paper."""


class Porter:
    """Fetches one URL at a time and keeps its distance from every host."""

    def __init__(self, gap: float = GAP_S, client: httpx.Client | None = None,
                 wait: Callable[[float], Any] = time.sleep) -> None:
        self.gap, self.wait = gap, wait
        self.client = client or httpx.Client(follow_redirects=True, timeout=httpx.Timeout(25, connect=12), headers=_HEADERS)
        self._last: dict[str, float] = {}
        self._no: dict[str, int] = {}
        self._silent: dict[str, int] = {}

    @staticmethod
    def door(url: str) -> str:
        """Who answers: the host, and behind a DOI the publisher."""
        parts = urlsplit(url)
        prefix = parts.path.strip("/").split("/")[0]
        return prefix if parts.netloc.endswith("doi.org") and prefix.startswith("10.") else parts.netloc

    def closed(self, url: str) -> bool:
        return self._no.get(self.door(url), 0) >= REFUSALS

    def silent(self, url: str) -> bool:
        return self._silent.get(self.door(url), 0) >= SILENCES

    def try_again(self) -> None:
        self._silent.clear()

    def _get(self, url: str) -> tuple[bytes, str]:
        door = self.door(url)
        try:
            got = self._ask(url)
        except _Refused:
            self._no[door] = self._no.get(door, 0) + 1
            self._silent.pop(door, None)
            raise
        except httpx.TransportError:
            self._silent[door] = self._silent.get(door, 0) + 1
            raise
        self._no.pop(door, None)
        self._silent.pop(door, None)
        return got

    def _ask(self, url: str) -> tuple[bytes, str]:
        host, begun = urlsplit(url).netloc, time.monotonic()
        for n in range(3):
            pause = self._last.get(host, 0) + self.gap - time.monotonic()
            if pause > 0:
                self.wait(pause)
            try:
                with self.client.stream("GET", url) as r:
                    if r.status_code in (429, 503) and n < 2:
                        after = r.headers.get("retry-after", "")
                        self.wait(min(float(after) if after.isdigit() else 10 * (n + 1), 60))
                        continue
                    if r.status_code >= 400:
                        raise _Refused(f"HTTP {r.status_code} from {host}")
                    body = bytearray()
                    for chunk in r.iter_bytes():
                        body += chunk
                        if len(body) > MAX_BYTES:
                            raise _Refused(f"more than {MAX_BYTES // 2 ** 20} MB from {host}")
                        if time.monotonic() - begun > PATIENCE_S:
                            raise httpx.ReadTimeout(f"{host} is too slow")
                    return bytes(body), str(r.url)
            except httpx.TransportError as exc:
                if n == 2 or isinstance(exc, httpx.TimeoutException):  # a slow host is asked again in the second round
                    raise
                self.wait(2 * (n + 1))
            finally:
                self._last[host] = time.monotonic()
        raise _Refused(f"{host} is busy")

    def pdf(self, url: str) -> bytes:
        """The PDF at this address, or the one its landing page points to."""
        body, final = self._get(url)
        if b"%PDF" in body[:1024]:
            return body
        page = body[:3_000_000].decode("utf-8", errors="replace")
        link = _find_pdf_link(page, final)
        if link and urlsplit(link).scheme in ("http", "https") and link != url:
            body, _ = self._get(urljoin(final, link).replace("&amp;", "&"))
            if b"%PDF" in body[:1024]:
                return body
        raise _Refused(f"a web page, no PDF, from {urlsplit(final).netloc}")


def addresses(paper: dict[str, Any]) -> list[str]:
    """Where to try, best first."""
    out = []
    for doi in paper.get("dois", []):
        if m := re.match(r"10\.48550/arxiv\.(.+)", doi, re.I):
            out.append(f"https://arxiv.org/pdf/{m[1]}")
        if m := re.match(r"10\.3386/(w\d+|h\d+|t\d+)$", doi, re.I):
            out.append(f"https://www.nber.org/system/files/working_papers/{m[1]}/{m[1]}.pdf")
    known = [re.sub(r"arxiv\.org/abs/", "arxiv.org/pdf/", u) for u in paper.get("urls", [])
             if urlsplit(u).scheme in ("http", "https")]
    out += sorted(known, key=lambda u: "doi.org/" in u)  # a resolver only after the direct links
    out += [f"https://doi.org/{d}" for d in paper.get("dois", [])]
    seen: set[str] = set()
    return [u for u in out if not (u in seen or seen.add(u))][:10]  # type: ignore[func-returns-value]


def first_pages(pdf: bytes, pages: int = 3) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(pdf))
        return " ".join((p.extract_text() or "") for p in reader.pages[:pages])
    except Exception as exc:  # noqa: BLE001 - an odd PDF is still a PDF
        log.debug("could not read a downloaded PDF: %s", exc)
        return ""


def looks_right(pdf: bytes, title: str) -> bool | None:
    """Is this the paper? None when its first pages hold no text (a scan) or the title gives nothing to go by."""
    text = fold(first_pages(pdf))
    if len(text) < 200:
        return None
    if fold(title).replace(" ", "") in text.replace(" ", ""):
        return True
    words = {w for w in fold(title).split() if len(w) > 3}
    if len(words) < 2:
        return None
    return sum(w in text for w in words) / len(words) >= 0.7


def file_name(paper: dict[str, Any], folder: Path) -> str:
    who = (paper.get("authors") or [""])[0]
    who = who.split(",")[0] if "," in who else (who.split() or [""])[-1]
    title = re.sub(r"\s+", " ", re.sub(r"[^\w\s\-]", " ", paper["title"])).strip()[:80].strip()
    stem = " ".join(x for x in (re.sub(r"[^\w\-]", "", who), str(paper.get("year") or ""), title) if x) or paper["id"]
    name, n = f"{stem}.pdf", 1
    while (folder / name).exists():
        n += 1
        name = f"{stem} ({n}).pdf"
    return name


def keep(st: Stemma, paper_id: str, pdf: bytes, how: str, *, sure: bool | None) -> dict[str, Any]:
    """File one PDF under its paper."""
    with st.edit() as d:
        p = next((p for p in d["papers"] if p["id"] == paper_id), None)
        if p is None:
            return {"error": f"No paper {paper_id} on this tree."}
        if p.get("file"):
            st.path("papers", p["file"]).unlink(missing_ok=True)
        p["file"] = file_name(p, st.path("papers"))
        st.path("papers", p["file"]).write_bytes(pdf)
        p.update(state="doubtful" if sure is False else "ok", how=how[:300], kb=round(len(pdf) / 1024))
        p.pop("why", None)
        return dict(p)


def adopt(st: Stemma) -> int:
    """Take in the PDFs a traveller put into papers/ by hand: each goes to the paper whose title it carries."""
    d = st.data()
    known = {p.get("file") for p in d["papers"]}
    n = 0
    for f in sorted(st.path("papers").glob("*.pdf")):
        if f.name in known or f.name.startswith("."):
            continue
        pdf = f.read_bytes()
        hit = next((p for p in d["papers"] if not p.get("file") and looks_right(pdf, p["title"])), None)
        if hit:
            f.unlink()
            keep(st, hit["id"], pdf, "put there by hand", sure=True)
            hit["file"] = "taken"
            n += 1
    return n


def fetch_one(st: Stemma, paper: dict[str, Any], porter: Porter) -> dict[str, Any]:
    """Try every address of one paper and record what came of it."""
    why: list[str] = []
    spare: tuple[bytes, str] | None = None
    answered = False
    for url in addresses(paper):
        if porter.closed(url):
            answered = True
            why.append(f"{porter.door(url)} turns this connection away")
            continue
        if porter.silent(url):
            why.append(f"no connection to {porter.door(url)}")
            continue
        try:
            pdf = porter.pdf(url)
        except httpx.TransportError as exc:
            why.append(f"no connection to {urlsplit(url).netloc} ({type(exc).__name__})")
            continue
        except (_Refused, httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
            answered = True
            why.append(str(exc)[:120])
            continue
        answered = True
        right = looks_right(pdf, paper["title"])
        if right is not False:
            return keep(st, paper["id"], pdf, url, sure=right)
        why.append(f"another document from {urlsplit(url).netloc}")
        spare = spare or (pdf, url)
    if spare:
        return keep(st, paper["id"], *spare, sure=False)
    with st.edit() as d:
        p = next((p for p in d["papers"] if p["id"] == paper["id"]), None)
        if p is None:
            return {}
        p["state"] = "blocked" if answered or not why else "network"
        p["why"] = "; ".join(dict.fromkeys(why))[:400] or "no address known"
        return dict(p)


def download(st: Stemma, *, limit: int = 0, stop: threading.Event | None = None, porter: Porter | None = None,
             seconds: float = 0) -> dict[str, int]:
    """Work through the pending papers, newest first, one at a time. Papers lost to a dropped connection get a second
    round at the end. Stopping and starting again goes on where it was."""
    stop = stop or threading.Event()
    porter = porter or Porter(wait=stop.wait)
    begun, done, dead = time.monotonic(), 0, 0
    adopt(st)
    for states in (("pending",), ("network",)):
        porter.try_again()
        retry = {p["id"] for p in st.queue(st.data(), states)} if states == ("network",) else None
        while not stop.is_set():
            d = st.data()
            todo = [p for p in st.queue(d, states) if retry is None or p["id"] in retry]
            if not todo or (limit and done >= limit) or (seconds and time.monotonic() - begun > seconds):
                break
            paper = todo[0]
            if retry is not None:
                retry.discard(paper["id"])
            got = fetch_one(st, paper, porter)
            done += 1
            dead = dead + 1 if got.get("state") == "network" else 0
            c = st.counts()
            st.emit("stemma.paper", id=paper["id"], title=paper["title"][:200], year=paper.get("year"),
                    state=got.get("state"), file=got.get("file"), why=got.get("why"), saved=c["ok"] + c["doubtful"],
                    left=len(todo) - 1)
            if done % 10 == 0:
                st.publish()
            if dead >= OFFLINE:  # give the connection a minute instead of burning through the list
                st.emit("retry.wait", seconds=60, reason="network")
                porter.wait(60)
                porter.try_again()
                dead = 0
    st.publish()
    return st.counts()
