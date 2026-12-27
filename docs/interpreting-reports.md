# Reading a Tabula

## Is it faked?

The report opens with the Sicarius's ruling and how sure it is.

| Ruling | 中文 | Means |
|---|---|---|
| Fabricated | 造假 | data or results were made up |
| Manipulated | 篡改操纵 | real material was altered, hidden or bent on purpose |
| Suspicious | 疑似造假 | the traces point that way and a link is missing |
| Clean | 未见造假 | it looked where a forger would leave traces and found an honest explanation |

Under it stands a probability for each explanation, with the reason for it: **made up, tampered with, hidden or
hand-picked, taken from others, honest mistake**. They can be true together, so they need not add up to 100%. These are the agent's judgment after
weighing the whole case. They were not calibrated on a population of papers, so compare them with the evidence below them.

A slip and a lie leave different traces, and the report says which one it found: errors fall on both sides and can be
replayed (a shifted row, a bad merge), fakery points the same way every time and somebody took care to hide it.

A paper without public data gets the same treatment. The printed numbers still have to obey arithmetic, chance, official
statistics and what could have been collected.

Reports stay on your machine. Before you act on one, open the artifacts and rerun the decisive check yourself.

## The files

Every hunt ends with `tabula.pdf`, a report in academic form: abstract, the claim under test, methods, the probabilities
and why, findings with their evidence, re-estimated tables, what held up, limitations and references. It is the one to
pass on. `tabula.html` and `tabula.md` hold the same case for reading on screen, `tabula.json` for programs. A hunt that
stopped early gets a PDF too, and it says that no verdict was reached. `econoclast tabula CASE_ID` writes them again.

`out/marked_<name>.xlsx`, when there is one, is a copy of the authors' data with the evidence in colour. Its first sheet lists the
findings and jumps to the rows; further sheets lay the file's numbers beside the ones a formula or a random seed gives back.

## What it would have missed

When the screens find nothing in a dataset, the Limitations section may carry a table of planted forgeries. The agent forged copies
of that file in up to nine ways, in growing doses, and noted the fewest rows at which each forgery showed. "From 5 rows on" means a forgery
of that kind would have been seen. "No, not even 80 rows" means it could be there, and the last column says how far it could have moved the
headline. The limits belong to that file and to the built-in screens; the agent's own digging can find more.

A column that **a known random seed gives back** was made by a computer. That settles where the numbers come from, and the rest depends on
what the paper calls them: random assignment, lotteries, jitter, imputed and simulated data are drawn on purpose. The search covers NumPy,
Python, R and Stata with every seed up to 9,999 and some favourites beyond. It misses rarer seeds, Excel's own random numbers, and tables written row
by row with several kinds of draws in each row.

## Two separate judgements

**Fragility** (0-100, the Emperor's fate) answers: *how much of the headline survives?* Each wound weighs
severity times grounded confidence; the deepest counts in full and each further wound counts 30% less, and the
total saturates. The score follows how deep the worst wounds go, not how many blades were swung: one high wound
grazes, a few wound, and only several critical wounds fell the Emperor.

| Score | Verdict | Read it as |
|---|---|---|
| below 15 | Imperator stat · the Emperor stands | the headline survived what was thrown at it |
| 15-35 | Laesus · grazed | check the affected estimates and scope |
| 35-60 | Vulneratus · wounded | real weaknesses; it may not survive a hostile referee |
| 60-80 | Moribundus · mortally wounded | fragile to plausible alternative choices |
| 80+ | Cecidit · fallen | treat the claim as unsupported until the wounds are answered |

**The seal** (integrity) answers: *can the numbers and the presentation be taken at face value?* It covers
integrity blades and explicit conduct findings on other blades.

| Seal | Means |
|---|---|
| Sigillum integrum · intact | no integrity flag survived the agent's judgement |
| Sigillum dubium · questioned | something in the numbers or the presentation needs explaining |
| Sigillum fractum · broken | serious flags: numbers that cannot be true, data or versions bent toward the conclusion |

A paper can be fragile with an intact seal (honest but over-sold), or robust with a questioned seal (the
result holds, but something in the presentation needs explaining). A deep integrity wound also floors the
fragility score at 45, because a result you cannot trust cannot be "grazed". A deep wound that names fabrication,
alteration or copying floors it at 80.

## What a wound does and does not mean

- **Text wounds** carry a verbatim quote, checked mechanically against the paper. If the quote was not found,
  its weight is cut to a third. Read the quote: if it does not support the wound, discard it.
- **Computation wounds** point at the script and output that produced them, in the case folder. Rerun them.
- **Forum wounds** (Inversio, Theoria, Mundus) rest on the field brief: open `notes/field.md` and check the
  sources the agent relied on. They are arguments about the real world, and the right response to them is
  evidence about the real world.
- **Falsum** flags are statistical screens. GRIM fails on non-integer items; digit tests fail on rounded or
  coded data; bunching is a property of literatures. Reconstruct the disputed rows. Compare the specific predictions of deliberate
  manipulation, discretionary choices and processing errors.
- **Palimpsestus** compares versions. Papers change for good reasons; the question is whether a change that
  favours the headline was disclosed.
- **An impossible number can be a typo.** One is a slip. Several that all help the headline are a pattern: look at the
  direction, then at who had to touch the file.
- **"Not done yet"** in the evidence section lists what the hunt could not do, such as rerunning the headline. The ruling
  stands on what it did do.
