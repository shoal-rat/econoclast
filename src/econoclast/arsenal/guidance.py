"""The orders handed over at each station, and the methods for a given design or suspicion."""

from __future__ import annotations

import re

# Handed over by proclaim() exactly when the agent enters a station, so the instructions arrive just in time
# and survive context compaction. The walk has an order; the agent may return to any station.
STATION_ORDERS = {
    "classis": """\
Get the paper's full text into paper/.
1. fetch_paper(url_or_doi) first: it handles arXiv, DOIs and landing pages with a citation_pdf_url.
2. If it is blocked, get past the wall yourself: the browser tools (Playwright MCP) to open the page and download
   the PDF; `curl -L -A "Mozilla/5.0 ..." -c cookies -b cookies`; or an open version: arXiv, SSRN, NBER,
   RePEc/IDEAS, the authors' homepages, OSF/SocArXiv, a university repository, Google Scholar's "all versions".
   A working-paper version is fine: say which version you got.
3. Only after real effort, plea(what="the paper PDF", ...) and wait for the traveller.
4. read_paper(path) on what you saved.""",
    "scriptorium": """\
Read the paper the way a fraud investigator reads a ledger.
1. Read paper/paper.txt for the parts that carry the claim: abstract, introduction, data, empirical strategy, main
   results table, robustness, conclusion, table notes and footnotes. The confessions hide in the notes.
2. mark_target(...) with the ONE headline claim the story rests on: coefficient, table and column, outcome,
   treatment, sample, estimator, data-availability statement, the paper's real title, and the decisive test: the
   one check that would expose this result if it was made up.
3. Examine the parchment for forgery and rouge:
   - abacus(): numbers that cannot all be true;
   - forensics_paper(): GRIM, bunching just past significance, p-curve, repeated estimates, last digits, abstract
     numbers no table supports;
   - table_constraints(...) and table_forensics(...) on every table that matters: impossible SDs and percentages,
     groups that do not pool, spreads too alike, balance too good, separate studies that agree too well;
   - inspect_figure(...) on every figure that carries the claim: reused panels, edited marks, error bars that do
     not match the table, axes that sell the effect.
   Fingerprints of invented numbers -> falsum. Advertised numbers the body never shows, buried nulls, "marginally
   significant", relative-for-absolute framing -> fucus.
4. Hunt down the other versions: earlier NBER/SSRN/arXiv drafts, the authors' old PDFs (the Wayback Machine keeps
   them), conference versions, the thesis chapter, and any registry entry or pre-analysis plan (AEA RCT Registry,
   OSF, EGAP, ClinicalTrials.gov). compare_versions(...) each one. A primary outcome that changed, a null that
   vanished, a sample cut that arrived late, a hypothesis rewritten after the result -> palimpsestus.
5. Check for borrowed work: check_references() on the bibliography, then proclaim with focus="copying" and search the web
   for the paper's rarest numbers and sentences. match_source(...) against every candidate you find.
6. Look into the record: PubPeer, Retraction Watch, comments and failed replications of this paper, corrections to
   the same authors' other papers, other papers on the same data that report different counts or means.
7. Keep a list of every researcher degree of freedom you see (sample, window, controls, fixed effects, clustering,
   functional form, outcome definition, bandwidth). Palatium and Aula need it.""",
    "forum": """\
Learn the world the paper claims to describe. Whoever knows how the market really works catches what no regression
check can: data nobody could have collected, causality running backwards, a mechanism no real person would follow.
1. Name the field and the setting precisely: market, country, period, population, policy.
2. Learn the real world from sources, with the web and search_literature:
   - institutions: the law, the regulator, the contracts, the calendar of events (selection into treatment often
     hides in who chose the policy, when, and why);
   - how the actors actually decide: surveys, interviews, trade press, industry reports, the paper's own setting;
   - stylised facts and plausible magnitudes: size of the sector, prices, budgets, shares, elasticities from
     meta-analyses and handbook chapters.
3. Ask whether the data could exist: could this team have surveyed that many people in that time and on that budget?
   Did the agency, archive, firm or register exist, publish that variable, cover those years? Do the response rate
   and the attrition look like any real survey? Did the ethics approval, the funder and the fieldwork firm exist?
4. Learn the theory the paper leans on: its key assumptions, the prediction that sets it apart, its known critiques.
5. Record it with field_notes(...): the actors and their incentives, the mechanism the paper claims versus the one
   real actors follow, institutions and timing, magnitudes, the theory, rival explanations and your sources.
6. Swing the four reality blades, each ending in a wound or a parry:
   - inversio: could the outcome drive the treatment? Which moved first, who chose the treatment and on what basis,
     is there simultaneity, anticipation or selection on the outcome?
   - theoria: does this setting satisfy the theory's assumptions? Does the paper test the distinctive prediction, or
     one every rival shares? Was the theory added after the fact?
   - novacula (Occam's razor): list every construct, mechanism and auxiliary assumption and ask what each explains
     that a simpler account does not. Signs of forcing: an assumption right after a contradicting fact, opposite
     mechanisms for two groups, a story that would have explained the opposite result just as well. With data, fit
     the plain model next to the paper's with novacula(...).
   - mundus: would real people act as the mechanism requires? Are the magnitudes possible given the size of the
     sector, prices and budgets? A result the world cannot produce points back to the data: test it for falsum.
   Quote the paper in every wound and cite the real-world source in the detail.""",
    "horreum": """\
Find the data. In this order:
1. The replication package: find_data_links(); the journal's supplementary page; openICPSR/AEA, Harvard Dataverse,
   Zenodo, OSF, GitHub, Mendeley Data, ICPSR, the authors' websites. fetch_dataset(url) for direct links; your
   browser or curl for the rest. Take the original files, .xlsx and .dta included: their insides keep history.
2. The sources behind it, whether or not there is a package: public_series() for FRED and World Bank; BLS, Census,
   Eurostat, OECD, IMF, national statistics offices. Merging the authors' file against the public original exposes edited
   cells one by one. Write down everything the source offers (countries, years, variables) next to what the paper used:
   whatever was there and went unused without a word goes to audit_selection.
3. If the data sits behind a login or nowhere you can reach, plea(what=..., why=...) naming the exact package and
   its URL, then continue with what you have.
4. inspect_dataset(path) on the main table: counts, ranges and missing values against what the paper reports. Look for
   other public datasets it could have been copied from and run match_source(...) on them.
Keep the whole package in data/, code included: the Fabrica audits it.
No data is the usual case, and the hunt goes on: proclaim("horreum", focus="no_data") and work from the printed numbers,
official statistics and rebuilt samples. A paper that promises its data and does not deliver it has told you something:
record it.""",
    "fabrica": """\
Reproduce the headline number, then find out what makes it true.
1. fabrica_build(extra_packages=[...]) with whatever this paper needs (pyfixest, differences, pysyncon, doubleml).
   The shared workshop is where Python packages go; keep the case folder free of virtual environments. For a large
   or unfamiliar authors' program there is also prepare_environment and run_submission, which run it in isolation.
2. Write code/reproduce.py: load the data, rebuild the paper's own specification (same sample, controls, fixed
   effects, clustering, weights) and print the focal estimate. If the authors' code is in the package (Stata, R,
   Python, EViews, SPSS, SAS), copy their exact choices; run R with Rscript when installed; translate the rest to Python.
3. fabrica_run("code/reproduce.py"), then reproduce(...) to record the paper's value against yours. A gap that
   survives honest effort is a speculum wound citing the script and output. A match is a parry.
4. audit_code("data") lists every drop, filter, recode, trim, merge and weight. Rerun the headline without each step
   the paper never mentions. A silent step that carries the result is a speculum wound quoting the code line.
5. forensics_data(main table, treatment and baseline covariates for an experiment, outcome, id columns): copied
   rows and blocks, rows moved out of sequence, columns made from other columns, invented digits, too-good balance,
   twins at a constant step, totals somebody typed over, change that ends at a ceiling, and in the original Excel
   file the fonts and the calculation chain that remember which rows were pasted or moved. It also plays back what
   NumPy, Python, R and Stata give after common seeds: a "measured" column that set.seed(123) returns value for value
   was never measured.
6. Chase every flag to the rows. Print them, compare them with their neighbours, and rerun the headline without them.
   Rows that are odd AND carry the result are the crime scene: record falsum with act_status and what was done, and
   mark_evidence(...) colours them in the authors' own table for whoever has to believe you.
7. Nothing flagged? plant_fakes(...) with the same columns forges copies of this very file and tells you which forgeries
   would have shown, from how many rows, and which would not. Rule out the first kind with that number. Hunt the second
   kind elsewhere: earlier versions, the raw survey, official totals, a test you write for this file.""",
    "palatium": """\
The method blades against the palace guards: labyrinthus, canistrum, persona, scutum, augur, tuba, bibliotheca.
Use your field brief: the strongest method wounds come from knowing what a careful insider would have checked.
For each blade, build the strongest case against the paper on that front, then decide:
- inflict_wound(...) with a verbatim quote (verify_quote first), a severity you would defend to the authors' faces,
  and a concrete remedy; or
- parry(blade, note) saying which defence held.
Choices are evidence too. When every debatable choice leans toward the headline, say so: that is selection, and
labyrinthus or canistrum should name it.
Use search_literature for bibliotheca (novelty claims, contradicting findings) and for any estimator you do not know
cold. check_references() catches citations that do not resolve: one that exists nowhere was invented (falsum), and
one that says something else is bibliotheca.
Where a doubt can be tested on the data in a few lines, test it (fabrica_run) and cite the artifact.
With subagents available, send conspirators to work blades in parallel; you own every wound they record.""",
    "aula": """\
A thousand roads. With data:
1. Build the multiverse from the degrees of freedom you collected: controls_pool, fixed_effects options, cluster
   options, sample_filters (pandas query strings), estimator; the paper's sign as preferred_sign. For RDD set
   running_var and cutoff; for DiD set unit, time and either treated + treat_time or cohort.
2. mille_viae(spec): it runs every road, draws the curve, and records the computed wounds itself.
3. Ask where the paper's own road sits. A published estimate at the lucky edge of the curve was picked.
4. Add your own computation wounds for diagnostics you ran by hand (placebo dates, permutation tests,
   leave-one-out, dropping the flagged rows, alternative clustering, wild bootstrap).
Without data: compute how small a bias, a reclassification or a trend difference would erase the result, then go on.""",
    "curia": """\
Pronounce. review_claim(...) sums up what is left of the claim. Then pronounce_verdict(...):
- fraud_call: fabricated (made up or copied), manipulated (changed, hidden or hand-picked), suspicious or clean. The call
  follows your odds: when one kind of fraud stands above one half, name it, fabricated or manipulated, and let
  fraud_confidence carry the doubt. Say what the act bought: that sentence is the heart of the accusation. A successful
  reproduction, yours or anybody's, speaks for the code and says nothing about where the data came from. suspicious is for
  a serious lead below one half. An honest paper gets clean, said just as plainly, whatever its misprints and
  overstatements: clearing a good paper is worth as much as catching a bad one;
- omission is for data and results the reader cannot find in the paper. When the contrary number is still printed there,
  prose that oversells it is spin: a fucus wound, and the ruling stays clean. A caveat cut between drafts weighs as
  omission when the number behind it went too;
- fraud_confidence: how sure you are, 0 to 1. Your doubt goes in this number, so the words can stay plain;
- fraud_odds: a probability for each of fabrication, alteration, omission, copying and error. The first four mean done to
  deceive. error is the chance that an honest mistake explains the worst thing you found, not that the paper contains a
  typo. Work them out with proclaim("curia", focus="error_or_fraud") from everything on record, not from the last thing
  you saw;
- fraud_reasons: for each of the five, why that number: the traces behind it, or the tests that came back clean and,
  from plant_fakes, how small a forgery they would have caught;
- fraud_case: what was done, where it shows, what it bought, in two to four sentences;
- headline: one sentence the traveller will remember;
- assessment: 3-6 sentences tying the deepest wounds to the claim;
- change_my_mind: the concrete record that would overturn you;
- public_comment, when a finding is solid: the strongest one as a note for PubPeer or the editor, under 150 words, in English,
  and below it the same in the traveller's language when that is another one. Open with the two places and how they are
  related. Give the sheet, the rows and one example with its numbers, say how many match and how many do not, name the
  result that rests on it, and end with the one question whose answer settles it. A stranger should be able to check it in
  two minutes, so it states what the file shows; what you conclude from it stands in the report;
- survived: the parts of the paper that held up.
Then write your final message for the traveller (see the standing orders).""",
}


