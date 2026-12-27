"""The open quant kernel: the agent imports econoclast's own estimators, brings its own, and keeps what it forged."""

from __future__ import annotations

import json
import sys
import textwrap

import numpy as np
import pandas as pd
import pytest

from econoclast import fabrica
from econoclast.arsenal.tools import Arsenal
from econoclast.case import Case
from econoclast.fabrica import kernel
from econoclast.viae import SpecConfig, run_multiverse


@pytest.fixture
def forge(tmp_path, monkeypatch):
    """A case whose workshop is the interpreter running the tests, with the kernel on its path the way the .pth puts it."""
    monkeypatch.setattr(fabrica, "python_path", lambda: tmp_path / "python")
    (tmp_path / "python").symlink_to(sys.executable)
    run = fabrica.run_script

    def with_kernel(*a, **kw):
        kernel.install(tmp_path / "venv")
        monkeypatch.setenv("PYTHONPATH", str(kernel.lib()))
        return run(*a, **kw)

    monkeypatch.setattr(fabrica, "run_script", with_kernel)
    monkeypatch.setattr(fabrica, "python_path", lambda: __import__("pathlib").Path(sys.executable))
    case = Case.create(paper="x.pdf")
    rng = np.random.default_rng(1)
    d = pd.DataFrame({"x": rng.normal(size=300), "c": rng.normal(size=300), "g": rng.integers(0, 5, 300)})
    d["y"] = 0.5 * d.x + 0.3 * d.c + rng.normal(size=300)
    d.loc[0, "y"] = 1e6  # one wild row: least squares is lost, a median regression is not
    d.to_csv(case.path("data", "d.csv"), index=False)
    return Arsenal(case)


MEDIAN = """\
import statsmodels.formula.api as smf
def fit(df, spec):
    rhs = " + ".join([spec["treatment"], *spec["controls"], *(f"C({x})" for x in spec["fe"])])
    m = smf.quantreg(f"{spec['outcome']} ~ {rhs}", df).fit(q=0.5)
    return {"coef": m.params[spec["treatment"]], "se": m.bse[spec["treatment"]]}
"""
SPEC = {"data": "data/d.csv", "outcome": "y", "treatment": "x", "controls_pool": ["c"], "fixed_effects": [[], ["g"]]}


def test_the_grid_runs_an_estimator_the_agent_wrote(forge):
    case = forge.case
    case.path("code", "median.py").write_text(MEDIAN)
    res = forge.mille_viae({**SPEC, "estimator": "code/median.py"})
    assert res["ok"], res
    assert res["summary"]["n_specs_run"] == 4 and abs(res["summary"]["median_coef"] - 0.5) < 0.2
    assert res["summary"]["share_significant"] == 1 and case.path("out", "spec_curve.png").exists()
    ev = [e for e in case.events() if e["kind"] == "viae"][-1]
    assert ev["status"] == "done" and "code/median.py" in [m["path"] for m in ev["manifest"]]
    ols = forge.mille_viae(dict(SPEC))["summary"]["median_coef"]
    assert abs(ols - 0.5) > 1


def test_a_broken_estimator_is_told_what_broke(forge):
    forge.case.path("code", "bad.py").write_text("def fit(df, spec):\n    raise KeyError('nope')\n")
    forge.case.path("code", "none.py").write_text("x = 1\n")
    assert "your estimator: KeyError" in forge.mille_viae({**SPEC, "estimator": "code/bad.py"})["message"]
    assert "has no fit(df, spec)" in forge.mille_viae({**SPEC, "estimator": "code/none.py"})["message"]
    assert forge.mille_viae({**SPEC, "estimator": "code/gone.py"})["ok"] is False
    assert forge.mille_viae({**SPEC, "estimator": "lasso"})["ok"] is False


def test_code_stays_in_the_sandbox_when_the_hunt_is_offline(forge):
    forge.case.path("code", "median.py").write_text(MEDIAN)
    forge.case.update_meta(case_materials_only=True)
    assert "sandbox" in forge.mille_viae({**SPEC, "estimator": "code/median.py"})["message"]


