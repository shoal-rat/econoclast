# Changelog

All notable changes to Econoclast are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/); versioning is [SemVer](https://semver.org/).

## [Unreleased]

## [2.4.0] - 2026-12-27 · Loaded dice

### Added
- **Fakes that came out of `seed(42)` give themselves away.** `forensics_data` replays what NumPy, Python, R and Stata draw after
  common seeds and compares it with every column. A match names the line of code, the rows, and any cell changed afterwards. It also
  finds random formulas still live in a workbook.
- **What would we have missed?** `plant_fakes` forges copies of the very file under review in nine ways and reports the fewest rows
  at which each forgery shows. The PDF's Limitations section prints the table, with how far a hidden forgery could move the headline.
- **The evidence in the authors' own table.** `mark_evidence` writes a copy of the data with the suspicious cells in colour, a note on each
  spot and a linked list of findings. A verdict can also carry a short note ready for PubPeer or the editor; posting it is up to you.

### Credits
- The idea of replaying seeds comes from the Metascience Observatory's
  [rngdetect](https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector). `viae/stata_normal.py`, Stata's undocumented
  `rnormal()`, is adapted from it under the [Apache License 2.0](docs/licenses/Apache-2.0.txt).
  [NoFake](https://github.com/LagouSage/NoFake) (MIT) suggested planting fakes to measure a clean result, and marking the original table.

## [2.3.0] - 2026-12-27 · Family trees

### Added
- **From a name to a folder of papers.** Name a scholar and where they work, or an institution alone: `econoclast stemma`,
  the app's new *A scholar* and *An institution*, or `open_stemma` over MCP. The agent draws the academic family tree, then
  the papers are downloaded one by one and can go straight to a batch review. [Guide](docs/stemma.md)
- **The agent brings its own instruments.** Its scripts can import Econoclast's estimators and tests, `mille_viae` runs an
  estimator the agent wrote over the whole grid, and `keep_instrument` keeps a good one for later hunts. `econoclast instruments`
  lists them.

### Changed
- `batch --screen` accepts a list with a data column and reads the papers alone, so one CSV serves for screening and for
  hunting. Queued papers that came from a family tree bring their replication data along.

## [2.2.0] - 2026-12-27 · Blind justice

### Added
- Review a folder, a list or a CSV as separate cases with a resumable queue, an offline numerical
  screen and a batch index. The command line can run up to three Max cases concurrently.
- Inspect figures and bounded statistics without access to individual records. Trace changes
  across editions, evaluate competing explanations and quantify sensitivity to assumptions.
- Compare a public survey calculation with Card and Krueger (1994) using the
  [worked example](docs/worked-example.md).
- On macOS, prepare Python packages for one case and run selected submissions and data
  conversions offline in an isolated working copy.
- **A fraud ruling on every paper.** The verdict says fabricated, manipulated, suspicious or clean, and gives a
  probability for data made up, tampered with, hidden or hand-picked, taken from others, and for an honest mistake.
- **The forger's playbook.** The agent first plans how it would have faked the paper, then counters each move. New
  orders for papers without data, for telling a slip from a lie, for hand-picked samples and for borrowed work.
- **Data tampering screens** (`forensics_data`): copied blocks, copies with noise added, noise on round numbers, shifted
  copies, moved rows, linked columns, generated data, holes in the ids and Excel's calculation chain, each with the effect
  with and without the suspicious rows.
- **`table_forensics`** tests a printed table with no data at all, **`match_source`** finds numbers, sentences and columns
  taken from another paper or dataset, and **`audit_selection`** puts the omitted countries, years or firms back in.
- **An academic PDF for every hunt** (`tabula.pdf`): abstract, claim, methods, each probability with the reason for it,
  findings with their evidence, re-estimated tables, limitations and references, in the case's language. The app, the
  command line, the batch index and MCP sessions all lead to it.
- Every probability in a verdict now carries its reason, in the PDF, the HTML report and the app.
- `tools/dev/forgery_trials.py` plants each forgery in 100 synthetic datasets and counts what the screens catch.
- **Tested on papers that were really retracted.** The README's table and its two sample reports now use real cases: two
  with their data, two with printed tables only, and honest reruns of the same experiments as controls.
  `tools/dev/real_cases.py` reruns the table, `tools/dev/sample_reports.py` the reports, and
  [docs/real-cases.md](docs/real-cases.md) has the sources and the disputes.
- New tampering screens, each with a known-answer test and an honest twin: totals typed over, answers reused at a constant
  step, change drawn evenly up to a ceiling, rounding that vanishes, guesses nobody rounded, repeats that ignore each other,
  columns typed in two fonts, and an effect that sits in the rows somebody disturbed. Old `.xls` files are read too.
- `table_forensics` checks every SD against its own minimum and maximum (`summary_rows`) and a printed standard error
  against the SDs and sample sizes.
- **EViews, Stata, SPSS, SAS and R files open directly**, with no licence for any of them: `.wf1`, `.dta`, `.sav`, `.por`,
  `.sas7bdat`, `.xpt`, `.rds`, `.rda`. `audit_code` reads `.do`, `.prg`, `.sps`, `.sas`, `.R` and `.py`.
- **Blind tests.** Papers forged by others, with sealed answers, and real papers whose fate is public:
  [docs/blind-tests.md](docs/blind-tests.md) has every result, the misses included.
- Screens learned from what the blind tests missed: neighbours who share nothing, gaps in a panel filled in with a ruler,
  and a second survey made from the first (`match_source`).
- `tools/dev/real_data_trials.py` plants forgeries in real public files and counts what is caught and what is wrongly flagged.
- `abacus(cells=[...])` and `check_references(references=[...])` take what the agent read on the page, whatever the layout or
  language. The agent reads, the tools calculate.
- **Econoclast over MCP.** `open_case` gives your own Claude Code or Codex session the full standing orders, one case per
  paper, and the app shows each case live.

### Changed
- An honest mistake leaves the seal questioned at most, never broken.
- A successful reproduction no longer counts in a paper's favour: it speaks for the code, not for the data. The agent also
  says what a change bought before it calls it fraud.
- Prose that oversells a number the paper still prints is spin, not a hidden result.
- Near-certainty is printed as 99.7% or >99.9%, never as 100%.
- One `parry` call can clear several blades.
- Duplicate rows are flagged only when there are more than chance gives on a short form.
- The checks that refused, demoted or blanked findings are gone. A quote or artifact that cannot be found lowers a
  wound's weight; the agent's judgment goes into the report either way.
- A machine with only Claude Code installed now hunts with it by default. `--backend claude --no-research` stops with
  an explanation, since only Codex can keep a hunt offline.
- Both READMEs are rewritten for people who hunt academic fraud with their own tokens.
- A deep wound that names fabrication, alteration or copying brings the score to at least 80.
- Max research audits keep the browser, the shell, the workshop, your MCP servers and every arsenal tool, and a resumed
  Codex session always receives the current orders.
- New standard audits request GPT-6.3-Astra Max with web research and downloads enabled.
  Select `--no-research` for a supplied-materials review or `batch --screen` for local checks
  without a model. Existing queues retain their settings.

### Fixed
- `audit_code` works on folders under guarded permissions. It failed in every call before.
- A hunt started from the command line goes on when nobody is there to answer a request for a file, always takes its agent
  with it when it ends early, and `econoclast resume` picks up one whose process died.
- Excel workbooks with a misspelt layout setting open.
- `match_source` compares rows with missing values; `mille_viae` accepts the paper's own specification as the reference;
  a tool that fails says why.
- Tables with standard errors on a separate row no longer raise false alarms, and dates, clock times, ids and
  single-precision numbers no longer look like tampering.

## [2.1.0] - 2026-10-03 · Resume

### Added
- **Resume the hunt.** A hunt that stops before its verdict keeps everything it found and offers *Resume the
  hunt* on the wall and in its Tabula (and `econoclast resume <case>`): the vault is unpacked, the agent's own
  session is reopened (Claude Code `--resume`, `codex exec resume`) with a summary of the wounds and parries so
  far, and the Sicarius reassembles on the wall. A session the agent lost starts fresh from the case files.
- **Automatic retries.** Every run that ends without a verdict is classified (network, usage limit, login,
  refusal, crash, stopped early). A dropped connection or an overloaded/rate-limited service is waited out
  (30 s, 90 s, 4 min) and resumed on its own; an agent that stopped early is sent back once or twice.
- **The region guard.** Before and during every agent run the runner checks the country of the machine's public
  IP; while it is in `blocked_regions` (default CN, HK, MO, TW) the agent does not start or its process group
  is frozen, so nothing is sent to Claude or Codex, and a banner on the wall says so.

### Fixed
- A dead local proxy ("connection refused", ECONNREFUSED) and "Rate limit reached" are network trouble and are
  retried, not reported as a model refusal or a usage limit.
- Stop is honoured at every step between agent runs (a region check, a retry wait, a resume); a verdict always
  wins over a Stop that lands after it; one time budget covers a run's retries, and running out of it is a
  resumable failure of its own; a case left "starting" by a runner that died is closed as interrupted.
- One Resume press starts one runner: the case is claimed under its lock, and the buttons wait for the answer.
- An explicit agent path that does not exist (or `off`) disables that agent instead of falling back to another
  installed copy; the tests can no longer reach a real agent.
- Codex `error` events keep their message; Claude Code's own "API Error" lines are no longer narrated as the
  Sicarius speaking; the close reason comes from the agent's error, not the stderr tail.
- `blocked_regions` written as one string ("CN, HK") is read as a list, and bad entries are dropped with a warning
  instead of silently disabling the guard; `NO_PROXY` is honoured like the agent CLIs do.
- A long background conspirator no longer kills the hunt: headless Claude Code only waited 10 minutes for
  background subagents (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS`); it now gets the hunt's whole time budget.
- The end-of-hunt button stayed on the atrium after a failed hunt (it lived on the shared stage); it now
  belongs to the theatre only, and "Back to the atrium" goes to the atrium.

## [2.0.1] - 2026-10-02 · The disk image

### Added
- **A self-contained macOS app and disk image.** `tools/macos/build.py` builds Econoclast.app with its own
  relocatable CPython 3.12 and every dependency inside, a C launcher that embeds that interpreter (so the
  Dock, the menu bar and LaunchServices see Econoclast.app, and a kept-in-Dock tile is the running app),
  precompiled bytecode and an ad-hoc signature, then a dmgbuild image with a mosaic background.
  `--install` installs it into /Applications. Needs macOS 14+ (the numpy/scipy Accelerate builds).
- The app icon follows Apple's grid (rounded square, soft shadow) in Finder, the Dock and Launchpad.
- Tests for the detached hunt (a real runner process whose agent starts the arsenal MCP server from
  mcp.json), the Fabrica's build and run paths, PDF reading with pypdf, and the macOS installers.

### Fixed
- A finished hunt writes `case.closed` before its final status, so the window can no longer stop listening
  while a large vault is still being packed and miss the end of the hunt.
- `fabrica_run` timeouts stop the script's whole process group and keep the output printed so far.
- `fabrica_build` rebuilds a workshop whose base interpreter disappeared, and retries packages one by one
  whenever a batch install fails (uv resolves all or nothing and never prints "error").
- A missing workshop interpreter is reported to the agent instead of raising; the forge's hammer always stops.
- The arsenal MCP server reports Econoclast's version; `python -m econoclast` shows `econoclast` in help.
- `econoclast install-app` refuses to replace the self-contained app or to run from inside it.
- The dev preview server no longer drops sprite requests under load (listen backlog 128).
- Demo recordings store `~` instead of the recording machine's home folder.

## [2.0.0] - 2026-10-02 · Ravenna

A ground-up rebuild. Econoclast is now a desktop app in which a fully autonomous agent tests a paper while
you watch the hunt unfold on a living Ravenna mosaic.

### Added
- **The app.** A native window (pywebview) with a WebGL-free canvas stage composited from generated
  Ravenna-style mosaic art: a prologue in San Vitale, the palace atrium, eight station walls, and the
  Tabula report. `econoclast install-app` installs `Econoclast.app` on macOS. Chinese and English UI.
- **The agent as the worker.** Hunts run Claude Code (`stream-json`) or Codex (`exec --json`) with full
  autonomy by default (no permission prompts, no sandbox, network on), the Playwright MCP for blocked
  downloads, the user's own MCP servers, and (Claude) `conspirator` subagents. Hunts run detached from the
  window and survive closing it. `permissions: guarded` gives a shorter leash.
- **The arsenal**, an MCP server of 27 tools bound to each case: paper fetching and reading, quote
  verification, literature search, dataset discovery and download, FRED and World Bank series, the shared
  quant workshop (`fabrica_build`, `fabrica_run`), reproduction records, the specification curve, wounds,
  parries, pleas to the traveller, and the verdict.
- **The Forum** station and three reality blades: **Inversio** (reverse causality), **Theoria** (theory used
  where its assumptions fail), **Mundus** (mechanisms real people would not follow, impossible magnitudes),
  fed by a sourced field brief (`field_notes`).
- **Novacula**, Occam's razor: theory, mechanisms and assumptions that explain nothing a simpler account does
  not, with a `novacula` tool that compares the plain and the paper's model (AIC/BIC, LR test, cross-validated
  RMSE) on the data.
- **The clepsydra**: a water clock on the wall showing real progress, the current step in plain words, and
  liveness (tool calls, heartbeats from long scripts, and the model's thinking all count as signs of life).
- **Depth-weighted fragility**: the deepest wound counts fully, each further one 30% less, so the score
  follows how deep the worst wounds go rather than how many blades were swung.
- **The vault**: when a hunt closes, data, packages, downloads, PDFs, big outputs and the raw agent log are
  packed into `vault.tar.xz` (`econoclast pack|unpack|clean`); the shared workshop is lean by default.
- **Integrity**: **Falsum** (GRIM, caliper tests, p-curve, repeated estimates, terminal digits; duplicate and
  near-duplicate rows, digit and Benford tests, heaping, impossible values, Carlisle's balance test),
  **Palimpsestus** (version and pre-registration diffs), **Fucus** (spin; abstract numbers no table
  supports), a code audit for undisclosed data steps, and the **seal** (intact / questioned / broken),
  judged apart from fragility.
- The **Fabrica**: a shared local quant environment built with uv (pandas, statsmodels, linearmodels,
  rdrobust, rddensity; heavier packages on demand), where the agent reproduces the headline number.
- A case folder per hunt with an append-only event log, the agent's exact orders (`MANDATE.md`), its raw
  stream, every artifact, and the Tabula as HTML, Markdown and JSON.

### Changed
- The vocabulary: findings are **wounds**, lines of attack are **blades**, the fragility score is read as
  the Emperor's fate (Imperator stat · Laesus · Vulneratus · Moribundus · Cecidit).
- Packages reorganised: `tesserae` (reading), `bibliotheca` (literature, data, code audit), `viae`
  (estimators and data forensics), `case`, `arsenal`, `sicarius`, `fabrica`, `app`.

### Removed
- The fixed LLM-call pipeline (`agent/`, `attacks/`, `llm/`), the Streamlit UI, the old MCP tools, the
  setup wizard and the Claude Code / Codex prompt integrations; the agent now does that work itself.

### Kept
- The estimators and their known-answer tests: the specification curve, McCrary, Callaway-Sant'Anna,
  Sun-Abraham and the Goodman-Bacon contrast.

The 1.x code is preserved under the `v1-final` tag.

## [1.x] (pre-Ravenna)


### Added (self-equipping + schema-validated reads)
- `econoclast setup` now installs a browser for the agent: it adds the Playwright MCP to Claude Code
  (`claude mcp add playwright --scope user`) and to `~/.codex/config.toml`, idempotently. The MCP
  auto-installs its own browser binary on first use. Turn it off with `--no-browser-mcp`. The blocked
  download work order also tells the agent to install a browser itself if it still has none.
- Schema-validated structured output: when the backend is Claude Code, the paper-comprehension and
  intake reads pass `--json-schema`, so the model returns a guaranteed-shape object in
  `structured_output` instead of JSON parsed out of prose. Codex keeps the prompt contract. A new
  `json_schema` argument threads through `Backend.complete` and the providers.

### Added (agent-delegated downloads for blocked sites)
- Econoclast acts as the boss and the agent does the work. When the plain HTTP download is blocked by
  an anti-crawler defence (a 403, Cloudflare, a JavaScript gate, a cookie wall), Econoclast hands the
  agent a work order instead of carrying its own browser: `Backend.fetch_into` runs `claude -p` (with a
  `Bash,Read,Edit,Write,WebFetch,WebSearch` allowlist) or `codex exec` (workspace-write with network),
  so the agent gets past the wall with its own tools, a browser MCP, curl with cookies, or a web search,
  and saves the file into the cache. Applies to paper fetching (`ingest/fetch.py`) and dataset
  acquisition (`replication/acquire.py`), with a search-only last resort by paper title. New provider
  method `run_task`; gated by `agent_download` (default on). Replaces the bundled Playwright fallback
  (the `browser` extra and `ingest/browser.py` are removed).

### Changed (native-LLM only: Claude Code or Codex)
- Econoclast is now a pure native-LLM tool. Removed the deterministic forensics entirely (statcheck,
  GRIM/GRIMMER, p-curve, caliper, TIVA, Benford, terminal-digit) and the whole offline path. The
  verdict now comes from the grounded model critique, the research-then-verify pass, and the
  specification-curve replication.
- Removed the multi-model router and every API/local provider (OpenAI, Anthropic, Google, OpenRouter,
  Ollama, LiteLLM) and the offline mock. The only backends are the Claude Code and Codex CLIs, driven
  by subprocess with their own subscription auth. A new `llm/backend.py` replaces `llm/router.py`; if
  neither CLI is on PATH, Econoclast stops with a clear message instead of degrading.
- `config.py` lost model routing, API keys, and the `offline` flag; it now carries only the backend
  choice (auto | claude | codex). Removed the `econoclast forensics` and `econoclast models` commands
  (added `econoclast backend`), the `--offline` / `--no-llm` flags, and the `econoclast_forensics` MCP
  tool. The report no longer has a forensic battery; the fragility integrity override now keys off a
  high-confidence reporting-inconsistency finding. Tests inject a fake backend; nothing spawns a CLI.

### Added (talk once, let the AI decide)
- Interaction redesign for non-technical users: intake now returns a one-line `plan` and a single
  `blocking_question` so the agent states what it will do and proceeds, instead of opening a question
  round. The data and the claim default on their own; only the paper is ever required. The skill,
  command, and Codex prompt add feedforward before the run, graceful degradation when no data is found,
  and refine-without-restart. The whole flow and the friction it removes is documented with before/after
  sequence diagrams in `docs/interaction-design.md`, and the new interaction diagram is in the README.
- Conversational intake: `agent/intake.py` + the `econoclast_intake` MCP tool turn a free-text request
  into a structured understanding plus a short list of plain-language questions, so a non-technical
  user can be served in one message.
- AI comprehension: `agent/comprehend.py` reads the paper with the model and decides the design,
  methods, headline claim and direction, variables, and dataset links, then drives design-gating,
  dataset discovery, and the critique. Keyword detection is the fallback when no model is configured.
- The Claude Code skill/command and the Codex prompt are rewritten as a one-shot playbook: ask only
  what is missing, run `econoclast verify`, and explain the result in plain language.
- Project structure to match the maintainer's agent projects: a root `CLAUDE.md`, an `install.sh`
  one-command setup, and `schemas/` (intake, comprehension, finding, report). README roadmap removed;
  authorship set to shoal-rat.

### Added (research-then-verify, instead of hardcoding every method)
- The agent now researches methods it does not cover. `detect_methods` + `method_coverage` split a
  paper's estimators into built-in checks vs ones that need research; for the latter, Econoclast
  retrieves the method's assumptions and diagnostics from the literature and audits the paper against
  them (`methodology-audit` attack). Validated live on a synthetic-control paper.
- Every model prompt carries an epistemic rule: do not guess, lean on retrieved sources, mark
  unverified points and give them low confidence; the referee discounts unverified findings.
- `--deep`: branch-and-merge. Run several verification strategies for a hard question and let a judge
  keep the best-supported, dropping duplicates and weak points.
- `--allow-code`: the agent writes and runs a diagnostic for an uncovered method when a dataset is
  available (opt-in, untrusted, denylist-guarded).
- See docs/philosophy.md.

### Added (roadmap completion)
- **McCrary (2008) density test** for RDD manipulation (log-density jump + standard error + bandwidth
  scan), replacing the binomial screening test. Validated against synthetic clean/manipulated data.
- **Staggered-DiD estimators**: Callaway and Sant'Anna (2021) group-time ATT with a clustered
  bootstrap, Sun and Abraham (2021) interaction-weighted event study, and a Goodman-Bacon style
  TWFE-vs-CS contrast that flags negative-weight bias. Validated against synthetic data with a known
  dynamic effect.
- **Citation verification** (`citation-check`): the bibliography is matched against Crossref to flag
  unresolved or fabricated references.
- **Ensemble voting** (`--ensemble N`): run each LLM attack N times and keep only findings that recur.
- **GROBID ingestion** for hard PDF layouts (set `ECONOCLAST_GROBID_URL`); falls back to PyMuPDF/pypdf.
- **`econoclast reproduce`**: run an author's replication package (opt-in, untrusted).
- **`econoclast batch`**: review a whole folder and rank papers by fragility.
- Project files: CITATION.cff, SECURITY.md, CODE_OF_CONDUCT.md, a pull-request template, and `py.typed`.

### Added
- **Autonomous `econoclast verify <path or URL>`**: one line in, full verdict out. Fetches the paper,
  runs forensics + critique, finds the dataset named in the paper (Zenodo, Dataverse, OSF, GitHub, or a
  direct file), downloads and unzips it, asks the model to map the paper's variables onto the dataset
  columns, and runs the specification curve. `--data` to use a local dataset. Also exposed as the
  `econoclast_verify` MCP tool so an agent can run it from a single instruction.
- New README with SVG banner and pipeline diagram; all emojis removed across the README, docs, and the
  CLI / report / UI output; prose de-AI-ed.

### Added (earlier in this cycle)
- **Replication mode** (`econoclast replicate`, `pip install econoclast[replication]`): specification-
  curve / multiverse analysis that re-estimates the headline coefficient across every defensible
  combination of controls × fixed effects × clustering × sample and reports the share that survive;
  RDD manipulation + bandwidth-sensitivity and DiD pre-trend screening checks; spec-curve plot; folds
  into `review` via `--replicate`. Re-estimated in-process (statsmodels) - never runs author code.
- **No-API-key backends**: drive Claude Code (`--backend claude`) or Codex (`--backend codex`) via
  subprocess; auto-detected when no API key is set.
- **MCP server** (`econoclast mcp`) exposing `econoclast_forensics` / `econoclast_review` /
  `econoclast_replicate` / `econoclast_list_attacks`; Claude Code plugin (slash command + skill +
  marketplace) and Codex prompts, incl. an agent-driven `/econoclast-setup`.
- **`econoclast setup`** wizard: detect backends, write config, and register the MCP tool.
- **URL ingestion**: `review` / `forensics` / MCP accept a local path **or** a URL (PDF, arXiv
  abstract page, or a journal/landing webpage - downloaded automatically).
- **Credibility controls**: mechanical quote-grounding gate, identity-blind review (default on),
  prompt-injection detection/stripping. See `docs/credibility.md`.

## [0.1.0] - 2026-06-04

First public release.

### Added
- **Ingest:** PDF (PyMuPDF with pypdf fallback), LaTeX (with one-level `\input` resolution), and
  plain-text loaders; section segmentation; conservative regex harvest of statistical claims
  (coefficients, standard errors, t/F/r/z/χ² statistics, p-values, means/SDs, stars, N).
- **Deterministic forensics:** statcheck, GRIM, GRIMMER, p-curve, caliper/z-bunching, TIVA + R-index,
  Benford, terminal-digit - all offline, all unit-tested.
- **Multi-model LLM layer:** provider-agnostic router with fallbacks and cost accounting; OpenAI-
  compatible, Anthropic, Google Gemini, Ollama/local, and LiteLLM passthrough providers; an offline
  mock provider.
- **LLM attacks:** specification-search, cherry-picking, identification-critique (design-gated),
  robustness-coverage, HARKing, over-claiming, literature-contradiction - all quote-grounded.
- **Literature:** keyless OpenAlex / Semantic Scholar / arXiv / Crossref search + local corpus + keyword ranking.
- **Agent & report:** bounded orchestration, referee meta-review synthesis, saturating fragility score
  with an integrity override, and Markdown / JSON / HTML rendering.
- **Interfaces:** Typer CLI (`review`, `forensics`, `claims`, `attacks`, `models`, `ui`, `version`)
  and an optional Streamlit web UI.
- Docs, a synthetic demo paper with planted issues, and a test suite that runs fully offline.

[0.1.0]: https://github.com/shoal-rat/econoclast/releases/tag/v0.1.0