GUIDES = {
    "did": "Check the actual treatment map, dates and comparison support against a roster or directive. "
           "Test pre-trends, anticipation, spillovers, changes in composition and timing heterogeneity. "
           "Quantify the untreated trend difference that reverses the effect. Check effective clusters.",
    "iv": "Map assignment to exposure. Check first-stage strength and weak-IV intervals. Bound direct paths "
          "that break exclusion. Identify compliers and test the implications of monotonicity.",
    "rdd": "Verify the cutoff rule and running variable against source records. Test sorting, covariate jumps, "
           "other policies at the threshold, bandwidths and placebo cutoffs. Separate local and global claims.",
    "rct": "Compare allocation records with the protocol, baseline counts and follow-up. Check attrition bounds, "
           "treatment receipt, randomization units, spillovers and ITT versus treatment-on-treated.",
    "matching": "Test overlap, post-match balance, extreme weights and sensitivity to an omitted confounder. "
                "Compare common-support estimates to the target population.",
    "panel_fe": "Recover the within-unit contrast. Check sample turnover, time-varying shocks, collinearity "
                "and the independent assignment units behind uncertainty estimates.",
    "structural": "Identify which moments discipline the parameter. Rebuild a counterfactual changing the least "
                  "identified assumption. Test whether policy ranking survives and state the welfare units.",
    "archive": "Trace the claim back to dated registers, shelfmarks, image provenance and independent copies. "
               "Test the actual assignment or sampling rule against exceptions. Compare surrounding pages, "
               "other editions and transcription conventions before identifying any substitution or omission. "
               "Open the official reports the paper cites and count: participants, firms, provinces, years. Look at "
               "reproduced documents letter by letter (inspect_figure): proportional spacing, curly quotes, justified "
               "margins and a font younger than the document do not come out of a 1950s typewriter.",
    "qualitative": "Trace speaker, audience, date, genre, translation and selection to the source. Restore the "
                   "surrounding passage. Search the excluded corpus for a counterexample or rival reading. "
                   "Use review_claim.sources for extracts.",
    "forger": "Sit in the forger's chair. You need this result, you know the literature, and you know what referees check. "
              "Write your own plan for faking this very paper in notes/forger.md: what you would invent, borrow, move, "
              "drop or blur, and how you would cover it. Then counter each move.\n"
              "- Invent numbers by hand: people avoid repeats and extremes and love some digits. forensics_data, "
              "forensics_paper, table_forensics.\n"
              "- Draw them from a random generator: too normal, too independent, too complete, no rounding where people "
              "round, no clustering by village, school or interviewer. forensics_data, then intraclass correlations. Most "
              "people set a seed first, and then the whole forgery can be played back: forensics_data names the line of code. "
              "A home-made simulation has its own order of draws, so when a file smells of one, write the ten lines you think "
              "made it and compare.\n"
              "- Copy real records and add noise: near-twins, whole numbers that turned fuzzy, noise that is the same size "
              "everywhere and clipped at the ends of the scale. forensics_data, match_source.\n"
              "- Move a dataset abroad: dollars times an exchange rate, a new country in the title. The multiplication leaves "
              "gaps between the numbers. Look at the raw values, find the factor, divide it out and see whose data that is.\n"
              "- Borrow another dataset under a new name: same order, same distribution, same odd values. match_source.\n"
              "- Move rows or swap labels between arms: broken sort order, the calculation chain, extreme values on the "
              "convenient side only. forensics_data with treatment and outcome.\n"
              "- Grow the later waves out of the first: follow-ups that repeat the baseline to the point or differ from it by "
              "small bell-shaped noise, heaps at round numbers that vanish after wave one, a wave-to-wave correlation higher than "
              "any public panel gets for the same question, repeats that depend on the arm. Put the waves side by side per person.\n"
              "- Fill the holes: a balanced panel with no word on missing values, built from sources that have them. Look up the "
              "source's coverage, country by country and year by year: whatever it lacks and the paper has, somebody made. "
              "Dragging cells in a spreadsheet leaves straight lines and constant growth. forensics_data (filled-gaps).\n"
              "- Delete what hurts: holes in the ids, attrition that differs by arm, a sample size that shrinks between "
              "drafts, countries left out. forensics_data, audit_selection, compare_versions.\n"
              "- Fake only the tables: percentages of no whole person, groups that do not pool, SDs too alike, separate "
              "studies that agree too well and never fail. table_forensics.\n"
              "- Fake the robustness section: estimates that barely move when a third of the sample leaves. Compute how "
              "much they had to move.\n"
              "- Shop for seeds, windows, bandwidths, controls: mille_viae, and see how lucky the published road is.\n"
              "- Reuse, flip or relabel an image: inspect_figure.\n"
              "- Invent the paperwork: a survey firm, an ethics number, a registry entry, references. Look each one up.\n"
              "- Hide behind excuses: confidential data others obtained easily, a lost hard drive, a coauthor who left. "
              "Check who else has used that source.\n"
              "This list is where you start. A careful forger has read it too, so invent the move that is missing from it, "
              "and the test that catches it. Try every new test on a fake and an honest dataset you simulate yourself: "
              "keep it when it tells them apart.",
    "no_data": "No dataset is the normal case, and a table still talks. Work outward from the printed numbers.\n"
               "0. If the paper prints its data (an appendix listing, a figure you can digitize), type it in and recompute "
               "everything: each mean, each count in the prose (\"thirteen firms fell\"), each regression. Whoever changed the data "
               "had to change it everywhere, and usually forgot a sentence. Forty numbers read off a scatter plot are a dataset too: "
               "save them as a csv, in the order they were plotted, and give it to forensics_data.\n"
               "1. Rebuild. Copy every descriptive and result table into notes/. Denominators, group means, SDs, "
               "percentages, N by column, t and p, implied residual variance (SE times root N): table_constraints and "
               "table_forensics tell you which cells cannot coexist. Start with the mean, SD, minimum and maximum of every "
               "variable (summary_rows), then hold the subgroup tables to the same range: an SD too large for its own "
               "minimum and maximum has sat in a leading journal for seven years.\n"
               "2. Hold them against the world. For every mean, share and trend, fetch the same quantity from an official "
               "or independent source (statistics offices, World Bank, FRED, census, central banks, industry yearbooks, "
               "other papers on the same survey): same country, same year, same definition. A sample that misses its own "
               "population by miles was not drawn from it. A table with the same N for every variable, from sources with gaps, "
               "means somebody filled them: find which years and countries the source never had. One that hits a published figure to the last digit may have "
               "been written from it.\n"
               "3. Ask whether it could be collected: headcount of the agency or village, survey cost, field time, response "
               "rates in comparable surveys, whether the variable existed that year, whether the policy was in force.\n"
               "4. Rebuild the data. Use the public source to assemble the closest possible sample and run the paper's "
               "regression on it. When honest data give a different sign or a tenth of the size, say so with the numbers.\n"
               "5. Simulate both stories in code/: honest data with the printed moments, and data faked the way you suspect. "
               "Print the paper's tables from each a few thousand times and see which one looks like the paper. The ratio "
               "of the two likelihoods is what moves your probabilities.\n"
               "6. Look at the silence: a data statement that promises and does not deliver, no codebook, no field dates, "
               "no named collector. Record it.",
    "error_or_fraud": "Slip or lie? Lay the two stories side by side and make each predict something.\n"
                      "- Direction. Errors fall on both sides of the truth. Count how many anomalies help the headline: "
                      "nine of ten is not carelessness (binomial, one line).\n"
                      "- Mechanism. A slip has a boring cause you can replay: a shifted row, a bad merge, a swapped label, "
                      "degrees of freedom, a unit, a missing-value code of -99. Replay it. If it reproduces the exact wrong "
                      "number, it is an error, and you say so.\n"
                      "- Effort. Nobody adds a constant to 31 rows, reorders a sheet or relabels an image by accident.\n"
                      "- Repetition. The same oddity in other tables, other papers, other coauthors' work: follow the name "
                      "that is always there.\n"
                      "- Concealment. A step missing from the text, a comment deleted from the code, a footnote that denies "
                      "it, a refusal or a changing story when asked, a silent correction.\n"
                      "- Purchase. Fraud buys something: a bigger or significant effect, a second study, a full sample, a cleaner "
                      "story, a secondary result over the line. Undo the change, rerun every claim it touches and say what it bought. "
                      "Then replay the innocent route in the authors' own software: a timeout that carries the last answer forward, an "
                      "experimenter who pushes stuck participants on, a raw file and a cleaned one saved on different days. A route "
                      "that produces the exact records earns the weight for error. One you can only imagine earns a share of it, and "
                      "answers that no route in the program could have written count as evidence against the file.\n"
                      "- Provenance. A replication that succeeds shows that this file gives these results. Tampered data reproduce "
                      "perfectly, and so do invented data. Whether the file is a true record of the world is a separate question, "
                      "answered by the traces of collection: order, timing, rounding, ids, the raw export against the cleaned one, "
                      "outside sources.\n"
                      "- Reach. Nobody invents only the clock. When one part of a record cannot have happened (one interviewer in "
                      "two homes at once, visits on a day the office was shut), a made-up survey explains it better than any slip. "
                      "Follow it into the rest: do neighbours resemble each other, do answers hang together the way people's do, "
                      "does each interviewer have a habit, does the second round remember the first? A file that fails there "
                      "too was never collected, whether or not the impossible part carries the headline. Extent decides: a failure "
                      "that runs through the whole file is a survey nobody ran, nine odd records from one session are an incident.\n"
                      "Then put numbers on it. Start from what is usual (misprints are in most papers, hidden choices in many, "
                      "invented data in a few in a hundred), multiply by how much better each trace fits one story than the "
                      "other, and count correlated traces once. Write the result into odds and into fraud_odds.",
    "selection": "Hand-picked samples are the commonest cheat because every row is real. Go to the source the authors name and "
                 "list what it holds: all countries, years, firms, variables, waves. List what the paper used. Read what it "
                 "says about the difference; a reason that would also exclude a country they kept is no reason. Then put "
                 "everything back: audit_selection on the full data gives their sample, the whole world and the left-out "
                 "part, names the countries that would have hurt, and says how rarely a blind choice does as well. Do the "
                 "same by hand for start and end years, outcome definitions, control sets, subgroups and comparison "
                 "countries. Compare with who other papers on this question include. Data that was there, was not used, was "
                 "not mentioned, and would have killed the result: canistrum with act_status omission.",
    "copying": "Search the web for the paper's rarest numbers in quotes (a coefficient with its standard error, an odd sample "
               "size, a mean with four digits), its unusual sentences, its variable list and its survey questions, in the "
               "original language and in translation: copying likes to cross a language. Look for older papers on the same "
               "setting, theses, working papers, consultancy reports, retracted articles, and public datasets with the same "
               "shape. Download every serious candidate and run match_source against the paper and against the data. "
               "Then match the paper's own files against each other, each sample and wave with every other: a second survey is "
               "often the first one shuffled, renumbered and shifted, and same_people finds the partners. "
               "Identical estimates in a different country, year or sample are fabrication by relabelling. Check the dates to "
               "see who came first. For each reference that carries weight, open it and see whether it says what it is cited for.",
    "noise": "Added jitter, masking or swapped records leave traces: grid violations, clipped endpoints, variance "
             "without covariance, residual dependence across releases. Estimate the noise scale, line it up with the "
             "linked or earlier version, and see whether the result only exists after the noise. Read the privacy "
             "disclosure: undisclosed noise is an alteration.",
    "figures": "Use inspect_figure on the original and compare the plotted marks, not just captions. Digitize the "
               "decisive values and hold them against the table. Hunt for repeated traces, cloned or flipped panels, "
               "splice seams, impossible intervals, marks that moved between versions, broken axes. Compare with the "
               "authors' earlier publications. A reused image under a new label is fabrication: say so.",
    "statistics": "Use abacus, table_constraints and forensics_paper to locate the impossible cells, then recompute "
                  "them allowing for rounding and missing values. One slip is an error. Several slips that all help "
                  "the headline are a pattern: count them, compute how likely that is, and name it.",
    "versions": "Use compare_versions on dated editions and the analysis plan. Track outcomes, silent exclusions, "
                "vanished nulls, new hypotheses and effect sizes that grew. Line the changes up by date and by whom "
                "they favour. Changes that all favour the headline were made for it.",
    "data": "Compare raw records, dictionary and submitted code. Run forensics_data with the outcome and id columns. "
            "Check IDs, duplicate joins, missing codes, attrition, exclusions and weights. Rebuild counts before and "
            "after each disputed step, rerun without it, and measure how much of the result it was carrying.",
    "manipulation": "Work it like a case. The act: which rows, cells, images or records were made, changed or hidden? "
                    "The method: copied blocks, a column plus a constant, rows moved between groups, swapped "
                    "conditions, invented respondents, a dropped outcome. The trace: file metadata and calculation "
                    "chains, sort order, formulas turned into values, fonts, timestamps, registry dates, git history. "
                    "The gain: undo the act, rerun, and see how much of the headline was bought. The hand: who held "
                    "the file, when, and who else had access. Then try the innocent story, a merge bug or a coding "
                    "slip, and see whether it predicts the same direction, the same rows and the same silence. When it "
                    "does not, name the act and call it deliberate.",
    "robustness": "Define the estimand, minimum meaningful effect, reference, controls and plausible alternatives "
                  "before varying assumptions. Report sign and materiality thresholds separately. Record failures "
                  "and uncertainty. A share of specifications is descriptive.",
}

