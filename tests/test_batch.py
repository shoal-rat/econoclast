"""Exercise the CLI and desktop batch bridge with isolated, local mock agents."""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest
from typer.testing import CliRunner

from econoclast import batch
from econoclast.app.api import Api
from econoclast.case import Case
from econoclast.case.store import home
from econoclast.cli import app

# Only published titles as input labels. All agent results are direct test doubles.
TITLES = {
    "one.txt": "Targeting Impact versus Deprivation",
    "retry.txt": "Vintage-Specific Driving Restrictions",
    "hold.txt": "How Credit Constraints Impact Job Finding Rates, Sorting, and Aggregate Output",
    "two.txt": "Big Loans to Small Businesses: Predicting Winners and Losers in an Entrepreneurial Lending Experiment",
}


@pytest.fixture
def fake_queue(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "ECONOCLAST_BACKEND", "ECONOCLAST_MODEL",
                 "ECONOCLAST_CODEX_REASONING_EFFORT", "_ECONOCLAST_PROJECT_CONFIG"):
        monkeypatch.delenv(name, raising=False)
    fake = tmp_path / "fake-codex"
    fake.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import json, os, pathlib, sys, time
        from econoclast.case import Case
        case = Case(os.environ["ECONOCLAST_CASE"])
        root = pathlib.Path(__file__).parent
        assert "exec" in sys.argv and "--json" in sys.argv
        assert not os.environ.get("OPENAI_API_KEY")
        prompt = sys.stdin.read()
        paper = case.meta()["paper_input"]
        print(json.dumps({{"type": "thread.started", "thread_id": case.id}}), flush=True)
        if "retry.txt" in paper and "resume" not in sys.argv:
            print(json.dumps({{"type": "error", "message": "Invalid API key"}}))
            sys.exit(1)
        if "hold.txt" in paper:
            (root / "held").touch()
            until = time.monotonic() + 30
            while not (root / "release").exists() and time.monotonic() < until:
                time.sleep(0.05)
        if "resume" in sys.argv:
            assert sys.argv[3] == case.id
        from econoclast.arsenal.tools import Arsenal
        a = Arsenal(case)
        if case.meta().get("audit_protocol") == "adaptive_v1":
            # The only supplied text is the published title. Exercise a limited, source-bound close.
            a.read_paper(case.meta()["local_paper"])
            title = case.path("paper/paper.txt").read_text().strip()
            a.mark_target(title)
            a.review_claim("qualitative", dict(context="title", interpretation="title only",
                           counterexample="unavailable", scope="label"), "full text", "check full text",
                           "title only", "single check", quote=title)
        else:
            a.proclaim("classis")
        result = a.pronounce_verdict("Mock CLI complete.", "No audit.", "No evidence.", [])
        assert "error" not in result, result
        print(json.dumps({{"type": "turn.completed"}}))
    """))
    fake.chmod(0o755)
    # Pin both paths in the child process. The parent test fixture's monkeypatches
    # to binary discovery do not cross a subprocess boundary.
    (home() / "config.yaml").write_text(json.dumps({
        "backend": "codex", "codex_binary": str(fake), "claude_binary": "off",
        "browser_mcp": False, "permissions": "guarded", "pack_after": False,
        "region_guard": False, "auto_resume": 0, "subagents": False,
    }))
    for name, title in TITLES.items():
        (tmp_path / name).write_text(title)
    return tmp_path


def cli(*args):
    return subprocess.run([sys.executable, "-m", "econoclast", "batch", *args],
                          capture_output=True, text=True, timeout=90)


def wait_until(read, accept):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        value = read()
        if accept(value):
            return value
        time.sleep(0.1)
    pytest.fail(f"Timed out waiting for the queue: {read()}")


def test_cli_batch_continues_after_failure_and_resumes_only_incomplete_cases(fake_queue):
    source = fake_queue / "papers.txt"
    source.write_text("retry.txt\none.txt\none.txt\n")
    result = cli(str(source), "--lang", "zh", "--backend", "codex")
    plan = batch.latest()
    assert result.returncode == 1 and plan["status"] == "partial", (result, plan)
    failed, success, duplicate = plan["rows"]
    assert [r["status"] for r in plan["rows"]] == ["failed", "done", "duplicate"]
    assert failed["error"] == "auth" and not duplicate["case_id"]
    assert failed["case_id"] != success["case_id"]
    first = Case.load(failed["case_id"])
    second = Case.load(success["case_id"])
    assert second.meta()["lang"] == "zh"
    folder = batch.folder(plan["id"])
    assert (folder / success["report"]).is_file()
    assert success["report"] in (folder / "index.html").read_text()
    result = cli("--resume", plan["id"])
    assert result.returncode == 0, result
    assert json.loads((folder / "summary.json").read_text())["status"] == "done"
    assert first.meta()["attempt"] == 2 and second.meta()["attempt"] == 1
    assert first.meta()["session_id"] == first.id and second.meta()["session_id"] == second.id


def test_preview_validates_manifest_and_escapes_titles_without_running_agents(fake_queue):
    source = fake_queue / "papers.csv"
    (fake_queue / "panel.csv").write_text("n,y\n1,2\n")
    source.write_text("paper,data,claim\none.txt,panel.csv,check me\nmissing.pdf,,\n"
                      "<script>alert(1)</script>,,\n")
    result = cli(str(source), "--preview")
    assert result.returncode == 0, result
    plan = batch.latest()
    assert plan["status"] == "paused"
    assert [r["status"] for r in plan["rows"]] == ["pending", "invalid", "pending"]
    valid = Case.load(plan["rows"][0]["case_id"])
    assert valid.meta()["claim"] == "check me"
    assert valid.path("offerings", "panel.csv").is_file()
    assert not valid.path("agent.log").exists()
    html = (batch.folder(plan["id"]) / "index.html").read_text()
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_desktop_batch_pause_and_resume(fake_queue):
    api = Api()
    assert api.batch_status("") is None
    assert api.begin_batch({"papers": []}) == {"error": "no_paper"}
    plan = api.begin_batch({"papers": [str(fake_queue / f"{p}.txt") for p in ("hold", "two")],
                            "backend": "codex", "lang": "zh", "depth": "swift"})
    assert plan["status"] == "queued", plan
    bid = plan["id"]
    try:
        wait_until(lambda: (fake_queue / "held").exists(), bool)
        assert api.resume_batch(bid)["pid"] == plan["pid"]
        api.pause_batch(bid)
    finally:
        (fake_queue / "release").touch()
    plan = wait_until(lambda: api.batch_status(bid), lambda x: x["status"] not in batch.ACTIVE)
    assert plan["status"] == "paused", plan
    assert [r["status"] for r in plan["rows"]] == ["done", "pending"]
    assert api.resume_batch(bid)["status"] == "queued"
    final = wait_until(lambda: api.batch_status(""), lambda x: x["status"] not in batch.ACTIVE)
    assert final["status"] == "done", final
    for row in final["rows"]:
        meta = api.open_case(row["case_id"])["meta"]
        assert meta["attempt"] == 1 and meta["lang"] == "zh" and meta["depth"] == "swift"
        assert meta["backend_used"] == "codex" and meta["model"] is None


@pytest.fixture
def local_screen(tmp_path, monkeypatch):
    """Guard unit tests against provider calls, external parsers and accidental network I/O."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ECONOCLAST_GROBID_URL", "https://parser.invalid")

    def forbidden(*args, **kwargs):
        pytest.fail("A local screen attempted to use an agent, external parser or network")

    monkeypatch.setattr(batch, "launch_detached", forbidden)
    monkeypatch.setattr("econoclast.tesserae.grobid.extract_grobid", forbidden)
    monkeypatch.setattr("socket.socket.connect", forbidden)
    monkeypatch.setattr("subprocess.Popen", forbidden)
    for name, title in TITLES.items():
        (tmp_path / name).write_text(title)
    return tmp_path


