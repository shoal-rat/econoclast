# The arsenal

The arsenal is Econoclast's MCP server. Every hunt attaches it to the agent, bound to that hunt's case folder;
you can also attach it to your own session. Every tool does real work and leaves an event in the case log.

## Use it from your own session, and watch in the app

```bash
claude mcp add econoclast -- econoclast arsenal
codex mcp add econoclast -- econoclast arsenal
```

Then ask your agent to audit a paper. It starts with `open_case(paper, claim, data, lang, depth)`, which returns the
Sicarius's full standing orders, and works from there with the tools below. Call it again for the next paper: one
connection can work through a whole reading list. The case appears in the desktop app under recent hunts, where you can
watch it live and read its Tabula. If your session ends before the verdict, the app offers to resume the hunt with its
own agent.

## The tools

| Tool | Station | What it does |
|---|---|---|
| `proclaim(station, note)` | all | enter a station; returns that station's orders |
| `fetch_paper(url_or_doi)` | Classis | download a paper (arXiv, DOI, landing pages with `citation_pdf_url`); says plainly when blocked |
| `read_paper(path)` | Scriptorium | outline, extracted statistics, detected designs and methods, dataset links, hidden reviewer instructions |
| `paper_section(index)` | Scriptorium | one section's text |
| `mark_target(claim, ...)` | Scriptorium | record the decree: the headline coefficient, table, design, sample, data availability, real title |
| `verify_quote(quote)` | all | is this quote really in the paper? |
| `abacus(cells)` | Scriptorium | reported numbers that cannot all be true (stars vs coef/SE, p vs test statistic, bounded sample SD and equal-probability CARA lotteries for recognized layouts). Pass the cells you read, in any layout or language; without them it reads the page itself |
| `table_constraints(...)` | Scriptorium | check rounded published moments against support and optional grid constraints, with conditional noise estimates |
| `inspect_figure(...)` | Scriptorium | render or compare authorized pages and crops within this case |
| `forensics_paper()` | Scriptorium | GRIM, caliper tests on p and t, p-curve, repeated estimates, terminal digits, abstract numbers absent from the body |
| `compare_versions(earlier, later)` | Scriptorium | diff two versions or a pre-analysis plan: rewritten claims, dropped results, changed estimates, outcomes, sample sizes |
| `field_notes(...)` | Forum | the field brief: actors and incentives, claimed vs real mechanism, institutions, magnitudes, theory, rivals, sources |
| `novacula(data, outcome, simple_terms, extra_terms)` | Forum | Occam's razor on the data: the plain model vs the paper's richer one (AIC, BIC, LR test, cross-validated RMSE) |
| `search_literature(query)` | Forum, Palatium | OpenAlex, Semantic Scholar, arXiv, Crossref |
| `check_references(references)` | Palatium | references that do not resolve in Crossref; pass the entries when the list is in another language |
| `find_data_links()` | Horreum | Zenodo, Dataverse, openICPSR, OSF, GitHub and direct links in the text |
| `fetch_dataset(url)` | Horreum | download and unpack a package (code included) |
| `public_series(source, series)` | Horreum | FRED series and World Bank indicators, no key needed |
| `inspect_dataset(path)` | Horreum | columns, types, missingness, ranges, variable labels (Stata, SPSS, SAS), raw previews only with explicit include_rows |
| `fabrica_build(extra_packages)` | Fabrica | build or extend the shared quant workshop |
| `fabrica_run(script)` | Fabrica | run `.py` / `.R` / `.sh` inside the workshop; returns output tails and new files |
| `prepare_environment(packages)` | Fabrica | Mac research mode. Install compatible Python wheels under this case's `runtime/python/`. |
| `run_submission(script, args, inputs)` | Fabrica | Mac research mode. Run an attached or downloaded program or a conversion script offline in a separate working copy. |
| `reproduce(what, paper_value, reproduced_value, ...)` | Fabrica | record the comparison, absolute tolerance, environment, seed, generating script, input and output paths and file sizes |
| `audit_code(folder)` | Fabrica | every drop, filter, recode, trim, merge and weight in the authors' Stata, R, Python, EViews, SPSS and SAS code, and in Stata logs |
| `forensics_data(path, treatment, outcome, id_columns)` | Fabrica | copied blocks, copies with noise added, round numbers with noise on top, answers reused at a constant step, totals typed over, change spread evenly up to a ceiling, columns typed in two fonts, moved rows, shifted copies, columns made from other columns, generated data, columns replayed from a known random seed (NumPy, Python, R, Stata) with their line of code, random formulas left in a workbook, villages whose people have nothing in common, panel gaps filled in with a ruler, holes in the ids, the Excel calculation chain, digits, Benford, balance; shows the effect with and without the suspicious rows |
| `plant_fakes(path, treatment, outcome, id_columns)` | Fabrica | what the screens would have missed: nine forgeries planted in copies of this very file, the fewest rows at which each one shows, and how far a hidden one could move the headline |
| `mark_evidence(path, findings)` | Fabrica, Curia | a copy of the authors' data (.xlsx) with the evidence in colour, a note on each spot, and a first sheet that lists the findings and links to them |
| `table_forensics(locator, ...)` | Scriptorium | no data needed: SDs too large for their own minimum and maximum, standard errors that do not follow from the SDs, impossible percentages, parts that do not add up, groups that do not pool, SDs too alike, arms too balanced, independent estimates that agree or succeed too often |
| `match_source(path, other, other_label)` | Palatium, Horreum | was it taken from somewhere else: shared runs of numbers, estimates and passages between two papers; pasted, blurred or identically distributed columns between two datasets, and rows of one that are rows of the other in disguise (shuffled, renumbered, rescaled) |
| `audit_selection(path, unit, used, ...)` | Horreum, Aula | puts the countries, years or firms the authors left out back in, and says how rarely a random sample does as well as theirs |
| `mille_viae(spec)` | Aula | the specification curve plus RDD and DiD design checks; records computed wounds itself. `estimator` may be a script of the agent's own |
| `instruments()` | all | what the agent's scripts can import: Econoclast's own estimators and tests, and those earlier hunts kept |
| `keep_instrument(script, name, purpose, trial)` | all | put a tool the agent wrote on the shelf for later hunts, with the result of its trial on a planted fake and honest data |
| `investigation_schema()` | all | what a wound can say about who did what, why, and how probable each explanation is |
| `review_claim(...)` | Curia | quantitative, qualitative or mixed review, sources, adverse evidence and reconciliation |
| `inflict_wound(blade, ...)` | all | record a finding; a quote or artifact that cannot be found is flagged and weighs less |
| `parry(blade, note)` | all | record a line of attack the paper withstood; several blades can share one call |
| `plea(what, why, ...)` | all | ask the traveller for a file; waits for the answer |
| `pronounce_verdict(...)` | Curia | the fraud ruling, a probability with its reason for each kind of fraud and for an honest mistake, the score and the seal; writes the PDF report and the Tabula |