# Only the reviewer-selected design/estimator can trigger method-specific instructions automatically.
# A word in the bibliography (or an ordinary English 'did') is not a research design.
_PATTERNS = {
    "did": r"\b(?:DiD|DID|TWFE)\b|(?i:difference[- ]in[- ]differences?|event[- ]stud(?:y|ies))|双重差分|事件研究",
    "iv": r"\bIV\b|(?i:\b2sls\b|instrumental variable)|工具变量",
    "rdd": r"\bRD[D]?\b|(?i:regression discontinuity)|断点回归|回归不连续",
    "rct": r"(?i:\brct\b|randomi[sz]ed (?:trial|experiment|control|assignment))|随机(?:试验|实验|分配|对照)",
    "matching": r"(?i:propensity score|\bIPTW?\b|matching|synthetic control)|匹配|合成控制",
    "panel_fe": r"(?i:fixed effects|panel_fe)|固定效应",
    "structural": r"(?i:structural|discrete choice)|结构(?:模型|估计)",
    "archive": r"(?i:historical|archiv|manuscript)|档案|史料|手稿|经济史",
    "qualitative": r"(?i:qualitative|hermeneutic|interview|discourse|oral history)|质性|定性|访谈|话语|口述史",
}

_LOCAL = ("This hunt works from the case files alone: use what is in paper/ and offerings/, write scripts in code/, "
          "and skip the steps that need the web.\n")