def test_local_screen_cli_no_external_parser_model_or_score(local_screen, monkeypatch):
    from econoclast.tesserae import grobid, pdf

    def local_parser(path):
        assert not grobid.grobid_url()
        return {"text": Path(path).read_text(), "tables": [], "backend": "local"}

    # Mock only the PDF decoder, preserving the normal GROBID selection path.
    monkeypatch.setattr(pdf, "_extract_pymupdf", local_parser)
    (local_screen / "title.pdf").write_text(TITLES["one.txt"])
    source = local_screen / "list.txt"
    source.write_text("title.pdf\n")
    result = CliRunner().invoke(app, ["batch", "--screen", str(source)])
    assert result.exit_code == 0, (result.output, result.exception)
    plan = batch.latest()
    assert plan["screen"] and plan["status"] == "done"
    row, = plan["rows"]
    assert row["status"] == "screened" and row.get("score") is None
    case = Case.load(row["case_id"])
    assert case.meta()["screen_only"] and case.verdict() is None
    assert not case.path("agent.log").exists()
    assert not any(e["kind"] in ("session", "verdict", "case.opened") for e in case.events())
    report = json.loads(case.path("tabula.json").read_text())
    version = report["screen"]["version"]
    assert version == {"format": "pdf", "source": "input.pdf", "location": case.meta()["local_paper"]}
    assert not report["fragility"] and not report["verdict"]
    assert not Api().open_case(case.id)["fragility"]
    assert case.summary().get("score") is None
    html = case.path("tabula.html").read_text()
    md = case.path("tabula.md").read_text()
    assert version["source"] in html and version["source"] in md
    assert "<div class=score>" not in html and "<div class=band>" not in html
    assert "/100" not in md


