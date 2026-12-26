"""Atomic arithmetic and transport contracts. No simulated manuscripts or audit labels."""

from __future__ import annotations

import math
import sys

import pytest

from econoclast import batch
from econoclast.arsenal.tools import Arsenal
from econoclast.case.store import Case
from econoclast.config import Settings
from econoclast.sicarius import Hunt
from econoclast.tesserae.abacus import check
from econoclast.tesserae.claims import extract_statistics
from econoclast.tesserae.identities import cara_ce, sd_bound, table_checks


def test_bounded_sd_with_rounded_mean():
    assert sd_bound(6065, 1.33, 1, 5, 0.005) == pytest.approx(1.10814, abs=1e-5)
    assert sd_bound(2, 1, 0, 2) == pytest.approx(math.sqrt(2))
    assert sd_bound(2, 1, 1, 1) == 0
    with pytest.raises(ValueError):
        sd_bound(2, 0, 1, 5, 0.005)
    with pytest.raises(ValueError):
        sd_bound(1, 1, 1, 1)
    assert table_checks("Mean SD Min Max\nPlants per firm 1.33 1.58 1 5") == []


def test_ce_risk_neutral_small_and_large_parameters():
    assert cara_ce(0, 0, 100) == 50
    assert cara_ce(1e-17, 0, 100) == pytest.approx(50)
    assert round(cara_ce(0.010, 0, 100)) == 38
    assert round(cara_ce(0.001, 0, 100)) == 49
    assert cara_ce(5000, 0, 100) == pytest.approx(math.log(2) / 5000)
    with pytest.raises(ValueError):
        cara_ce(-1, 0, 100)


def test_comparator_and_printed_precision_are_respected():
    def flags(field):
        return [v for v in check(extract_statistics(field)) if v.get("test") == "F_tail"]
    assert flags("F1,45 = 7.17, P < 0.01")[0]["p_range"][0] > .01
    assert flags("F(1,45) = 7.17, P > 0.05")
    for field in ("F(1,45) = 7.17, P < 0.05", "F(1,45) = 7.17, P > 0.01",
                  "F(1,45) = 7.17, P < 0.01031", "F(1,45) > 7.17, P < 0.01"):
        assert not flags(field)


def test_integer_comparisons_and_declared_tolerance():
    a = Arsenal(Case.create(paper=""))
    assert a.reproduce("count", 7848, 7845)["verdict"] == "mismatch"
    assert a.reproduce("rounding", 2.76, 2.7536, tolerance=.005)["verdict"] == "mismatch"
    assert a.reproduce("rounding", 2.76, 2.7536, tolerance=.01)["verdict"] == "match"
    assert a.reproduce("exact", 2.76, 2.7536, tolerance=0)["verdict"] == "mismatch"


def test_max_profile_keeps_case_mode_on_resume(tmp_path):
    (tmp_path / "input.txt").write_text("Vintage-Specific Driving Restrictions")
    options = dict(lang="zh", backend="auto", depth="swift", astra_max=True, research=False)
    inputs = [{"paper": "input.txt"}, {"paper": "https://doi.org/10.1093/restud/rdz031"}]
    plan = batch.create(inputs, tmp_path, **options)
    assert [r["status"] for r in plan["rows"]] == ["pending", "invalid"]
    case = Case.load(plan["rows"][0]["case_id"])
    config = Settings(codex_binary=sys.executable, backend_args=["-m", "wrong"])
    for token in (None, "session"):
        cmd, prompt, _ = Hunt(case, config).command(session=token)
        assert cmd[cmd.index("-m") + 1] == "gpt-6.3-astra"
        assert 'model_reasoning_effort="max"' in cmd and "wrong" not in cmd
        assert 'web_search="disabled"' in cmd and "sandbox_workspace_write.network_access=false" in cmd
        assert not any("fabrica_run" in s or "playwright" in s for s in cmd)
        assert "--dangerously-bypass-approvals-and-sandbox" not in cmd
        assert "--add-dir" not in cmd
        assert "pronounce_verdict" in prompt
    assert config.model == "" and config.backend_args == ["-m", "wrong"]
    with pytest.raises(ValueError):
        batch.create(inputs, tmp_path, screen=True, **options)


def test_local_file_reference_outside_case(tmp_path, monkeypatch):
    monkeypatch.delenv("ECONOCLAST_CASE_MATERIALS", raising=False)
    tools = Arsenal(Case.create(paper=""))
    source = tmp_path / "external.txt"
    title = "Vintage-Specific Driving Restrictions"
    source.write_text(title, encoding="utf-8")
    result = tools.read_paper(str(source.resolve()))
    assert result["version"] == {"source": source.name, "format": "text", "location": str(source.resolve())}
    assert tools.verify_quote(title)["line"] == 1


def test_local_screen_shows_coverage_and_values():
    from econoclast.case.presentation import screen_lines

    s = dict(version={"source": "input.txt", "format": "text"}, flags=[], checked=1, table_checks=0)
    assert "未识别" in " ".join(screen_lines(s, True))
    s.update(table_checks=1, flags=[dict(test="cara_ce", ce=37.98855, reported_ce=49, ce_range=[37.44, 38.55],
                                         assumptions="Equal odds")])
    for zh in (False, True):
        lines = " ".join(screen_lines(s, zh))
        assert "37.99" in lines and "49" in lines and "38.55" in lines
