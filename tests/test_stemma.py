"""The family tree: people, merged papers, the one-by-one downloader, and a whole run with a fake agent."""

from __future__ import annotations

import asyncio
import io
import json
import sys
import textwrap
import threading

import httpx
import pytest

from econoclast import batch
from econoclast.app.api import Api
from econoclast.case import Case
from econoclast.config import Settings
from econoclast.sicarius import runner
from econoclast.stemma import Stemma, data_for, list_stemmata, same_person, sources
from econoclast.stemma import download as dl
from econoclast.stemma.agent import begin, brief
from econoclast.stemma.draw import page, tree
from econoclast.stemma.tools import Genealogy


def pdf(text: str) -> bytes:
    from reportlab.pdfgen import canvas

    out = io.BytesIO()
    c = canvas.Canvas(out)
    for i, line in enumerate(textwrap.wrap(text + " An abstract about nothing in particular, long enough to be read as text." * 4, 80)):
        c.drawString(40, 800 - 14 * i, line)
    c.save()
    return out.getvalue()


def porter(answers: dict) -> tuple[dl.Porter, list[str]]:
    asked: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        got = answers.get(str(request.url), 404)
        if isinstance(got, Exception):
            raise got
        return httpx.Response(got) if isinstance(got, int) else httpx.Response(200, content=got)

    client = httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=True)
    return dl.Porter(gap=0, client=client, wait=lambda s: None), asked


@pytest.mark.parametrize("a, b, same", [
    ("Zhang Wei", "Wei Zhang", True), ("E. Duflo", "Esther Duflo", True), ("Li Xiaoming", "Xiao-Ming Li", True),
    ("Daron Acemoglu", "Daron Acemoğlu", True), ("John A. List", "List, John", True), ("张伟", "张伟", True),
    ("Esther Duflo", "Annie Duflo", False), ("Wei Zhang", "Wei Zhao", False), ("张伟", "张维", False), ("E. D.", "Esther Duflo", False)])
def test_names(a, b, same):
    assert same_person(a, b) is same


def test_tree_people_are_completed_and_linked():
    st = Stemma.start(institution="Somewhere")
    out = st.record_people([{"name": "Ana Lopez", "unit": "Economics"}, {"name": "Bo Chen", "unit": "Economics"},
                            {"name": "Old Master", "collect": False}],
                           [{"from": "Old Master", "to": "Ana Lopez", "source": "CV"}, {"from": "Nobody", "to": "Bo Chen"}])
    assert out["new"] == 3 and out["links"] == 1 and out["links_not_understood"][0]["from"] == "Nobody"
    again = st.record_people([{"name": "Ana López", "ids": {"openalex": "A1"}}, {"id": "p1", "ids": {"openalex": ["A2"]}}])
    assert again["new"] == 0 and st.data()["people"][0]["ids"]["openalex"] == ["A1", "A2"]
    st.record_people([{"name": "Ana Lopez", "unit": "Physics"}])  # a namesake elsewhere in the house is somebody else
    d = st.data()
    assert len(d["people"]) == 4 and st.person(d, "Ana Lopez") is None and st.person(d, "p1")["unit"] == "Economics"


def test_a_namesakes_id_comes_off_again():
    st = Stemma.start(name="Ana Lopez")
    st.record_people([{"name": "Ana Lopez", "ids": {"openalex": ["A1", "A2"], "orcid": "0000-1"}}])
    st.record_people([{"name": "Ana Lopez", "ids": {"orcid": "0000-2"}, "not_ids": ["A2", "0000-1"]}])
    assert st.data()["people"][0]["ids"] == {"openalex": ["A1"], "orcid": ["0000-2"]}


def test_versions_merge_and_coauthors_share_a_paper():
    st = Stemma.start(name="Ana Lopez")
    st.record_people([{"name": "Ana Lopez"}, {"name": "Bo Chen"}])
    st.add_papers("Ana Lopez", [
        {"title": "Wages and <i>Weather</i>: Evidence", "year": 2026, "doi": "10.1/WP", "type": "preprint", "urls": ["https://a.org/wp.pdf"], "citations": 1},
        {"title": "Wages and weather: evidence", "year": 2019, "doi": "https://doi.org/10.1/final", "type": "article", "venue": "J", "citations": 90},
        {"title": "Introduction", "doi": "10.1/i1"}, {"title": "Introduction", "doi": "10.1/i2"}])
    out = st.add_papers("Bo Chen", [{"title": "A new title altogether", "doi": "10.1/final"}])
    papers = st.data()["papers"]
    assert out["merged"] == 1 and len(papers) == 3
    p = papers[0]
    assert p["dois"] == ["10.1/wp", "10.1/final"] and p["by"] == ["p1", "p2"] and p["year"] == 2019 and p["urls"] == ["https://a.org/wp.pdf"]
    st.drop_papers([p["id"]], "a namesake", person="Bo Chen")
    assert st.data()["papers"][0]["by"] == ["p1"]
    st.drop_papers([p["id"]], "not a paper")
    assert st.counts()["papers"] == 2


