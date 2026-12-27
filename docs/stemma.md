# From a name to a folder of papers

Give Econoclast a scholar and where they work, or an institution alone. It draws the academic family tree first, then
downloads the papers one by one.

```bash
econoclast stemma "Full Name" --at "University" --since 2015
econoclast stemma --at "Department of Economics, Some University" --since 2020 --limit 100
```

In the app, choose **A scholar** or **An institution** instead of **One paper**. In your own Claude Code or Codex session,
ask for it; the agent starts with `open_stemma`.

## What happens

1. **The tree.** The agent reads faculty pages, CVs, RePEc and thesis catalogues, and settles who is who. A scholar gets
   advisors above and doctoral students below, each link with its source. An institution gets its roster by department, with the
   links between people who taught each other. OpenAlex and Semantic Scholar supply the publication lists; the agent takes
   out a namesake's papers and adds what the CV has and the databases miss.
2. **The papers.** A program fetches them, newest first, one at a time, with a pause between requests to the same site.
   Working paper, preprint and published version count as one paper. The title page of every file is compared with the
   title it should have.
3. **The stragglers.** The agent looks for the papers that would not come: an author's own page, a working paper series,
   an earlier title. Turn this off with `--no-chase`.

Everything lands in `~/.econoclast/stemmata/<id>/`:

| File | What it is |
|---|---|
| `index.html` | the family tree and every paper with its state, to open in a browser |
| `papers/` | the PDFs, named by year, author and title |
| `papers.csv` | the downloaded papers with their replication data, ready for `econoclast batch papers.csv` |
| `stemma.json` | the same, for programs |

## Big lists

An institution can mean thousands of papers. Start with `--since` and `--limit`, or look before you download:

```bash
econoclast stemma --at "Some University" --tree-only
econoclast stemma --resume STEMMA_ID
```

You can stop at any point; resuming goes on with the next paper. Take a finished tree up again with `--resume` and
everything still missing is tried once more. That is worth doing from a campus network, which opens journals a home
connection cannot. You can also drop PDFs you already have into `papers/`; they are matched to the tree by their title
pages.

Only copies your connection may open are downloaded. Econoclast solves no CAPTCHAs and uses no pirate libraries, so
expect gaps, mostly among recent journal articles. `index.html` says for each one what the sites answered.

## Then hunt

**Hunt them all** in the app passes the folder to the batch queue. In the terminal, screen first, which costs no tokens, and
then spend them on the papers that look odd:

```bash
econoclast batch ~/.econoclast/stemmata/STEMMA_ID/papers.csv --screen
```

A tree is a reading list. Being on it says nothing about anybody's work.

## Settings

In `~/.econoclast/config.yaml`:

| Key | Meaning |
|---|---|
| `openalex_key` | your own OpenAlex key. Without one, the free daily allowance covers several departments a day |
| `stemma_effort` | Codex's reasoning effort for the tree, `medium` by default |

Names and institutions are sent to OpenAlex, Semantic Scholar and the pages the agent reads.