def test_fit_can_be_passed_from_a_script(forge):
    seen = []

    def fit(df, spec):
        seen.append(spec)
        return {"coef": 1.0, "se": 0.5, "n": 7} if spec["controls"] else {"coef": -1.0, "se": 0.5, "p": 0.9}

    curve = run_multiverse(SpecConfig.from_dict({**SPEC, "data": str(forge.case.path("data", "d.csv"))}), fit=fit)
    assert len(curve.results) == 4 and seen[0]["outcome"] == "y" and {r.n for r in curve.results} == {7, 300}
    assert sorted(round(r.p, 3) for r in curve.results) == [0.046, 0.046, 0.9, 0.9]


def test_the_shelf(forge):
    case = forge.case
    case.path("code", "steps.py").write_text("import numpy as np\ndef growth(x):\n    return float(np.std(np.diff(np.log(x))))\n")
    case.path("code", "trial.py").write_text(textwrap.dedent("""\
        import numpy as np
        from econoclast.viae.tampering import noisy_copies
        from forged import steady_steps
        assert callable(noisy_copies) and steady_steps.growth(1.03 ** np.arange(20)) < 1e-9
        assert steady_steps.growth(np.exp(np.cumsum(np.random.default_rng(0).normal(size=20)))) > .1
        print("caught and cleared")"""))
    case.path("code", "sour.py").write_text("raise SystemExit('missed the fake')\n")
    kept = forge.keep_instrument("code/steps.py", "steady-steps", "Growth that never varies", "code/trial.py")
    assert kept["ok"] and kept["trial"] == "passed" and "caught and cleared" in kept["trial_said"]
    # a failed trial is written on the label; the instrument stays, and the one it replaced can be found again
    case.path("code", "steps.py").write_text("def growth(x):\n    return 0\n")
    again = forge.keep_instrument("code/steps.py", "steady_steps", "Growth that never varies", "code/sour.py")
    assert again["ok"] and again["trial"] == "failed" and len(list((kernel.forged() / "older").glob("*.py"))) == 1
    assert forge.keep_instrument("code/steps.py", "../evil", "p")["ok"] is False
    assert forge.keep_instrument("code/gone.py", "gone", "p")["ok"] is False
    shelf = forge.instruments()
    assert [x["name"] for x in shelf["forged"]] == ["steady_steps"] and shelf["forged"][0]["from_case"] == case.id
    assert [e["ok"] for e in case.events() if e["kind"] == "forge" and e["step"] == "keep"] == [True, False]
    assert kernel.forget("steady_steps") and not kernel.kept() and not kernel.forget("../../x")


def test_the_built_in_shelf_names_every_estimator_and_says_what_it_does():
    shelf = kernel.built_in()
    flat = {k.split("(")[0]: v for fs in shelf.values() for k, v in fs.items()}
    assert {"noisy_copies", "callaway_santanna", "run_multiverse", "fit_spec", "carlisle", "same_people", "load_table"} <= flat.keys()
    assert not [k for k, v in flat.items() if not v]
    assert len(json.dumps(shelf)) < 14_000  # it lands in the agent's context


def test_the_copy_is_renewed_when_the_app_changes(tmp_path, monkeypatch):
    kernel.copy_into(tmp_path)
    mark = tmp_path / "econoclast" / "mark"
    mark.write_text("old")
    kernel.copy_into(tmp_path)
    assert mark.exists() and not (tmp_path / "econoclast" / "app").exists()
    monkeypatch.setattr(kernel, "_sources", lambda: [kernel.PACKAGE / "version.py", kernel.PACKAGE / "__init__.py"])
    kernel.copy_into(tmp_path)
    assert not mark.exists() and (tmp_path / "econoclast" / "version.py").exists()
    assert not list(tmp_path.glob(".kernel-*"))