def test_download_checks_what_it_got_and_goes_on_where_it_stopped():
    st = Stemma.start(name="Ana Lopez")
    st.record_people([{"name": "Ana Lopez"}])
    st.add_papers("Ana Lopez", [
        {"title": "Tariffs and textile towns", "year": 2025, "urls": ["https://x.org/landing"]},
        {"title": "Harbour dues reconsidered", "year": 2024, "urls": ["https://x.org/wrong.pdf"], "data": ["https://doi.org/10.5/data"]},
        {"title": "Lost behind the paywall", "year": 2023, "doi": "10.9/pay"},
        {"title": "Flaky connection economics", "year": 2022, "urls": ["https://flaky.org/a.pdf"]}])
    p, asked = porter({
        "https://x.org/landing": b'<html><meta name="citation_pdf_url" content="https://x.org/real.pdf"></html>',
        "https://x.org/real.pdf": pdf("Tariffs and Textile Towns by Ana Lopez"),
        "https://x.org/wrong.pdf": pdf("Minutes of the parish council"),
        "https://doi.org/10.9/pay": 403, "https://flaky.org/a.pdf": httpx.ConnectError("reset")})
    first = dl.download(st, limit=1, porter=p)
    assert first["ok"] == 1 and first["pending"] == 3
    done = dl.download(st, porter=p)
    assert (done["ok"], done["doubtful"], done["blocked"], done["network"]) == (1, 1, 1, 1)
    assert asked.count("https://x.org/real.pdf") == 1 and asked.count("https://flaky.org/a.pdf") > 1  # a second round for lost connections
    files = sorted(f.name for f in st.path("papers").glob("*.pdf"))
    assert files == ["2024 Harbour dues reconsidered.pdf", "2025 Tariffs and textile towns.pdf"]
    rows = batch.read_list(st.path("papers.csv"))
    assert len(rows) == 2 and rows[1]["data"] == "https://doi.org/10.5/data"
    plan = batch.create([{"paper": str(st.path("papers", f))} for f in files], st.root, lang="en", backend="claude", depth="swift")
    assert Case.load(plan["rows"][0]["case_id"]).meta()["data_input"] == "https://doi.org/10.5/data"  # the app hands over bare paths
    assert data_for(st.path("papers", files[0])) == "https://doi.org/10.5/data" and data_for(st.path("index.html")) == ""


def test_a_dead_line_is_waited_for_and_a_finished_tree_can_be_taken_up_again():
    st = Stemma.start(name="Ana Lopez")
    st.record_people([{"name": "Ana Lopez"}])
    st.add_papers("Ana Lopez", [{"title": f"Paper number {n} on ports", "urls": [f"https://h{i}.org/{n}.pdf"]}
                                for i, n in enumerate(("one", "two", "three", "four", "five", "six"))])
    p, asked = porter({f"https://h{i}.org/{n}.pdf": httpx.ConnectError("down") for i, n in enumerate(("one", "two", "three", "four", "five", "six"))})
    waits = []
    p.wait = waits.append
    assert dl.download(st, porter=p)["network"] == 6 and waits.count(60) == 2
    st.update_meta(status="done", phase="chase", chase_done=True)
    st.reopen()
    assert st.meta()["phase"] == "download" and st.counts()["pending"] == 6 and st.verdict() is None


def test_a_file_put_there_by_hand_finds_its_paper():
    st = Stemma.start(name="Ana Lopez")
    st.record_people([{"name": "Ana Lopez"}])
    st.add_papers("Ana Lopez", [{"title": "Lost behind the paywall", "year": 2023, "doi": "10.9/pay"}])
    st.path("papers", "download (3).pdf").write_bytes(pdf("Lost behind the Paywall, Journal of Locks"))
    assert dl.download(st, porter=porter({})[0])["ok"] == 1
    assert [f.name for f in st.path("papers").glob("*.pdf")] == ["2023 Lost behind the paywall.pdf"]


