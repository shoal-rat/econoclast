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


def build_server(case_dir: str):  # noqa: ANN201
    arsenal = Arsenal(Case(case_dir))
    mcp = _server_class()("econoclast-arsenal", instructions=(
        "Use proclaim for methods, inflict_wound for findings and pronounce_verdict for the final report."))

    async def thread(fn, *a, **kw):  # noqa: ANN001, ANN202
        return await anyio.to_thread.run_sync(lambda: fn(*a, **kw))

    # ------------------------------------------------------------- walk
    @mcp.tool()
    def proclaim(station: str, note: str = "", focus: str = "") -> dict:
        """Request guidance and log a visit in any order. Choose classis (source), scriptorium (text),
        forum (context), horreum (data), fabrica (rerun), palatium (design), aula (sensitivity), curia (review).
        Optional focus: archive, qualitative, statistics, no_data, noise, figures, data, versions, manipulation, robustness,
        did, iv, rdd, matching, panel_fe, rct, structural."""
        return arsenal.proclaim(station, note, focus)

    # ---------------------------------------------------------- classis
    @mcp.tool()
    async def fetch_paper(url_or_doi: str) -> dict:
        """Download a paper into paper/ from a URL, an arXiv link, a DOI (doi:10.x/..) or a landing page.

        Returns the local path. If the publisher blocks it, the result says so: use an authorized open copy or request a lawful file.
        """
        return await thread(arsenal.fetch_paper, url_or_doi)

    # ------------------------------------------------------ scriptorium
    @mcp.tool()
    async def read_paper(path: str, detail: bool = False) -> dict:
        """Record the source path and format and extract paper/paper.txt. detail=True expands the preview.
        Use compare_versions for side-by-side checks."""
        return await thread(arsenal.read_paper, path, detail)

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
        """Check that a quote really appears in the paper (layout whitespace tolerant, preserving signs and punctuation)."""
        return arsenal.verify_quote(quote)

    @mcp.tool()
    async def abacus() -> dict:
        """Arithmetic check of the extracted statistics: stars that coef/se cannot support, p-values that
        disagree with their test statistic, impossible values."""
        return await thread(arsenal.abacus)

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
        return await thread(arsenal.forensics_paper)

    @mcp.tool()
    async def forensics_data(path: str, treatment: str = "", covariates: list[str] | None = None,
                             id_columns: list[str] | None = None, columns: list[str] | None = None) -> dict:
        """Fabrication screens on a dataset: exact and near-duplicate rows, last-digit and Benford tests,
        heaping, impossible values, and (with treatment + baseline covariates) Carlisle's test for balance
        that is too good for a randomisation. Writes results in out/."""
        return await thread(arsenal.forensics_data, path, treatment, covariates, id_columns, columns)

    @mcp.tool()
    async def compare_versions(earlier: str, later: str, earlier_label: str = "earlier",
                               later_label: str = "later") -> dict:
        """Diff two versions of the paper (working paper vs published, arXiv v1 vs v3, pre-analysis plan vs
        paper): rewritten claim sentences, removed and added results, estimates that changed, outcomes and
        sample sizes in each. Paths to PDFs or text files you downloaded."""
        return await thread(arsenal.compare_versions, earlier, later, earlier_label, later_label)

    @mcp.tool()
    async def audit_code(folder: str = "data") -> dict:
        """List every data-shaping line (drop/keep/filter, recode/replace, winsorise/trim, merge, weights) in the
        authors' Stata, R and Python code under folder, with file and line, to compare with the paper."""
        return await thread(arsenal.audit_code, folder)

    @mcp.tool()
    async def novacula(data: str, outcome: str, simple_terms: list[str], extra_terms: list[str],
                       cluster: str = "", folds: int = 5) -> dict:
        """Occam's razor on the data. Fits the plain model (outcome ~ simple_terms) and the paper's richer one
        (simple_terms + extra_terms: the theory's added mechanisms, interactions, channels) and compares AIC,
        BIC, adjusted R2, a likelihood-ratio test and k-fold out-of-sample RMSE. Terms are column names or
        patsy expressions (e.g. "x:z", "I(x**2)")."""
        return await thread(arsenal.novacula, data, outcome, simple_terms, extra_terms, cluster, folds)

    # ------------------------------------------------------ bibliotheca
    @mcp.tool()
    async def search_literature(query: str, limit: int = 8) -> dict:
        """Search OpenAlex, Semantic Scholar, arXiv and Crossref. Use it for novelty claims, contradicting
        findings, and the identifying assumptions and diagnostics of any method you do not know cold."""
        return await thread(arsenal.search_literature, query, limit)

    @mcp.tool()
    async def check_references(limit: int = 30) -> dict:
        """Resolve the paper's reference list against Crossref; returns the entries that do not resolve."""
        return await thread(arsenal.check_references, limit)

    # ---------------------------------------------------------- horreum
    @mcp.tool()
    def find_data_links() -> dict:
        """Dataset pointers found in the paper text (Zenodo, Dataverse, openICPSR, OSF, GitHub, direct files)."""
        return arsenal.find_data_links()

    @mcp.tool()
    async def fetch_dataset(url: str) -> dict:
        """Download a dataset or replication package into data/ (Zenodo, Harvard Dataverse, OSF, GitHub,
        direct links; archives are unpacked whole, code included). openICPSR needs a login."""
        return await thread(arsenal.fetch_dataset, url)

    @mcp.tool()
    async def public_series(source: str, series: str, countries: str = "all", start: str = "",
                            end: str = "") -> dict:
        """Pull a keyless public series into data/public/: source='fred' with a FRED series id (e.g. UNRATE),
        or source='worldbank' with an indicator code (e.g. NY.GDP.PCAP.KD) and ISO3 countries 'USA;CHN'."""
        return await thread(arsenal.public_series, source, series, countries, start, end)

    @mcp.tool()
    async def inspect_dataset(path: str, include_rows: bool = False) -> dict:
        """Columns, types, missingness, value ranges, Stata variable labels and optional row previews via include_rows=True."""
        return await thread(arsenal.inspect_dataset, path, include_rows)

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
        return await thread(arsenal.fabrica_build, extra_packages)

    @mcp.tool()
    async def fabrica_run(script: str, timeout_sec: int = 900, args: list[str] | None = None) -> dict:
        """Run a script from the case folder inside the workshop (.py with the workshop Python, .R with
        Rscript, .sh with bash). Returns stdout/stderr tails and the files it created."""
        return await thread(arsenal.fabrica_run, script, timeout_sec, args)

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
        sample_filters [pandas query strings], estimator (ols|iv|logit), instruments, endogenous,
        required_controls (always included), preferred_sign (+1/-1), min_effect (positive, needs sign and
        effect_unit), effect_unit, reference {controls,fe,cluster,filter}, max_specs. Include the empty
        choices explicitly when admissible. RDD and DiD options follow. RDD: running_var, cutoff; DiD: unit, time, treated, treat_time,
        or cohort (first-treated period, 0 = never).
        """
        return await thread(arsenal.mille_viae, spec)

    # ----------------------------------------------------------- wounds
    @mcp.tool()
    def investigation_schema() -> dict:
        """Show investigation fields for inflict_wound."""
        from econoclast.case.audit import investigation_schema

        return investigation_schema()

    @mcp.tool()
    def review_claim(track: str, axes: dict[str, str], alternative: str, falsifier: str, uncertainty: str,
                     reconciliation: str, quote: str = "", sources: list[dict[str, str]] | None = None,
                     review_mode: str = "single", reviews: list[dict[str, str]] | None = None) -> dict:
        """Record the headline assessment and optional verbatim quote. Quantitative axes need direction,
        magnitude, identification and policy_scope. Qualitative axes need context, interpretation,
        counterexample and scope. Use track quantitative, qualitative or mixed (all axes).
        sources = [{path, citation, quote, context}]. review_mode =
        single, unavailable, or parallel with separate investigator and challenger {role, finding, basis}.
        """
        return arsenal.review_claim(track, axes, alternative, falsifier, uncertainty, reconciliation,
                                    quote, sources, review_mode, reviews)

    @mcp.tool()
    def inflict_wound(blade: str, title: str, severity: str, detail: str, confidence: float = 0.6,
                      quote: str = "", location: str = "", remedy: str = "", evidence_kind: str = "text",
                      artifacts: list[str] | None = None, classification: str = "credible_concern",
                      investigation: dict[str, Any] | None = None) -> dict:
        """Record a finding. blade: labyrinthus | canistrum | persona | inversio | theoria | novacula | mundus | scutum |
        augur | tuba | bibliotheca | falsum | palimpsestus | fucus | abacus | speculum | mille_viae. severity: low | medium | high | critical.
        evidence_kind: text (quote) or computation (artifacts). classification: confirmed_error, credible_concern,
        reasonable_dispute or insufficient_evidence. See investigation_schema for investigation.
        The same blade and title update a finding."""
        return arsenal.inflict_wound(blade, title, severity, detail, confidence, quote, location, remedy,
                                     evidence_kind, artifacts, classification, investigation)

    @mcp.tool()
    def parry(blade: str, note: str, quote: str = "") -> dict:
        """Record a check with no finding or an open question."""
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
                                survived: list[str] | None = None) -> dict:
        """Write the verdict and tabula.html, .md and .json."""
        return await thread(arsenal.pronounce_verdict, headline, assessment, change_my_mind, survived)

    return mcp


def main(case_dir: str) -> None:
    build_server(case_dir).run()
