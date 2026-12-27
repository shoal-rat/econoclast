"""The arsenal as an MCP server: what Claude Code or Codex sees as tools.

Launched by the agent itself (stdio) with the case folder it serves:

    python -m econoclast arsenal --case ~/.econoclast/cases/<id>

You can also attach it to your own Claude Code or Codex session to use the tools by hand
(``econoclast arsenal --case <dir>``), but normally the hunt wires it up.
"""

from __future__ import annotations

import asyncio
import base64
import functools
import json
import os
import time
from typing import Any

import anyio
from mcp.types import ImageContent, TextContent

from econoclast.arsenal.tools import Arsenal
from econoclast.case.store import Case
from econoclast.version import __version__


def _server_class():  # noqa: ANN202
    try:  # MCP Python SDK 2.x
        from mcp.server.mcpserver import MCPServer

        return functools.partial(MCPServer, version=__version__)
    except ImportError:  # SDK 1.x
        from mcp.server.fastmcp import FastMCP

        return FastMCP


def _stemma_server(case_dir: str):  # noqa: ANN202
    """The genealogist's own tools: a tree of people and papers, no hunt."""
    from econoclast.stemma import Stemma
    from econoclast.stemma.tools import Genealogy, add_tools

    mcp = _server_class()("econoclast-stemma", instructions="Find the people, draw their academic family tree, hang their papers on it.")

    async def ask(fn, *a, **kw):  # noqa: ANN001, ANN002, ANN202
        try:
            return await anyio.to_thread.run_sync(lambda: fn(*a, **kw))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}

    add_tools(mcp, Genealogy(Stemma(case_dir)), ask, attached=False)
    return mcp