def test_a_host_that_refuses_is_left_alone():
    p, asked = porter({f"https://no.org/{i}.pdf": 403 for i in range(6)})
    st = Stemma.start(name="A B")
    st.record_people([{"name": "A B"}])
    st.add_papers("A B", [{"title": f"Refused paper number {i}", "urls": [f"https://no.org/{i}.pdf"]} for i in range(6)])
    assert dl.download(st, porter=p)["blocked"] == 6 and len(asked) == dl.REFUSALS
    assert dl.addresses({"dois": ["10.48550/arxiv.2401.1", "10.3386/w100"], "urls": ["https://arxiv.org/abs/2401.1", "ftp://x"]}) == [
        "https://arxiv.org/pdf/2401.1", "https://www.nber.org/system/files/working_papers/w100/w100.pdf",
        "https://doi.org/10.48550/arxiv.2401.1", "https://doi.org/10.3386/w100"]


def _openalex(monkeypatch, pages: dict):
    calls = []

    def get(url, params=None, **_):
        calls.append((url, dict(params or {})))
        kind = url.rsplit("/", 1)[-1]
        return httpx.Response(200, json={"results": pages[kind][params.get("page", 1) - 1] if kind in pages else []},
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(sources.httpx, "get", get)
    return calls


def _author(i, name, **kw):
    return {"id": f"https://openalex.org/A{i}", "display_name": name, "works_count": 10, "affiliations": [
        {"institution": {"display_name": "Somewhere University"}, "years": [2020, 2024]}], "topics": [], **kw}


def test_a_roster_is_matched_in_one_listing(monkeypatch):
    crowd = [_author(100 + i, f"Person Number{i}") for i in range(198)] + [_author(1, "Lopez, Ana"), _author(2, "A. Lopez")]
    calls = _openalex(monkeypatch, {"authors": [crowd, [_author(3, "Xiao-Ming Li")]]})
    found = sources.match_people(["Ana Lopez", "Li Xiaoming", "Missing Person"], "I9", ["economics"])
    assert [r["openalex"] for r in found["Ana Lopez"]] == ["A1", "A2"] and [r["openalex"] for r in found["Li Xiaoming"]] == ["A3"]
    assert found["Missing Person"] == [] and len(calls) == 2 and "topics.field.id:20" in calls[0][1]["filter"]


def test_works_come_with_open_copies_and_their_data(monkeypatch):
    def work(title, kind="article", **kw):
        return {"id": "W1", "title": title, "type": kind, "publication_year": 2024, "authorships": [{"author": {"display_name": "Ana Lopez"}}],
                "primary_topic": {"field": {"display_name": "Economics"}}, "cited_by_count": 3, "locations": [], **kw}

    _openalex(monkeypatch, {"works": [[
        work("Tariffs and textile towns", doi="https://doi.org/10.1234/a", locations=[
            {"is_oa": False, "pdf_url": "https://pay.org/a.pdf"},
            {"is_oa": True, "pdf_url": None, "landing_page_url": "https://open.org/a", "source": {"display_name": "Repo"}},
            {"is_oa": True, "pdf_url": "https://open.org/a.pdf"}]),
        work("Replication data for: Tariffs and Textile Towns", "dataset", doi="https://doi.org/10.7910/DVN/X"),
        work("An old paper registered again", "report", doi="https://doi.org/10.1920/wp.1"),
        work("An Old Paper, Registered Again", publication_year=2011, cited_by_count=500)]]})
    st = Stemma.start(name="Ana Lopez", since=2020)
    g = Genealogy(st)
    g.record_people([{"name": "Ana Lopez", "ids": {"openalex": ["A1"]}}, {"name": "No Entry"}])
    out = g.gather_works()
    assert out["people"][0]["found"] == 3 and out["left_out_as_older"] == 1 and out["papers_on_tree"] == 1 and "error" in g.gather_works()  # nobody is fetched twice
    p = st.data()["papers"][0]
    assert p["urls"] == ["https://open.org/a.pdf", "https://open.org/a", "https://pay.org/a.pdf"]
    assert p["data"] == ["https://doi.org/10.7910/DVN/X"] and p["dois"] == ["10.1234/a"]


def test_an_empty_allowance_is_said_plainly(monkeypatch):
    monkeypatch.setattr(sources.httpx, "get", lambda url, **k: httpx.Response(429, headers={"x-ratelimit-remaining": "0"},
                                                                              request=httpx.Request("GET", url)))
    with pytest.raises(sources.OutOfBudget, match="midnight UTC"):
        sources.works(["A1"])


def test_the_page_escapes_what_the_web_said_and_draws_both_kinds_of_tree():
    st = Stemma.start(name="<b>Ana</b>", lang="zh")
    assert "谱系图上还没有人" in page(st.meta(), st.data())
    st.record_people([{"name": "<script>x</script>"}, {"name": "Teacher", "collect": False}], [{"from": "Teacher", "to": "p1"}])
    st.add_papers("p1", [{"title": "<img src=x onerror=alert(1)> prices", "authors": ["Ana & Co", "Bo Chen"], "data": ["javascript:alert(1)"]}])
    html = page(st.meta(), st.data())
    assert "<script>" not in html and "<img" not in html and "javascript:" not in html and "Teacher" in html and "Bo Chen" in html
    house = Stemma.start(institution="House")
    house.record_people([{"name": f"P {c}ole", "unit": u} for c, u in zip("abcd", "XXYY", strict=True)], [{"from": "p1", "to": "p4"}])
    svg = tree(house.meta(), house.data())
    assert svg.count("<circle") == 1 and "X · 2" in svg and "nan" not in svg


FAKE = """\
#!%(py)s
import sys, json, pathlib
sys.path.insert(0, %(src)r)
text = sys.stdin.read()
from econoclast.stemma import Stemma
from econoclast.stemma.tools import Genealogy
st = Stemma(pathlib.Path.cwd()); g = Genealogy(st)
phase = st.meta()["phase"]
print(json.dumps({"type": "system", "subtype": "init", "session_id": "s-" + phase, "model": "m", "mcp_servers": [], "tools": []}), flush=True)
with open("seen.txt", "a") as fh: fh.write(phase + "|" + " ".join(sys.argv[1:]).replace("\\n", " ") + "\\n")
if phase == "tree":
    if not st.data()["people"]:
        g.record_people([{"name": "Ana Lopez"}])
        g.gather_works("Ana Lopez", [{"title": "Tariffs and textile towns", "year": 2025, "url": "https://x.org/a.pdf"},
                                     {"title": "Lost behind the paywall", "year": 2023, "doi": "10.9/pay"}])
        %(first)s
    g.close("One scholar.")
else:
    g.close("Nothing open.")
print(json.dumps({"type": "result", "subtype": "success", "result": "done", "num_turns": 1, "usage": {}}), flush=True)
"""


def _agent(tmp_path, monkeypatch, first="pass") -> Settings:
    from pathlib import Path

    import econoclast

    fake = tmp_path / "claude"
    fake.write_text(FAKE % {"py": sys.executable, "src": str(Path(econoclast.__file__).parents[1]), "first": first})
    fake.chmod(0o755)
    p, _ = porter({"https://x.org/a.pdf": pdf("Tariffs and textile towns"), "https://doi.org/10.9/pay": 403})
    monkeypatch.setattr(dl, "Porter", lambda **k: p)
    s = Settings(backend="claude", claude_binary=str(fake), browser_mcp=False, auto_resume=0, region_guard=False)
    monkeypatch.setattr(Settings, "load", classmethod(lambda cls, path=None: s))
    return s


def test_tree_then_papers_then_stragglers(tmp_path, monkeypatch):
    s = _agent(tmp_path, monkeypatch)
    st = Stemma.start(name="Ana Lopez", institution="Somewhere", backend="claude")
    assert begin(st, s) == ""
    assert runner(st.root).run() == "done"
    meta, c = st.meta(), st.counts()
    assert meta["status"] == "done" and meta["phase"] == "chase" and (c["ok"], c["blocked"]) == (1, 1)
    assert [e["phase"] for e in st.events() if e["kind"] == "stemma.phase"] == ["tree", "download", "chase"]
    assert sum(e["kind"] == "case.closed" for e in st.events()) == 1
    lines = st.path("seen.txt").read_text().splitlines()
    assert len(lines) == 2 and "--resume" not in lines[1] and "Task,Agent" in lines[0]
    assert "Lost behind the paywall" in st.path("index.html").read_text() and not st.path("tabula.html").exists()
    assert list_stemmata()[0]["ok"] == 1


def test_a_stopped_tree_goes_on_and_tree_only_waits(tmp_path, monkeypatch):
    s = _agent(tmp_path, monkeypatch, first="sys.stderr.write('usage limit reached'); sys.exit(1)")
    st = Stemma.start(name="Ana Lopez", backend="claude")
    begin(st, s)
    st.update_meta(tree_only=True, chase=False)
    assert runner(st.root).run() == "failed" and st.meta()["failure"] == "limit" and st.meta()["resumable"]
    assert runner(st.root).run(resume="manual") == "done"  # the tree, and no further
    assert "--resume s-tree" in st.path("seen.txt").read_text().splitlines()[1] and st.counts()["pending"] == 2
    assert runner(st.root).run(resume="manual") == "done" and st.counts()["ok"] == 1
    assert len(st.path("seen.txt").read_text().splitlines()) == 2  # no agent for the download, none for the chase


def test_stopping_during_the_download(tmp_path, monkeypatch):
    s = _agent(tmp_path, monkeypatch)
    st = Stemma.start(name="Ana Lopez", backend="claude")
    begin(st, s)
    run = runner(st.root)
    begun = threading.Event()

    def slow(stemma, *, stop, **_):
        begun.set()
        stop.wait(20)
        return stemma.counts()

    monkeypatch.setattr("econoclast.stemma.agent.download", slow)
    t = run.start()
    assert begun.wait(30)
    run.abort()
    t.join(20)
    assert st.meta()["status"] == "aborted" and st.meta()["phase"] == "download" and st.meta()["resumable"]


def _tools(server) -> set[str]:
    return {t.name for t in asyncio.run(server.list_tools())}


def test_both_doors_offer_the_tree(monkeypatch):
    from econoclast.arsenal.server import build_server

    st = Stemma.start(institution="Somewhere")
    own = _tools(build_server(str(st.root)))
    assert "match_roster" in own and not own & {"open_stemma", "inflict_wound", "download_papers"}
    case = Case.create(paper="x")
    assert "find_scholar" not in _tools(build_server(str(case.root)))
    case.update_meta(status="attached")
    assert {"open_stemma", "download_papers", "open_case", "gather_works"} <= _tools(build_server(str(case.root)))
    g = Genealogy()
    with pytest.raises(ValueError, match="open_stemma"):
        g.list_papers()
    got = g.open(name="Ana Lopez", institution="Somewhere", lang="zh")
    assert "Simplified Chinese" in got["standing_orders"] and Stemma.load(got["stemma"]).meta()["status"] == "attached"


def test_the_app_door(monkeypatch):
    started = []
    monkeypatch.setattr("econoclast.sicarius.launch_detached", lambda st, resume=False: started.append((st.id, resume)))
    monkeypatch.setattr("econoclast.stemma.agent.begin", lambda st, s: "")
    api = Api(Settings())
    assert api.begin_stemma({"name": " "}) == {"error": "stemma_empty"}
    sid = api.begin_stemma({"institution": "Somewhere", "since": "2019", "limit": "all", "lang": "zh"})["id"]
    st = Stemma.load(sid)
    assert started == [(sid, False)] and st.meta()["since"] == 2019 and st.meta()["limit"] == 0
    st.record_people([{"name": "Ana Lopez"}])
    view = api.stemma(sid)
    assert view["people"] == 1 and view["tree"].startswith("<svg") and view["events"] and json.dumps(view)
    assert api.stemma(sid, view["events"][-1]["seq"] + 1)["events"] == [] and api.stemma_papers(sid) == []
    st.update_meta(status="aborted")
    assert api.resume_stemma(sid) == {"id": sid} and api.resume_stemma(sid) == {"error": "running"} and started[-1] == (sid, True)
    for bad in ("..", "../x", ""):
        with pytest.raises((ValueError, FileNotFoundError)):
            api.stemma(bad)
    monkeypatch.setattr("econoclast.stemma.agent.begin", lambda st, s: "no_agent")
    assert api.begin_stemma({"name": "A B"}) == {"error": "no_agent"} and len(list_stemmata()) == 1


def test_the_second_search_keeps_to_what_was_asked_for():
    st = Stemma.start(name="Ana Lopez", limit=1)
    st.record_people([{"name": "Ana Lopez"}])
    st.add_papers("Ana Lopez", [{"title": "Tariffs and textile towns", "year": 2025}, {"title": "Harbour dues reconsidered", "year": 2001}])
    assert dl.download(st, porter=porter({})[0])["blocked"] == 1
    text = brief(st, "chase")
    assert "asked for 1 papers" in text and "the 1 marked pending are left for later" in text
    st.update_meta(limit=0)
    assert "left for later" not in brief(st, "chase")
