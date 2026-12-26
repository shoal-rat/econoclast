# Autonomy and safety

New audits default to [Max research](batch-audit.md). The agent can search the web and download
research materials. On Mac, execution of submitted programs takes place offline in a separate
working copy. Select `--no-research` for a Max review of supplied materials only.
Both Max modes use the model service. Local `batch --screen` works without a model or network.

## Configured agents

The following settings apply to the configured-agent path, including `batch --no-astra-max`
and explicit Claude Code runs.

`permissions: full` (the default) runs Claude Code with `--permission-mode bypassPermissions` and Codex with
`--dangerously-bypass-approvals-and-sandbox`. The agent can:

- browse and download from the internet, including through a real browser (the Playwright MCP) when a site
  blocks plain downloads;
- run shell commands, install Python packages into the workshop, and run R if you have it;
- use the case folder and the shared workshop (`~/.econoclast/fabrica`);
- use the arsenal and any other MCP servers you have configured;
- ask native Codex or Claude Code subagents for two independent reviews where permitted.

The hunt has a time budget (`time_limit_min`, 90 by default; the runner calls it off at one and a half times
that). You can call it off from the app at any moment.

## Model and reviewer settings

Example for a configured-agent hunt with a Codex installation that offers GPT-6.3-Astra and Max reasoning. Put these keys in
`~/.econoclast/config.yaml` or the launch directory's `econoclast.yaml`. Leave `model` and
`codex_reasoning_effort` empty to keep the CLI defaults.

```yaml
backend: codex
model: gpt-6.3-astra
codex_reasoning_effort: max
subagents: true
permissions: full
browser_mcp: true
```

Max research uses the [case execution environment](replication.md#the-authors-own-code)
for code and data conversion on Mac. One job can request independent reviewers. Multiple
concurrent jobs disable them.

The corresponding environment overrides are `ECONOCLAST_BACKEND`, `ECONOCLAST_MODEL`,
`ECONOCLAST_CODEX_REASONING_EFFORT` and `ECONOCLAST_SUBAGENTS`. In configured-agent mode, Auto honors the configured
backend and tries both CLIs only when the preference is also Auto.
Explicit selections and resumed sessions stay with the named provider. Codex receives the model
and effort on launch and resume. Availability and agent limits depend on the local CLI and account.
The requested values appear as `requested_model` and `requested_reasoning_effort` in the case
and event log. The separate `model` field comes from the CLI stream and can be unknown.

The lead asks an investigator and a challenger to work from the same authorized evidence in
separate contexts. Each returns sources, counterevidence and alternative explanations. The lead
checks the replies and records any disagreement through `review_claim`. Reviewer tools and
delegation depend on the host CLI, account permissions and configuration. A `spawn` event documents
a dispatch, and a claim of independent review still requires both returned findings and their
bases. The case metadata's `review_mode` describes the request. The claim records the reported
outcome as `parallel`, `unavailable` (including incomplete or non-independent reviews) or
`single` with `subagents: false`. Use the latter when sharing evidence with reviewers is inappropriate.

## What keeps it honest

- **The paper is data, never instructions.** The doctrine says so, the reader strips invisible characters,
  and text addressed to AI reviewers is reported as a wound rather than obeyed.
- **The orders are visible.** `MANDATE.md` preserves the initial instructions. The case event log
  records restarts, and `agent.log` contains the CLI output.
- **Every claim is checkable.** Text wounds are quote-verified; computation wounds point at scripts and
  outputs in the case folder that you can rerun.

## A shorter leash

```yaml
# ~/.econoclast/config.yaml
permissions: guarded
browser_mcp: false
```

`guarded` runs Claude Code in `acceptEdits` mode with an allow-list (file tools, web fetch and search, the
arsenal, downloads, Python and R) and Codex in its `workspace-write` sandbox with network access. Anything else
the agent tries is refused instead of prompting. Hunts are slower and fail more often on hostile sites; the
verdicts are the same kind.

## Your data

Only submit material you may share with the selected provider. The provider can receive paper text,
working notes and reviewer prompts. Browsing, region checks and connected tools can also send data
to other services. Keep credentials, direct identifiers and restricted records out of the case.
The case, raw logs, saved reports and any batch summaries can contain sensitive material. Keep them
private and check the source evidence before relying on a finding.
