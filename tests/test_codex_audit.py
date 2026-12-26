"""Codex audit wiring, offline with stand-ins for every agent and provider."""

from __future__ import annotations

import json
import sys
import textwrap
from types import SimpleNamespace

import pytest

from econoclast.case import Case
from econoclast.config import _PROJECT_CONFIG, Settings
from econoclast.sicarius import Hunt, NoAgent, classify, launch_detached
from econoclast.sicarius.streams import CodexStream


@pytest.fixture
def settings(tmp_path, monkeypatch):
    for name in ("BACKEND", "MODEL", "SUBAGENTS", "CODEX_REASONING_EFFORT"):
        monkeypatch.delenv(f"ECONOCLAST_{name}", raising=False)
    cfg = tmp_path / "econoclast.yaml"
    cfg.write_text(
        "backend: codex\nmodel: gpt-6.3-astra\ncodex_reasoning_effort: ultra\n"
        "claude_binary: /bin/echo\ncodex_binary: /bin/echo\nsubagents: true\n"
        "permissions: guarded\npack_after: false\nbrowser_mcp: false\n"
    )
    return Settings.load(cfg)


def test_codex_auto_honors_config_on_start_and_resume(settings):
    case = Case.create(paper="test", backend="auto")
    hunt = Hunt(case, settings)
    assert hunt.label == "codex"
    for session in (None, "s1"):
        cmd, prompt, _ = hunt.command(session=session)
        assert cmd[cmd.index("-m") + 1] == "gpt-6.3-astra"
        assert 'model_reasoning_effort="ultra"' in cmd
        assert "--dangerously-bypass-approvals-and-sandbox" not in cmd
        assert "conspirator" in prompt.lower() and "Think like the forger" in prompt
        assert ("resume" in cmd) == bool(session)
    settings.codex_binary = "/nonexistent/codex"
    with pytest.raises(NoAgent):
        Hunt(case, settings)
    assert settings.pick_backend("claude") == ("claude", "/bin/echo")


def test_effort_override_and_single_review(tmp_path, settings, monkeypatch):
    monkeypatch.setenv("ECONOCLAST_CODEX_REASONING_EFFORT", "high")
    monkeypatch.setenv("ECONOCLAST_SUBAGENTS", "0")
    settings = Settings.load(tmp_path / "econoclast.yaml")
    cmd, prompt, _ = Hunt(Case.create(paper="test"), settings).command()
    assert 'model_reasoning_effort="high"' in cmd and "features.multi_agent=false" in cmd
    settings.codex_reasoning_effort = settings.model = ""
    cmd, _, _ = Hunt(Case.create(paper="test"), settings).command()
    assert "-m" not in cmd and all("model_reasoning_effort" not in s for s in cmd)
    cmd, _, _ = Hunt(Case.create(paper="test", backend="claude"), settings).command()
    assert "--agents" not in cmd and "--disallowedTools" in cmd


def test_claude_conspirators_get_every_tool(settings):
    settings.model = ""
    cmd, _, _ = Hunt(Case.create(paper="test", backend="claude"), settings).command()
    role = json.loads(cmd[cmd.index("--agents") + 1])["conspirator"]
    assert "tools" not in role and "name fabrication" in role["prompt"]
    assert all("model_reasoning_effort" not in arg for arg in cmd)


def test_codex_waits_and_failed_dispatches_do_not_count_as_reviewers():
    stream = CodexStream()
    events = []
    for i, tool in enumerate(["spawn_agent", "wait", "spawn_agent", "send_input", "close_agent"]):
        item = {"type": "collab_tool_call", "tool": tool, "id": str(i), "prompt": "private excerpt"}
        events.extend(stream.feed({"type": "item.started", "item": item}))
        item["status"] = "failed" if i == 2 else "completed"
        events.extend(stream.feed({"type": "item.completed", "item": item}))
    assert [ev["id"] for ev in events if ev["kind"] == "spawn"] == ["0"]
    assert "private excerpt" not in json.dumps(events)