def test_local_screen_isolates_bad_rows_and_retries_only_unfinished(local_screen, monkeypatch):
    from econoclast.arsenal.tools import Arsenal

    read = Arsenal.read_paper
    calls = []

    def fail_first(self, path):
        calls.append(self.case.id)
        if len(calls) == 1:
            raise ValueError("decoder failed")
        return read(self, path)

    monkeypatch.setattr(Arsenal, "read_paper", fail_first)
    source = local_screen / "inputs.csv"
    source.write_text("paper,data\n10.1257/aer.20221650,\nhttps://doi.org/10.1257/aer.20221650,\n"
                      "retry.txt,\none.txt,https://doi.org/10.7910/DVN/X\none.txt,\n")
    result = CliRunner().invoke(app, ["batch", "--screen", str(source)])
    assert result.exit_code == 1, result.output
    plan = batch.latest()
    rows = plan["rows"]
    assert plan["status"] == "partial"
    assert [r["status"] for r in rows] == ["invalid"] * 2 + ["failed", "screened", "duplicate"]
    assert all(not row["case_id"] for row in rows[:2])
    failed = Case.load(rows[2]["case_id"])
    assert failed.meta()["failure"] == "screen_failed"
    assert not failed.claim()
    assert not Api().resume(failed.id)["ok"]
    assert calls == [failed.id, rows[3]["case_id"]]
    assert not Case.load(rows[3]["case_id"]).meta().get("data_input")  # a screen reads the paper, never the data beside it
    # Resuming without --screen must preserve the original local-only mode.
    resumed = CliRunner().invoke(app, ["batch", "--resume", plan["id"]])
    assert resumed.exit_code == 1  # invalid manifest rows remain
    plan = batch.status(plan["id"])
    assert plan["screen"] and plan["rows"][2]["status"] == "screened"
    assert not plan["rows"][2].get("error") and not failed.meta().get("failure")
    assert calls == [failed.id, rows[3]["case_id"], failed.id]


def test_screen_option_refuses_to_resume_agent_queue(local_screen):
    plan = batch.create([{"paper": "one.txt"}], local_screen, lang="en", backend="codex", depth="swift")
    result = CliRunner().invoke(app, ["batch", "--screen", "--resume", plan["id"]])
    assert result.exit_code == 2 and "agent" in result.output
    same = batch.status(plan["id"])
    assert not same["screen"] and same["status"] == "paused"
    assert same["rows"] == plan["rows"]


def test_catalog_error_pauses_before_next_paper(tmp_path, monkeypatch):
    from econoclast.sicarius import classify

    plan = batch.create([{"paper": TITLES[k]} for k in ("one.txt", "two.txt")],
                        tmp_path, lang="en", backend="codex", depth="swift")
    attempts = []

    def unavailable(case, *, resume):
        attempts.append(case.id)
        case.update_meta(status="failed", failure=classify("model_not_in_accessible_catalog", 1))
        return 123

    monkeypatch.setattr(batch, "launch_detached", unavailable)
    monkeypatch.setattr(batch.os, "waitpid", lambda pid, options: (pid, 1))
    result = batch.start(plan["id"])
    first, second = result["rows"]
    assert result["status"] == "paused" and attempts == [first["case_id"]]
    assert first["status"] == "failed" and first["error"] == "model_unavailable"
    assert second["status"] == "pending" and not Case.load(second["case_id"]).events()
    assert "pid" not in batch.status(plan["id"])


def test_astra_parallel_profile_and_resume(fake_queue):
    source = fake_queue / "files.txt"
    source.write_text("one.txt\ntwo.txt\nretry.txt\none.txt\n")
    assert cli(str(source), "--no-astra-max", "--jobs", "2").returncode == 2
    result = cli(str(source), "--jobs", "2")
    plan = batch.latest()
    assert result.returncode == 1
    assert [r["status"] for r in plan["rows"]] == ["done", "done", "failed", "duplicate"]
    assert plan["jobs"] == 2 and plan["astra_max"] and plan["research"]
    for row in plan["rows"][:3]:
        meta = Case.load(row["case_id"]).meta()
        assert meta["requested_model"] == "gpt-6.3-astra"
        assert meta["requested_reasoning_effort"] == "max" and meta["review_mode"] == "single"
        assert meta["research"] and not meta.get("case_materials_only")
    assert cli("--resume", plan["id"], "--jobs", "2").returncode == 0
    assert [r["status"] for r in batch.latest()["rows"]] == ["done", "done", "done", "duplicate"]
    assert [Case.load(r["case_id"]).meta()["attempt"] for r in plan["rows"][:3]] == [1, 1, 2]


@pytest.mark.parametrize("research", [False, True])
def test_max_submission_directory_staging(tmp_path, research):
    folder = tmp_path / "materials"
    folder.mkdir()
    (folder / "README.txt").write_text("input")
    (folder / "link").symlink_to(folder / "README.txt")
    (folder / ".env").write_text("private")
    (folder / "credentials.json").write_text("{}")
    (tmp_path / "paper.txt").write_text(TITLES["one.txt"])
    plan = batch.create([{"paper": "paper.txt", "data": "materials"},
                         {"paper": "doi:10.1093/restud/rdz031"}],
                        tmp_path, lang="zh", backend="auto", depth="thorough",
                        astra_max=True, research=research)
    first, second = plan["rows"]
    case = Case.load(first["case_id"])
    assert plan["research"] is research and case.meta()["research"] is research
    assert case.meta()["data_input"] == "offerings/materials"
    assert case.path("offerings", "materials", "README.txt").read_text() == "input"
    assert {p.name for p in case.path("offerings", "materials").iterdir()} == {"README.txt"}
    assert second["status"] == ("pending" if research else "invalid")