The core instructions live in `arsenal/doctrine.py`. `proclaim` retrieves station and method notes from
`arsenal/guidance.py` on demand. The selected [review mode](batch-audit.md) determines which tools
the agent can call.

## Instruments of the agent's own

The tools above have gaps, so the agent can fill them. Scripts run with `fabrica_run` can import Econoclast's own code:

```python
from econoclast.viae.tampering import noisy_copies
from econoclast.viae import SpecConfig, run_multiverse
from forged import steady_steps          # kept by an earlier hunt
```

To run an estimator of its own through the whole specification grid, the agent writes a file with one function and passes it
as `"estimator": "code/median.py"`:

```python
def fit(df, spec):   # spec: outcome, treatment, controls, fe, cluster, weights, ...
    ...
    return {"coef": b, "se": se}   # p and n are optional
```

`keep_instrument` copies a script to `~/.econoclast/fabrica/forged/`, where every later hunt can import it. The label says who
kept it, what it does and whether its trial passed; a failed trial is recorded, not refused, and an older version stays in
`older/`. This is code an agent wrote and it runs in later hunts, so look at the shelf now and then:

```bash
econoclast instruments
econoclast instruments --forget steady_steps
```

With `--no-research` the grid keeps to the built-in estimators, because the agent's own code then stays in Codex's sandbox.

## Collecting papers

An MCP session can also gather a scholar's or an institution's papers. [What it does](stemma.md)

| Tool | What it does |
|---|---|
| `open_stemma(name, institution, ...)` | start a family tree, or take one up again |
| `find_institution`, `find_scholar`, `match_roster` | look up places and people in OpenAlex and Semantic Scholar |
| `record_people(people, links)` | put people and advisor links on the tree |
| `gather_works()`, `list_papers()`, `drop_papers(...)` | publication lists, merged by paper; take out a namesake's |
| `download_papers(minutes)` | fetch the pending papers one by one |
| `attach_paper(...)`, `confirm_papers(...)` | file a copy the agent found; settle a doubtful one |
| `close_stemma(summary)` | write the tree, the list and the CSV |

## Saying what happened

`investigation` on a wound records the act and the judgment:

| Field | Says |
|---|---|
| `act_status` | `fabrication`, `alteration`, `omission` or `copying` |
| `decision` | `manipulation` (deliberate), `suspected_manipulation`, `selection` or `error` (an honest mistake) |
| `act`, `attribution`, `intent` | what was done, by whom, and what shows it was deliberate |
| `basis`, `rebuttal` | the evidence that decided it, and the best innocent explanation with the test that broke it |
| `odds` | the probability of each kind of fraud and of an honest mistake |
| `result_trace`, `process_trace`, `intent_trace` | passages in local files, located for the reader |

Everything is optional and nothing is refused: the agent decides, the record shows what it decided on.
`pronounce_verdict` does require a probability and a reason for every kind. See [Reading a Tabula](interpreting-reports.md).
