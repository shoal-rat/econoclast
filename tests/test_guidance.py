"""Routing, diagnostic receipts and MCP content contracts, independent of model calls."""

from __future__ import annotations

import asyncio
import base64
import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageOps

from econoclast.arsenal.doctrine import doctrine, resume_brief
from econoclast.arsenal.guidance import focus_checks
from econoclast.arsenal.server import build_server
from econoclast.arsenal.tools import Arsenal
from econoclast.case.grounding import artifact_ref
from econoclast.case.store import Case
from econoclast.config import Settings
from econoclast.sicarius import Hunt
from econoclast.tesserae.panels import compare_panels, inspect


def test_checks_follow_the_confirmed_design_and_focus_not_the_paper_text():
    assert not focus_checks(design="we did checks later")
    assert set(focus_checks(design="经济史，双重差分")) == {"archive", "did"}
    assert set(focus_checks(design="口述史")) == {"qualitative"}
    assert list(focus_checks("noise,figures,iv", design="DiD")) == ["noise", "figures", "iv"]
    assert not focus_checks("unknown", design="IV")
    assert "TWFE" not in doctrine(lang="zh", minutes=15, has_subagents=False)


def test_visit_by_need_and_resume():
    case = Case.create(paper="token")
    case.update_meta(audit_protocol="adaptive_v1", astra_max=True, research=True)
    tool = Arsenal(case)
    target = tool.mark_target("token", design="DiD", decisive_test="map", data_availability="unavailable")
    assert set(target["checks"]) == {"no_data", "did"}
    unknown = tool.proclaim("horreum", focus="no-such-check")
    assert not unknown["checks"] and "forger" in unknown["topics"]
    assert "fetch_paper" in tool.proclaim("classis")["orders"]
    assert "multiverse" in tool.proclaim("aula")["orders"]
    assert "figures" in tool.proclaim("classis", focus="figures")["checks"]
    prompt = resume_brief(case, reason="manual")
    assert "horreum -> classis -> aula" in prompt and "Decisive test: map" in prompt
    assert [e["station"] for e in case.events() if e["kind"] == "station"] == ["horreum", "classis", "aula", "classis"]
    assert tool.mark_target("token", design="DiD", decisive_test="map", data_availability="unavailable")["reused"]


def test_research_tools_at_start_and_resume():
    case = Case.create(paper="record", backend="codex")
    case.update_meta(astra_max=True, research=True)
    hunt = Hunt(case, Settings(codex_binary=sys.executable))
    tools = asyncio.run(build_server(str(case.root)).list_tools())
    required = {"table_constraints", "inspect_figure", "fetch_paper", "run_submission", "forensics_data",
                "fetch_dataset", "public_series", "prepare_environment", "table_forensics", "match_source",
                "audit_selection", "fabrica_run", "check_references"}
    assert required <= {tool.name for tool in tools}
    for session in (None, "session"):
        args, prompt, _ = hunt.command(session=session)
        assert 'web_search="live"' in args
        assert "sandbox_workspace_write.network_access=true" in args
        assert not any(v.startswith("mcp_servers.arsenal.enabled_tools=") for v in args)
        assert "Supplied materials only" not in prompt and "never supplied code" not in prompt
        assert "Complete all stations" not in prompt


def _pattern():
    # Pixel transformation unit tests only. No synthetic audit cases or labels.
    image = Image.new("RGB", (180, 110), "white")
    ImageDraw.Draw(image).polygon([(3, 12), (102, 28), (74, 96)], fill="navy")
    return image


def test_blank_pixels_and_reflections():
    image = _pattern()
    assert compare_panels(image, Image.new("RGB", image.size, "white"))["status"] == "insufficient_detail"
    result = compare_panels(image, ImageOps.mirror(image))
    assert result["best_transform_of_second"] == "mirror_x"
    assert not result["identical_rendered_pixels"]
    assert result["scores"]["mirror_x"] > .99 and result["scores"]["identity"] < .5
    changed = image.copy()
    ImageDraw.Draw(changed).rectangle([5, 5, 19, 10], fill="black")
    assert compare_panels(image, changed)["largest_differences_in_first"][0]["box"] == [0, 0, .125, .125]


def test_mcp_returns_image_and_local_artifact_paths():
    case = Case.create(paper="token")
    tool = Arsenal(case)
    case.update_meta(audit_protocol="adaptive_v1")
    case.path("paper", "input.txt").write_text("source-record-12345")
    tool.read_paper("paper/input.txt")
    tool.mark_target("token")
    tool.read_paper("paper/input.txt", detail=True)
    assert case.target()["claim"] == "token"
    path = "paper/pixels.png"
    _pattern().save(case.path(path))
    server = build_server(str(case.root))

    async def check():
        res = await server.call_tool("inspect_figure", dict(path=path, other=path))
        content = res.content if hasattr(res, "content") else res
        assert [c.type for c in content] == ["text", "image", "image"]
        assert base64.b64decode(content[1].data).startswith(b"\x89PNG")
        assert json.loads(content[0].text)["identical_rendered_pixels"]
        await server.call_tool("table_constraints", dict(locator="AER 2019 Table 1 plants",
                                                        n=6065, mean=1.33, sd=1.58, lower=1, upper=5, step=1))
    asyncio.run(check())
    entries = [e for e in case.events() if e.get("about") == "diagnostic"]
    assert [e["status"] for e in entries] == ["compared", "incompatible"]
    assert entries[0]["manifest"][0]["path"] == path
    for entry in entries:
        for item in entry["manifest"]:
            assert set(item) == {"path", "bytes"}
            assert case.path(item["path"]).is_file()
    assert not case.wounds()


@pytest.mark.parametrize("suffix", ["png", "jpg", "pdf"])
def test_diagnostic_paths_allow_absolute_and_case_relative_inputs(tmp_path, suffix):
    case = Case.create(paper="token")
    image = (tmp_path / f"image.{suffix}").resolve()
    _pattern().save(image)
    _pattern().save(case.path("notes", "reference.png"))
    result, images = inspect(case, str(image), other="notes/reference.png")
    assert len(images) == 2
    assert Path(result["panels"][0]["input"]) == image
    assert result["panels"][1]["input"] == "notes/reference.png"
    assert result["sources"][0] == artifact_ref(case.root, image)
    assert set(result["sources"][0]) == {"path", "bytes"}
    assert all(case.path(view["png"]).is_file() for view in result["panels"])


def test_data_and_panel_questions_keep_all_requested_methods():
    from econoclast.arsenal.guidance import target_checks

    checks = target_checks(focus_checks("manipulation,iv"), "未提供", "读图和异常噪音")
    assert set(checks) == {"no_data", "figures", "noise", "manipulation", "iv"}
