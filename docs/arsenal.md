# The arsenal

The arsenal is Econoclast's MCP server. Every hunt attaches it to the agent, bound to that hunt's case folder;
you can also attach it to your own session (`claude mcp add econoclast -- econoclast arsenal`), in which case it
opens a fresh case folder for the session. Every tool does real work and leaves an event in the case log.

| Tool | Station | What it does |
|---|---|---|
| `proclaim(station, note)` | all | enter a station; returns that station's orders |
| `fetch_paper(url_or_doi)` | Classis | download a paper (arXiv, DOI, landing pages with `citation_pdf_url`); says plainly when blocked |
| `read_paper(path)` | Scriptorium | outline, extracted statistics, detected designs and methods, dataset links, hidden reviewer instructions |
| `paper_section(index)` | Scriptorium | one section's text |
| `mark_target(claim, ...)` | Scriptorium | record the decree: the headline coefficient, table, design, sample, data availability, real title |
| `verify_quote(quote)` | all | is this quote really in the paper? |
| `abacus()` | Scriptorium | reported numbers that cannot all be true (stars vs coef/SE, p vs test statistic, bounded sample SD and equal-probability CARA lotteries for recognized layouts) |
| `table_constraints(...)` | Scriptorium | check rounded published moments against support and optional grid constraints, with conditional noise estimates |
| `inspect_figure(...)` | Scriptorium | render or compare authorized pages and crops within this case |
| `forensics_paper()` | Scriptorium | GRIM, caliper tests on p and t, p-curve, repeated estimates, terminal digits, abstract numbers absent from the body |
| `compare_versions(earlier, later)` | Scriptorium | diff two versions or a pre-analysis plan: rewritten claims, dropped results, changed estimates, outcomes, sample sizes |
| `field_notes(...)` | Forum | the field brief: actors and incentives, claimed vs real mechanism, institutions, magnitudes, theory, rivals, sources |
| `novacula(data, outcome, simple_terms, extra_terms)` | Forum | Occam's razor on the data: the plain model vs the paper's richer one (AIC, BIC, LR test, cross-validated RMSE) |
| `search_literature(query)` | Forum, Palatium | OpenAlex, Semantic Scholar, arXiv, Crossref |
| `check_references()` | Palatium | references that do not resolve in Crossref |
| `find_data_links()` | Horreum | Zenodo, Dataverse, openICPSR, OSF, GitHub and direct links in the text |
| `fetch_dataset(url)` | Horreum | download and unpack a package (code included) |
| `public_series(source, series)` | Horreum | FRED series and World Bank indicators, no key needed |
| `inspect_dataset(path)` | Horreum | columns, types, missingness, ranges, Stata labels, raw previews only with explicit include_rows |
| `fabrica_build(extra_packages)` | Fabrica | build or extend the shared quant workshop |
| `fabrica_run(script)` | Fabrica | run `.py` / `.R` / `.sh` inside the workshop; returns output tails and new files |
| `prepare_environment(packages)` | Fabrica | Mac research mode. Install compatible Python wheels under this case's `runtime/python/`. |
| `run_submission(script, args, inputs)` | Fabrica | Mac research mode. Run an attached or downloaded program or a conversion script offline in a separate working copy. |
| `reproduce(what, paper_value, reproduced_value, ...)` | Fabrica | record the comparison, absolute tolerance, environment, seed, generating script, input and output paths and file sizes |
| `audit_code(folder)` | Fabrica | every drop, filter, recode, trim, merge and weight in the authors' Stata, R and Python |
| `forensics_data(path, ...)` | Fabrica | duplicate and near-duplicate rows, terminal digits, Benford, heaping, impossible values, Carlisle balance test |
| `mille_viae(spec)` | Aula | the specification curve plus RDD and DiD design checks; records computed wounds itself |
| `investigation_schema()` | all | arguments for competing mechanisms, attribution traces and uncertainty |
| `review_claim(...)` | Curia | quantitative, qualitative or mixed review, sources, adverse evidence and reconciliation |
| `inflict_wound(blade, ...)` | all | record a finding; text wounds must quote the paper, computation wounds must cite artifacts |
| `parry(blade, note)` | all | record a line of attack the paper withstood |
| `plea(what, why, ...)` | all | ask the traveller for a file; waits for the answer |
| `pronounce_verdict(...)` | Curia | compute the score and the seal, write the Tabula with the scope and gaps of the review |

The core instructions live in `arsenal/doctrine.py`. `proclaim` retrieves station and method notes from
`arsenal/guidance.py` on demand. The selected [review mode](batch-audit.md) determines which tools
the agent can call.

## Reporting conduct in a private audit

Call `investigation_schema()` for the current contract. The three hypotheses always have the same
keys. Add `basis` to explain the relative evidence, confidence and effect on the claim. Supply
`rebuttal` with the strongest competing account and the result of testing it.

| What the record supports | Investigation fields |
|---|---|
| Verified change, fabrication or omission | `act_status`, `basis`, `rebuttal`, `result_trace`, `process_trace` and a `confirmed_error` finding |
| Leading hypothesis of deliberate manipulation | `decision=suspected_manipulation`, `basis`, `rebuttal`, moderate or stronger discriminating evidence |
| Established intentional manipulation | `decision=manipulation`, direct evidence, `rebuttal` and all three traces including `intent_trace` |

Traces are top-level objects inside `investigation`, each with `path`, `citation`, `quote` and `context`.
See [the interpretation guide](interpreting-reports.md) for the distinction between observation and cause.
