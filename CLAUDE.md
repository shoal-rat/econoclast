# Econoclast

Econoclast is a desktop app in which an autonomous agent (Claude Code or Codex) tests an empirical paper's
headline claim while the user watches the hunt on a living Ravenna mosaic. The agent fetches the paper and its
data, learns the real-world setting, builds a local quant workshop, reproduces and attacks the result, screens
for fabrication and spin, re-runs it across every defensible specification, and writes a verdict.

## Layout

- `src/econoclast/world.py`: the lexicon (stations, blades, verdict bands, seals). Change names here only.
- `case/`: case folder, append-only event log, wounds, the score and seal, the Tabula.
- `arsenal/`: the MCP server the agent uses (`server.py` wraps the plain functions in `tools.py`) and the
  doctrine (`doctrine.py`: standing orders plus per-station orders handed out by `proclaim`).
- `sicarius/`: builds the agent command and parses Claude / Codex JSON streams into events.
- `tesserae/` reading and paper forensics; `bibliotheca/` literature, data, code audit; `viae/` estimators and
  data forensics; `fabrica/` the shared quant venv; `app/` the window, the bridge `Api`, and `web/` (stage,
  director, UI; buildless ES modules).
- `stemma/` collects a scholar's or an institution's papers: the agent draws the family tree, `download.py` fetches one by one.
- A flag from `viae/tampering.py`, `viae/seeds.py` or `viae/forensics.py` carries `marks` (rows, columns, note): they stay in the
  artifact, and `case/evidence.py` colours them in a copy of the authors' table. `viae/planting.py` forges copies of a file to say what
  the screens would miss in it. `viae/stata_normal.py` is adapted code under Apache 2.0: keep its header and `docs/licenses/`.
- `fabrica/kernel.py` lets the agent's scripts import econoclast (and what earlier hunts kept in `forged/`); a public function
  in the modules it lists needs a docstring, since that line is what the agent reads.
- `tools/art/` regenerates the mosaic art with Codex (`gen_art.py`) and packs it (`build_art.py`);
  `tools/dev/rehearsal.py` plays a scripted hunt without an agent for stage work, `real_cases.py`
  reproduces the README's table of retracted papers, `sample_reports.py --media` its two reports and its chart,
  `sample_stemma.py` its family tree (invented names only), and
  `forgery_trials.py` counts seven planted tricks, `real_data_trials.py` (with `--seeds` for the seed search) does so on public files. Real papers: only cases a journal or university has acted on, every
  statement sourced in `docs/real-cases.md`, the author's objection stated, never a guess about who did it.
- `tools/macos/build.py` builds the self-contained Econoclast.app (bundled standalone CPython, embedding C
  launcher, ad-hoc signature) and its DMG; `--install` installs it into /Applications. The bundle is signed:
  nothing may write into it at runtime (the launcher sets PYTHONDONTWRITEBYTECODE; .pyc are prebuilt).

## Rules for changes

- The agent judges and the arsenal records. Checks flag and weigh (a quote that is not in the paper, a missing
  artifact); they never refuse a wound, demote an accusation or blank a verdict. Do not add gates.
- Every verdict answers "is this paper faked?" with a probability for each kind of fraud and for an honest mistake
  (`world.FRAUD_KINDS`). Most economics papers have no public data: that is the normal case, not an excuse.
- Every hunt leaves an academic PDF (`case/report_pdf.py`), and every probability in it has its reason (`fraud_reasons`).
- Network access is on by default in every mode except `--no-research` and `--screen`.
- Everything works through both doors: the desktop app and an MCP session (`open_case`). Test both.
- New statistical screens and estimators need known-answer tests on synthetic data with a known truth, and a
  false-positive check on realistic honest data.
- The doctrine is written as positive, opinionated rules for the agent, not lists of prohibitions.
- Every event the arsenal emits should mean something on the wall; when you add one, give it choreography in
  `web/js/director.js` and a line in `web/js/ui.js`'s chronicle.
- Tests never spawn a real agent (`tests/test_hunt.py` uses a fake `claude`).

## Development

```bash
uv venv && uv pip install -e ".[dev,pdf]"
pytest && ruff check src tests tools
econoclast app --browser          # UI in a browser (developer preview)
```