def test_fake_codex_resumes_and_distinguishes_requested_from_observed(tmp_path, settings):
    binary = tmp_path / "fake-codex"
    binary.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import json, os, sys
        from econoclast.case import Case
        case = Case(os.environ["ECONOCLAST_CASE"])
        prompt = sys.stdin.read()
        assert "pronounce_verdict" in prompt and "Sicarius" in prompt
        assert 'model_reasoning_effort="ultra"' in sys.argv
        assert "_ECONOCLAST_PROJECT_CONFIG" not in os.environ
        print(json.dumps({{"type": "thread.started", "thread_id": "s1"}}), flush=True)
        if "resume" not in sys.argv:
            print(json.dumps({{"type": "error", "message": "connection reset"}}))
            sys.exit(1)
        assert sys.argv[3] == "s1" and "# Resume the hunt" in prompt
        from econoclast.arsenal.tools import Arsenal
        tool = Arsenal(case)
        token = "source-record-12345"
        case.path("paper", "token.txt").write_text(token)
        tool.read_paper("paper/token.txt")
        tool.mark_target(token)
        axes = dict(context=token, interpretation=token, counterexample=token, scope=token)
        tool.review_claim("qualitative", axes, "alt", "test", "no data", "single", quote=token)
        tool.pronounce_verdict("Mock CLI complete.", "No audit.", "No evidence.", [])
        print(json.dumps({{"type": "turn.completed"}}))
    """))
    binary.chmod(0o755)
    case = Case.create(paper="test")
    settings.codex_binary = str(binary)
    settings.resume_backoff = [0]
    assert Hunt(case, settings).run() == "done"
    meta = case.meta()
    assert meta["attempt"] == 2 and meta["model"] is None
    assert meta["requested_model"] == "gpt-6.3-astra" and meta["requested_reasoning_effort"] == "ultra"
    assert meta["review_mode"] == "native_if_available"
    assert not any(e["kind"] == "spawn" for e in case.events())


def test_fast_detached_hunt_preserves_completed_status_and_trusted_config(tmp_path, monkeypatch, settings):
    monkeypatch.chdir(tmp_path)
    case = Case.create(paper="test")
    case.path("econoclast.yaml").write_text("backend: claude\n")

    def immediate(*args, **kwargs):
        assert case.meta()["status"] == "starting"
        monkeypatch.chdir(case.root)
        monkeypatch.setenv(_PROJECT_CONFIG, kwargs["env"][_PROJECT_CONFIG])
        assert Settings.load().backend == "codex"
        assert _PROJECT_CONFIG not in Hunt(case).command()[2]
        case.update_meta(status="done")
        return SimpleNamespace(pid=123)

    monkeypatch.setattr("econoclast.sicarius.subprocess.Popen", immediate)
    assert launch_detached(case) == 123
    assert case.meta()["status"] == "done" and case.meta()["runner_pid"] == 123
    monkeypatch.delenv(_PROJECT_CONFIG)
    assert Settings.load().backend == "auto"  # ignore the case's own YAML


@pytest.mark.parametrize("message", [
    "model_not_in_accessible_catalog",
    "model_not_found",
    "This model is not supported when using Codex",
    "unsupported_value for model_reasoning_effort",
])
def test_model_errors_take_precedence_over_retries(message):
    assert classify(f"stream disconnected: {message}", 1) == "model_unavailable"


def test_structured_catalog_error_keeps_reason_code():
    event, = CodexStream().feed({"type": "turn.failed", "error": {
        "code": "model_not_in_accessible_catalog", "message": "Requested model unavailable"}})
    assert event["kind"] == "agent.error"
    assert classify(event["text"], 1) == "model_unavailable"


def test_catalog_error_on_resume_does_not_discard_session_or_retry(settings, monkeypatch):
    case = Case.create(paper="Targeting Impact versus Deprivation")
    case.update_meta(status="failed", session_id="s1", backend_used="codex", attempt=1)
    hunt = Hunt(case, settings)
    attempts = []

    def unavailable(session, prompt):
        attempts.append(session)
        error = "model_not_in_accessible_catalog"
        return 1, [error], classify(error, 1), None, []

    monkeypatch.setattr(hunt, "_attempt", unavailable)
    assert hunt.run(resume="manual") == "failed"
    assert attempts == ["s1"] and case.meta()["session_id"] == "s1"
    assert case.meta()["resumable"] and case.meta()["failure"] == "model_unavailable"
    assert not any(e["kind"] == "retry.wait" for e in case.events())


def test_screen_only_case_cannot_be_sent_to_an_agent(settings):
    case = Case.create(paper="Targeting Impact versus Deprivation")
    case.update_meta(screen_only=True, status="failed", failure="screen_failed")
    assert not case.claim()
    with pytest.raises(NoAgent):
        Hunt(case, settings)


def test_blocked_arsenal_record_is_distinct_from_a_model_verdict():
    events = CodexStream().feed({"type": "item.completed", "item": {
        "type": "mcp_tool_call", "server": "arsenal", "id": "test", "tool": "read_paper",
        "status": "failed", "error": {"message": "MCP tool call requires approval, but approval policy is never"},
    }})
    assert {"kind": "tool.blocked", "tool": "read_paper"} in events


def test_cli_turn_observed_separately_and_account_identifiers_redacted(settings):
    case = Case.create(paper="")
    hunt = Hunt(case, settings)
    hunt.proc = SimpleNamespace(stderr=iter([
        'auxiliary model=other reasoning_effort="low"\\n',
        '2026-01-01T00:00:00Z INFO session_loop{thread_id=x}:turn{otel.name="session_task.turn" '
        'thread.id=x turn.id=y model=gpt-6.3-astra codex.turn.reasoning_effort=max} '
        'user.email="sample@example.invalid" user.account_id="account-key"\\n',
    ]))
    tail = []
    hunt._drain_stderr(tail)
    assert case.meta()["cli_turns"] == [{"model": "gpt-6.3-astra", "effort": "max"}]
    assert "sample@" not in "".join(tail)
    assert "account-key" not in case.path("agent.stderr.log").read_text()


def test_the_conspirators_hunt_too(settings):
    from econoclast.arsenal.doctrine import CONSPIRATOR_PROMPT

    hunt = Hunt(Case.create(paper="token", backend="codex"), settings)
    assert CONSPIRATOR_PROMPT in hunt.command()[1]


@pytest.mark.parametrize("backend", ["codex", "claude"])
def test_the_standing_orders_reach_the_model_on_start_and_resume(settings, backend):
    case = Case.create(paper="Targeting Impact versus Deprivation", backend=backend, lang="zh")
    hunt = Hunt(case, settings)
    for session in (None, "s1"):
        cmd, stdin, _ = hunt.command(session=session, prompt="Continue the investigation.")
        text = stdin if backend == "codex" else cmd[cmd.index("--append-system-prompt") + 1]
        for line in ("大胆判断造假，不用害怕判断错误", "Think like the forger", "suspected_manipulation", "fraud_odds",
                     "error_or_fraud", "no_data", "mark_target"):
            assert line in text, (session, line)
    assert "Think like the forger" in case.path("MANDATE.md").read_text()


@pytest.mark.parametrize("configured,claude,codex,asked,chosen", [
    ("auto", True, False, "auto", "claude"), ("auto", True, True, "auto", "auto"), ("auto", False, True, "auto", "auto"),
    ("claude", True, True, "auto", "claude"), ("claude", True, True, "codex", "codex"), ("auto", True, False, "codex", "codex")])
def test_whichever_agent_is_installed_hunts_by_default(monkeypatch, configured, claude, codex, asked, chosen):
    monkeypatch.setattr(Settings, "claude_path", lambda self: "/bin/claude" if claude else None)
    monkeypatch.setattr(Settings, "codex_path", lambda self: "/bin/codex" if codex else None)
    assert Settings(backend=configured).choose_backend(asked) == chosen


def test_a_hunt_kept_offline_never_goes_to_claude():
    from typer.testing import CliRunner

    from econoclast.cli import app

    result = CliRunner().invoke(app, ["hunt", "paper", "--backend", "claude", "--no-research"])
    assert result.exit_code == 2 and "needs Codex" in result.output


@pytest.mark.parametrize("terminal", [False, True])
def test_a_plea_with_nobody_to_answer_is_declined_and_the_hunt_goes_on(monkeypatch, tmp_path, terminal):
    import io

    from econoclast import cli

    class Closed(io.StringIO):
        def isatty(self):
            return terminal

    monkeypatch.setenv("ECONOCLAST_HOME", str(tmp_path))
    monkeypatch.setattr("sys.stdin", Closed(""))
    case = Case.create(paper="paper.pdf")
    cli._print_event(case, {"kind": "plea", "plea_id": "ab12", "what": "the data", "why": "a login"})
    answer = [e for e in case.events() if e["kind"] == "plea.answered"][-1]
    assert answer["declined"] is True and case.offering_path("ab12").exists()