def station_orders(station: str, local: bool = False) -> str:
    return (_LOCAL if local else "") + STATION_ORDERS[station]


def focus_checks(focus: str = "", design: str = "", estimator: str = "") -> dict[str, str]:
    """An explicit focus overrides inference. Return the selected guides in order."""
    if focus.strip():
        keys = [k for k in re.split(r"[,\s，]+", focus.strip().lower()) if k in GUIDES]
    else:
        text = (design + " " + estimator)[:1000]
        keys = [s.strip().lower() for s in (design, estimator) if s.strip().lower() in GUIDES]
        keys.extend(k for k, pattern in _PATTERNS.items() if re.search(pattern, text))
    return {k: GUIDES[k] for k in dict.fromkeys(keys)}


_TOPICS = {
    "selection": r"cross[- ]country|\b\d+ countries|panel of countries|跨国|个国家|国别|挑选",
    "no_data": r"no (?:raw |micro)?data|without (?:a )?(?:replication (?:package|dataset)|microdata)|无(?:复现|原始)?数据|没有(?:复现|原始)?数据|仅有原文",
    "noise": r"\bjitter(?:ing)?\b|(?:added|additive|injected|artificial) noise|record swapping|噪[声音]|加噪|扰动|数据脱敏",
    "figures": r"\b(?:fig(?:ure)?s?\.?\s*\d|plots?\b|panels?\b|image (?:reuse|manipulation))|读图|图表|图像|图片|图形|图示|图\s*\d|抄图",
}


def target_checks(checks: dict[str, str], availability: str, *topics: str) -> dict[str, str]:
    """Use the user question and targeted claim, without scanning unrelated paper text."""
    text = " ".join((availability, *topics))
    selected = {key: GUIDES[key] for key, pattern in _TOPICS.items() if re.search(pattern, text, re.I)}
    if re.search(r"unavailable|not (?:available|provided|supplied)|未提供|不可得|无法获取|没有|缺失", availability, re.I):
        selected["no_data"] = GUIDES["no_data"]
    return {**selected, **checks}