def build_server(case_dir: str):  # noqa: ANN201
    if Case(case_dir).meta().get("kind") == "stemma":
        return _stemma_server(case_dir)
    arsenal = Arsenal(Case(case_dir))
    attached = arsenal.case.meta().get("status") == "attached"
    mcp = _server_class()("econoclast-arsenal", instructions=(
        "Hunt for fabrication, tampering, copying and spin in a research paper. "
        + ("Start each paper with open_case, which returns your standing orders. To collect every paper of a scholar or of "
           "a whole institution first, start with open_stemma. " if attached else "")
        + "proclaim gives each station's orders, inflict_wound records what you found and pronounce_verdict closes the "
          "case with your fraud ruling and the probability of each kind."))

    if attached:  # someone's own Claude Code or Codex session: one connection, as many papers as they like
        @mcp.tool()
        def open_case(paper: str, claim: str = "", data: str = "", lang: str = "en", depth: str = "thorough") -> dict:
            """Start a case on one paper (URL, DOI, title or local path) and get the standing orders. Call it again for
            the next paper. lang (en | zh) is the language of the report. The case plays live in the Econoclast app."""
            from econoclast.arsenal.doctrine import brief, doctrine

            case = arsenal.case
            if any(e["kind"] != "case.opened" for e in case.events()):
                case = Case.create(paper=paper, claim=claim, lang=lang, depth=depth, note="mcp")
            case.update_meta(paper_input=paper, claim=claim, data_input=data, lang=lang, depth=depth,
                             status="attached", backend_used="mcp", started=time.time(), pid=os.getpid())
            case.emit("case.opened", backend="mcp", paper=paper, lang=lang, depth=depth, claim=claim)
            arsenal.case, arsenal._paper = case, None
            return {"case": case.id, "folder": str(case.root),
                    "standing_orders": doctrine(lang=lang, minutes=90, has_subagents=True),
                    "brief": brief(paper=paper, data=data, claim=claim, depth=depth, offerings=[])}

    async def thread(fn, *a, **kw):  # noqa: ANN001, ANN202
        return await anyio.to_thread.run_sync(lambda: fn(*a, **kw))

    async def ask(fn, *a, **kw):  # noqa: ANN001, ANN202
        """An agent that reads the reason can try again; on its own the SDK only says "error"."""
        try:
            return await thread(fn, *a, **kw)
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "message": f"{type(exc).__name__}: {exc}"}

    if attached:
        from econoclast.stemma.tools import Genealogy, add_tools

        add_tools(mcp, Genealogy(), ask, attached=True)

    # ------------------------------------------------------------- walk
    @mcp.tool()
    def proclaim(station: str, note: str = "", focus: str = "") -> dict:
        """Request guidance and log a visit in any order. Choose classis (source), scriptorium (text),
        forum (context), horreum (data), fabrica (rerun), palatium (design), aula (sensitivity), curia (review).
        Optional focus: forger, no_data, error_or_fraud, selection, copying, noise, figures, data, versions, statistics,
        manipulation, robustness, archive, qualitative, did, iv, rdd, matching, panel_fe, rct, structural."""
        return arsenal.proclaim(station, note, focus)

    # ---------------------------------------------------------- classis
    @mcp.tool()
    async def fetch_paper(url_or_doi: str) -> dict:
        """Download a paper into paper/ from a URL, an arXiv link, a DOI (doi:10.x/..) or a landing page.

        Returns the local path. If the publisher blocks it, the result says so: open the page in the browser, or
        take an open version (arXiv, SSRN, NBER, RePEc, the authors' pages).
        """
        return await ask(arsenal.fetch_paper, url_or_doi)

    # ------------------------------------------------------ scriptorium
    @mcp.tool()
    async def read_paper(path: str, detail: bool = False) -> dict:
        """Record the source path and format and extract paper/paper.txt. detail=True expands the preview.
        Use compare_versions for side-by-side checks."""
        return await ask(arsenal.read_paper, path, detail)

    @mcp.tool()
    def paper_section(index: int) -> dict:
        """Return the text of one section of the outline read_paper returned."""
        return arsenal.paper_section(index)

    @mcp.tool()
    def mark_target(claim: str, design: str = "", table: str = "", coefficient: float | None = None,
                    std_error: float | None = None, outcome: str = "", treatment: str = "", sample: str = "",
                    estimator: str = "", data_availability: str = "", paper_title: str = "",
                    decisive_test: str = "", focus: str = "") -> dict:
        """Record a falsifiable claim, design, location and the test most likely to change the answer.
        Returns targeted checks. Optional focus as in proclaim overrides design hints. To retrieve additional
        guidance without changing the target, use proclaim."""
        return arsenal.mark_target(claim, design, table, coefficient, std_error, outcome, treatment,
                                   sample, estimator, data_availability, paper_title, decisive_test, focus)

    @mcp.tool()
    def verify_quote(quote: str) -> dict:
        """Find a quote in the paper. Numbers must match exactly; layout, case and line-break hyphens may differ.
        A miss returns the closest passage."""
        return arsenal.verify_quote(quote)

    @mcp.tool()
    async def abacus(cells: list[dict[str, Any]] | None = None) -> dict:
        """Arithmetic on reported statistics: stars that coef/se cannot support, p-values that disagree with their test
        statistic, impossible values. Read the tables yourself and pass what they say:
        cells=[{"where": "Table 2 (3)", "coef": -0.018, "se": 0.005, "stars": 3}, {"where": "p. 7", "test": "F", "df1": 2,
        "df2": 97, "stat": 4.5, "p": 0.013}]; "p_is" is "=", "<" or ">". You get t and p for each. Without cells the program
        reads the page by itself, a first look that unusual layouts can fool."""
        return await ask(arsenal.abacus, cells)

    # ------------------------------------------------------------ forum
    @mcp.tool()
    def field_notes(field: str, setting: str, actors: list[str] | None = None, claimed_mechanism: str = "",
                    real_mechanism: str = "", institutions: str = "", magnitudes: str = "", theory: str = "",
                    theory_assumptions: list[str] | None = None, rival_explanations: list[str] | None = None,
                    sources: list[str] | None = None) -> dict:
        """Record the field brief from the Forum: what you learned about the real world the paper describes.

        actors: who decides (with their incentives); claimed_mechanism vs real_mechanism: the story the paper
        tells vs how the real actors behave; institutions: laws, regulators, contracts, timing; magnitudes:
        sector size, prices, plausible elasticities; theory + theory_assumptions; rival_explanations; sources:
        URLs or references you relied on.
        """
        return arsenal.field_notes(field, setting, actors, claimed_mechanism, real_mechanism, institutions,
                                   magnitudes, theory, theory_assumptions, rival_explanations, sources)

    # --------------------------------------------- integrity: falsum, fucus, palimpsestus
    @mcp.tool()
    async def table_constraints(locator: str, mean: float, sd: float, n: int, lower: float, upper: float,
                                mean_digits: int = 2, sd_digits: int = 2, step: float = 0.0,
                                sample_sd: bool = True) -> dict:
        """Without microdata, test unweighted rounded mean, SD, exact support and optional discrete step.
        Returns feasibility and conditional noise sensitivity."""
        from econoclast.tesserae.panels import check_table

        try:
            return await thread(check_table, arsenal.case, locator, mean=mean, sd=sd, n=n, lower=lower, upper=upper,
                                mean_digits=mean_digits, sd_digits=sd_digits, step=step, sample_sd=sample_sd)
        except (ValueError, OSError, ArithmeticError) as exc:
            return {"error": str(exc)}

    @mcp.tool()
    async def table_forensics(locator: str, percentages: list[dict[str, Any]] | None = None,
                              totals: list[dict[str, Any]] | None = None, groups: list[dict[str, Any]] | None = None,
                              pooled: dict[str, Any] | None = None, balance_rows: list[dict[str, Any]] | None = None,
                              independent_estimates: list[dict[str, Any]] | None = None,
                              summary_rows: list[dict[str, Any]] | None = None) -> dict:
        """Catch an invented table without any data. Copy cells exactly as printed, as strings ("1.50"):
        summary_rows [{label, mean, sd, min, max, n}]: can an SD that size live between that minimum and maximum? Give
        every row of the summary table, then reuse its min and max for subgroups printed in other tables.
        percentages [{label, percent, n}]: does a whole number of people give it?
        totals [{label, parts, total}]: do the parts add up? For a difference in differences, sign the parts.
        groups [{label, n, mean, sd}] with pooled {n, mean, sd}: can these groups make that total? Are the SDs too alike?
        balance_rows [{label, mean1, sd1, n1, mean2, sd2, n2, se}]: is the balance better than randomisation allows? With
        the printed standard error of the difference, is it far smaller than the SDs and sample sizes permit?
        independent_estimates [{label, coef, se}] from separate samples or studies: do they agree too well, or succeed
        too often? locator names the table."""
        return await ask(arsenal.table_forensics, locator, percentages=percentages, totals=totals, groups=groups,
                            pooled=pooled, balance_rows=balance_rows, independent_estimates=independent_estimates,
                            summary_rows=summary_rows)

    @mcp.tool()
    async def match_source(path: str, other: str, other_label: str = "") -> dict:
        """Was it taken from somewhere else? Compare this paper with another paper (PDF, TeX, HTML, text): shared runs of
        numbers, identical estimates, copied passages. Or compare the authors' dataset with another dataset: pasted
        columns, columns in the same order with noise added, distributions closer than two samples can be, shared
        rows, and rows of one that are rows of the other in disguise (same_people). Find the candidates on the web, download
        them and run this on each; run it on the paper's own samples and waves against each other too."""
        return await ask(arsenal.match_source, path, other, other_label)

    @mcp.tool()
    async def audit_selection(path: str, unit: str, used: list[str], outcome: str, treatment: str,
                              controls: list[str] | None = None, time: str = "", unit_effects: bool = False,
                              time_effects: bool = False, claimed_sign: int = 0) -> dict:
        """Were the countries, years or firms hand-picked? path is the FULL data the authors could have used, unit the
        column naming the countries (or years, firms), used the ones in the paper. Re-estimates on their sample, on
        everything available and on what they left out, shows which omitted units hurt the claim, and how rarely a
        random sample of the same size does as well as theirs."""
        return await ask(arsenal.audit_selection, path, unit, used, outcome, treatment, controls, time,
                            unit_effects, time_effects, claimed_sign)

    @mcp.tool(structured_output=False)
    async def inspect_figure(path: str, page: int = 1, box: list[float] | None = None, other: str = "",
                             other_page: int = 1, other_box: list[float] | None = None) -> list[TextContent | ImageContent]:
        """View PDF pages (1-based), PNGs or JPEGs. Optional crop [left,top,right,bottom]
        as fractions 0..1 from top left. Give other (same or different file) to compare two panels,
        including reflections, rotations and local differences. Inspect actual marks and attribution."""
        from econoclast.tesserae.panels import inspect

        try:
            result, images = await thread(inspect, arsenal.case, path, page, box, other, other_page, other_box)
        except (ValueError, OSError, ArithmeticError) as exc:
            return [TextContent(type="text", text=json.dumps({"error": str(exc)}))]
        return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False)),
                *(ImageContent(type="image", data=base64.b64encode(png).decode(), mimeType="image/png")
                  for png in images)]

    @mcp.tool()
    async def forensics_paper() -> dict:
        """Fabrication and spin screens on the paper's reported numbers: GRIM on means, bunching of p-values
        and t-statistics just past significance (caliper tests), p-curve shape, coefficient/SE pairs repeated
        across tables, terminal digits, and abstract numbers that appear nowhere in the body."""
        return await ask(arsenal.forensics_paper)

    @mcp.tool()
    async def forensics_data(path: str, treatment: str = "", covariates: list[str] | None = None,
                             id_columns: list[str] | None = None, columns: list[str] | None = None,
                             outcome: str = "") -> dict:
        """Fabrication screens on a dataset: exact and near-duplicate rows, blocks of values pasted elsewhere,
        copies with noise added, round numbers with noise on top, respondents copied with the outcome shifted, blocks of
        answers reused at a constant step, totals typed over so that they break their own formula, change that is spread
        evenly up to a ceiling, rounding that vanishes between two readings, repeated measures that ignore each other,
        rows out of sequence in an otherwise sorted file, holes in the ids, columns made from another column plus a
        constant, columns out of a random number generator, columns that np.random.seed(42), set.seed(123) or Stata's set seed
        give back value for value (with the line of code), random formulas still live in the workbook, villages whose people have nothing in common, panel gaps filled
        in with a ruler, interviews that match on nearly every answer, last-digit and
        Benford tests, heaping, impossible values, and (with treatment + baseline covariates) Carlisle's test for balance
        that is too good for a randomisation. For Excel files it also reads the fonts (rows pasted in from elsewhere), the
        calculation chain, which remembers where moved rows used to sit, and the edit history: give it the authors'
        original .xls or .xlsx, not a CSV you made. Give treatment, outcome and id_columns: each flag then shows the
        effect with and without the suspicious rows."""
        return await ask(arsenal.forensics_data, path, treatment, covariates, id_columns, columns, outcome)

    @mcp.tool()
    async def plant_fakes(path: str, treatment: str = "", outcome: str = "", id_columns: list[str] | None = None,
                          seconds: float = 90) -> dict:
        """What would the screens have missed? Plants nine forgeries in copies of this very file, in growing doses: pasted
        blocks, copied people (plain, with noise, with the outcome raised), people switched to the winning arm, outcomes typed
        over, invented people, deleted people, gaps filled with a ruler. Returns, for each, the fewest rows the screens notice
        here, the largest dose that got through and how far it moved the headline, in standard errors. Run it when
        forensics_data finds nothing, and give the same treatment, outcome and id_columns."""
        return await ask(arsenal.plant_fakes, path, treatment, outcome, id_columns, seconds)

    @mcp.tool()
    async def mark_evidence(path: str, findings: list[dict[str, Any]]) -> dict:
        """Write a copy of the authors' data (.xlsx) with your evidence in colour, a note on each spot, a list of findings
        that jumps to the rows, and their numbers beside the ones they should be. findings: [{title, test}] takes the cells of
        a flag forensics_data raised on this file (test: its code, e.g. "copied-blocks"); [{title, rows: "300-319, 355",
        columns: [...], note, beside: {"formula": [values in the order of rows]}}] marks your own. Rows count data rows from
        0, as in every tool here. Mark what you would show the editor, and leave out leads you dropped."""
        return await ask(arsenal.mark_evidence, path, findings)

    @mcp.tool()
    async def compare_versions(earlier: str, later: str, earlier_label: str = "earlier",
                               later_label: str = "later") -> dict:
        """Diff two versions of the paper (working paper vs published, arXiv v1 vs v3, pre-analysis plan vs
        paper): rewritten claim sentences, removed and added results, estimates that changed, outcomes and
        sample sizes in each. Paths to PDFs or text files you downloaded."""
        return await ask(arsenal.compare_versions, earlier, later, earlier_label, later_label)

    @mcp.tool()
    async def audit_code(folder: str = "data") -> dict:
        """List every data-shaping line (drop/keep/filter, recode/replace, winsorise/trim, merge, weights) in the
        authors' Stata, R, Python, EViews, SPSS and SAS code (and Stata logs) under folder, with file and line, to compare with the paper."""
        return await ask(arsenal.audit_code, folder)

    @mcp.tool()
    async def novacula(data: str, outcome: str, simple_terms: list[str], extra_terms: list[str],
                       cluster: str = "", folds: int = 5) -> dict:
        """Occam's razor on the data. Fits the plain model (outcome ~ simple_terms) and the paper's richer one
        (simple_terms + extra_terms: the theory's added mechanisms, interactions, channels) and compares AIC,
        BIC, adjusted R2, a likelihood-ratio test and k-fold out-of-sample RMSE. Terms are column names or
        patsy expressions (e.g. "x:z", "I(x**2)")."""
        return await ask(arsenal.novacula, data, outcome, simple_terms, extra_terms, cluster, folds)

    # ------------------------------------------------------ bibliotheca
    @mcp.tool()
    async def search_literature(query: str, limit: int = 8) -> dict:
        """Search OpenAlex, Semantic Scholar, arXiv and Crossref. Use it for novelty claims, contradicting
        findings, and the identifying assumptions and diagnostics of any method you do not know cold."""
        return await ask(arsenal.search_literature, query, limit)

    @mcp.tool()
    async def check_references(limit: int = 30, references: list[str] | None = None) -> dict:
        """Resolve the paper's reference list against Crossref; returns the entries that do not resolve. Pass references
        (one string per entry) when the list is in another language or an unusual style."""
        return await ask(arsenal.check_references, limit, references)

    # ---------------------------------------------------------- horreum
    @mcp.tool()
    def find_data_links() -> dict:
        """Dataset pointers found in the paper text (Zenodo, Dataverse, openICPSR, OSF, GitHub, direct files)."""
        return arsenal.find_data_links()

    @mcp.tool()
    async def fetch_dataset(url: str) -> dict:
        """Download a dataset or replication package into data/ (Zenodo, Harvard Dataverse, OSF, GitHub,
        direct links; archives are unpacked whole, code included). openICPSR needs a login."""
        return await ask(arsenal.fetch_dataset, url)

    @mcp.tool()
    async def public_series(source: str, series: str, countries: str = "all", start: str = "",
                            end: str = "") -> dict:
        """Pull a keyless public series into data/public/: source='fred' with a FRED series id (e.g. UNRATE),
        or source='worldbank' with an indicator code (e.g. NY.GDP.PCAP.KD) and ISO3 countries 'USA;CHN'."""
        return await ask(arsenal.public_series, source, series, countries, start, end)

    @mcp.tool()
    async def inspect_dataset(path: str, include_rows: bool = False) -> dict:
        """Columns, types, missingness, value ranges, variable labels and optional row previews via include_rows=True."""
        return await ask(arsenal.inspect_dataset, path, include_rows)

    # ---------------------------------------------------------- fabrica
    @mcp.tool()
    async def prepare_environment(packages: list[str]) -> dict:
        """Install Python wheels into this case for run_submission, e.g. pandas, pyarrow, openpyxl, pyreadstat.
        Supply names or exact version pins. Returns interpreter, package versions and installation status."""
        from econoclast.fabrica.submission import prepare_environment as prepare

        return await thread(prepare, arsenal.case, packages)

    @mcp.tool()
    async def run_submission(script: str, args: list[str] | None = None, inputs: list[str] | None = None) -> dict:
        """Run an attached or downloaded program on Mac in an isolated offline copy.
        Use offerings/... or a script returned by fetch_dataset. For arbitrary conversions write code/convert.py,
        pass input paths such as data/bundle-... in inputs, read those same relative paths and write into out/.
        Returns working directory, output paths and console tail."""
        from econoclast.fabrica.submission import run_submission as run

        return await thread(run, arsenal.case, script, args, inputs)

    @mcp.tool()
    async def fabrica_build(extra_packages: list[str] | None = None) -> dict:
        """Create (once) and extend the local quant workshop: a lean Python venv with pandas, statsmodels,
        linearmodels, rdrobust, rddensity, plus extra_packages you ask for (pyfixest, pyarrow, scikit-learn,
        doubleml, differences, pysyncon, ...). Returns its path."""
        return await ask(arsenal.fabrica_build, extra_packages)

    @mcp.tool()
    async def fabrica_run(script: str, timeout_sec: int = 900, args: list[str] | None = None) -> dict:
        """Run a script from the case folder inside the workshop (.py with the workshop Python, .R with
        Rscript, .sh with bash). Returns stdout/stderr tails and the files it created. Scripts can import
        econoclast's own estimators and forensic tests: see instruments()."""
        return await ask(arsenal.fabrica_run, script, timeout_sec, args)

    @mcp.tool()
    async def instruments() -> dict:
        """The quant kernel your scripts can import: every estimator and forensic test econoclast ships, with signatures,
        and the instruments earlier hunts forged. Use what fits, rewrite what almost fits, write what is missing."""
        return await ask(arsenal.instruments)

    @mcp.tool()
    async def keep_instrument(script: str, name: str, purpose: str, trial: str = "") -> dict:
        """Keep a test or estimator you wrote for every later hunt (from forged import <name>). script: a .py module in this
        case; purpose: what it catches, on what data, and what its answer means; trial: a script that imports it as
        forged.<name> and fails unless it catches a simulated fake and clears a simulated honest dataset."""
        return await ask(arsenal.keep_instrument, script, name, purpose, trial)

    @mcp.tool()
    def reproduce(what: str, paper_value: float, reproduced_value: float, paper_se: float | None = None,
                  reproduced_se: float | None = None, script: str = "", note: str = "",
                  inputs: list[str] | None = None, output: str = "", command: str = "",
                  environment: str = "", seed: str = "", tolerance: float | None = None) -> dict:
        """Compare the published and reproduced numbers. Supply absolute tolerance (zero for counts).
        Omitted tolerance uses exact comparison for integer pairs and a 2% heuristic for other estimates.
        Record the script, inputs, output and environment used."""
        return arsenal.reproduce(what, paper_value, reproduced_value, paper_se, reproduced_se, script, note,
                                 inputs, output, command, environment, seed, tolerance)

    # ------------------------------------------------------------- aula
    @mcp.tool()
    async def mille_viae(spec: dict[str, Any]) -> dict:
        """Run the thousand roads: the specification curve over every defensible choice, plus design checks.

        spec keys: data (path), outcome, treatment, controls_pool [cols], controls_mode
        (auto|powerset|allnone|incremental), fixed_effects [[cols], ...], cluster [col, ...],
        sample_filters [pandas query strings], estimator (ols|iv|logit, or your own: "code/fit.py" with
        fit(df, spec) -> {"coef", "se"} and optionally "p", "t", "n"; spec holds outcome, treatment, controls, fe, cluster,
        instruments, endogenous), instruments, endogenous,
        required_controls (always included), preferred_sign (+1/-1), min_effect (positive, needs sign and
        effect_unit), effect_unit, reference {controls,fe,cluster,filter}, max_specs. Include the empty
        choices explicitly when admissible. RDD and DiD options follow. RDD: running_var, cutoff; DiD: unit, time, treated, treat_time,
        or cohort (first-treated period, 0 = never).
        """
        return await ask(arsenal.mille_viae, spec)

    # ----------------------------------------------------------- wounds
    @mcp.tool()
    def investigation_schema() -> dict:
        """The fields inflict_wound accepts under investigation. All optional."""
        from econoclast.case.audit import investigation_schema

        return investigation_schema()

    @mcp.tool()
    def review_claim(track: str, axes: dict[str, str], alternative: str = "", falsifier: str = "",
                     uncertainty: str = "", reconciliation: str = "", quote: str = "", sources: list[dict[str, str]] | None = None,
                     review_mode: str = "single", reviews: list[dict[str, str]] | None = None) -> dict:
        """Sum up what is left of the headline claim. axes: any of direction, magnitude, identification,
        policy_scope (quantitative) and context, interpretation, counterexample, scope (qualitative).
        sources = [{path, citation, quote, context}]. reviews = what each conspirator concluded,
        [{role, finding, basis}], with review_mode single or parallel.
        """
        return arsenal.review_claim(track, axes, alternative, falsifier, uncertainty, reconciliation,
                                    quote, sources, review_mode, reviews)

    @mcp.tool()
    def inflict_wound(blade: str, title: str, severity: str, detail: str, confidence: float = 0.6,
                      quote: str = "", location: str = "", remedy: str = "", evidence_kind: str = "text",
                      artifacts: list[str] | None = None, classification: str = "",
                      investigation: dict[str, Any] | str | None = None) -> dict:
        """Record what you found, in plain words. blade: labyrinthus | canistrum | persona | inversio | theoria | novacula | mundus | scutum |
        augur | tuba | bibliotheca | falsum | palimpsestus | fucus | abacus | speculum | mille_viae. severity: low | medium | high | critical.
        evidence_kind: text (quote) or computation (artifacts). confidence is yours, 0 to 1, and counts as given.
        When something was made up, changed, hidden or copied, say so in investigation: act_status = fabrication |
        alteration | omission | copying; decision = manipulation (deliberate) | suspected_manipulation | error (honest
        mistake); act = what was done; odds = {fabrication, alteration, omission, copying, error}, each 0 to 1. More
        fields in investigation_schema. Optional classification: confirmed_error, credible_concern, reasonable_dispute.
        The same blade and title update a wound."""
        if isinstance(investigation, str):  # some clients send nested objects as JSON text
            try:
                investigation = json.loads(investigation)
            except ValueError:
                return {"ok": False, "message": "investigation is an object: {act_status, decision, act, odds, ...}"}
        return arsenal.inflict_wound(blade, title, severity, detail, confidence, quote, location, remedy,
                                     evidence_kind, artifacts, classification, investigation)

    @mcp.tool()
    def parry(blade: str, note: str, quote: str = "") -> dict:
        """The paper held on this blade: say what you checked. Several blades with nothing to cut can share one call:
        blade="theoria, novacula, tuba"."""
        return arsenal.parry(blade, note, quote)

    # ------------------------------------------------------------- plea
    @mcp.tool()
    async def plea(what: str, why: str, accept: str = "file", where: str = "", wait_minutes: int = 15) -> dict:
        """Ask the traveller (the human) for something you could not get yourself, e.g. a paywalled PDF or a
        login-gated replication package. Name exactly what and where it lives. Waits up to wait_minutes for
        their answer: uploaded files (paths in offerings/), a URL, or a refusal."""
        if arsenal.case.meta().get("batch_id"):
            return {"status": "declined", "next": "Unattended batch. Continue with another approach."}
        plea_id = arsenal.plea_open(what, why, accept, where)
        deadline = time.time() + max(1, min(wait_minutes, 120)) * 60
        while time.time() < deadline:
            ans = arsenal.plea_poll(plea_id)
            if ans is not None:
                status = "declined" if ans.get("declined") else "answered"
                return {"status": status, **ans}
            await asyncio.sleep(1.5)
        return arsenal.plea_timeout(plea_id)

    # ----------------------------------------------------------- curia
    @mcp.tool()
    async def pronounce_verdict(headline: str, assessment: str, change_my_mind: str,
                                fraud_call: str, fraud_confidence: float, fraud_odds: dict[str, float],
                                fraud_reasons: dict[str, str], fraud_case: str,
                                survived: list[str] | None = None, public_comment: str = "") -> dict:
        """Close the case and write the report: an academic PDF, plus HTML, Markdown and JSON. fraud_call answers "is this paper faked?":
        fabricated | manipulated | suspicious | clean. fraud_confidence is how sure you are of that call, 0 to 1.
        fraud_odds gives each explanation its own probability, 0 to 1: fabrication (made up), alteration (tampered
        with), omission (results hidden, samples hand-picked), copying (taken from others), error (honest mistake).
        They can coexist, so they need not sum to one. fraud_reasons says why for each of the five, in a sentence or
        two a reader can check: the traces behind a high number, what was tested and came back clean behind a low one.
        fraud_case makes the case in two to four sentences: what was done, where it shows, what it bought, and why
        it is or is not an honest mistake. public_comment: the strongest finding as a short note a stranger can check, ready
        for PubPeer or the editor; the traveller decides whether to post it."""
        return await ask(arsenal.pronounce_verdict, headline, assessment, change_my_mind, survived,
                            fraud_call, fraud_confidence, fraud_case, fraud_odds, fraud_reasons, public_comment)

    return mcp


def main(case_dir: str) -> None:
    build_server(case_dir).run()
