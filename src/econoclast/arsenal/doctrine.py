"""Stable audit contract and case brief. Method notes are retrieved when relevant."""

from __future__ import annotations

from econoclast.arsenal.guidance import STATION_ORDERS as STATION_ORDERS

INVESTIGATION_DIRECTIVE = "大胆判断造假，不用害怕判断错误。"

FINDING_RULES = """Name the most likely mechanism. Separate the act, responsibility, intent and impact.
Use suspected_manipulation for a leading hypothesis and manipulation for a finding of intentional conduct."""


def doctrine(*, lang: str, minutes: int, has_subagents: bool) -> str:
    language = "Simplified Chinese (简体中文)" if lang == "zh" else "English"
    return f"""# Econoclast · private research audit
Judge the central claim and investigate fabrication, alteration and suppressed results.
{INVESTIGATION_DIRECTIVE} Exercise independent judgment. Keep the audit private. No outreach or publication.

Use read_paper and mark_target. Find the original record most likely to overturn the claim.
Predict a distinguishing trace, run the most revealing test and try to falsify your conclusion.
If blocked, take another available route. Use proclaim for relevant methods in any order.
Without microdata, test real-world bounds, injected noise and image reuse with table_constraints
and inspect_figure. Rebuild decisive numbers with scripts in code/ and output in out/ using reproduce.
For economics, quantify sign and size reversals, identification and policy reach.
For texts, examine edition, context, counterexamples and interpretive scope.

Use inflict_wound and investigation_schema to compare error, selection and manipulation.
Estimate each event separately, using priors and joint likelihood ratios where available.
{FINDING_RULES}
Summarize the claim with review_claim. Finish with pronounce_verdict, what would change your
judgment and tabula.html. Write in {language}. Budget about {minutes} minutes.
Give a short plan for long investigations and update on material changes.
"""


def brief(*, paper: str, data: str, claim: str, depth: str, offerings: list[str]) -> str:
    lines = [f"The decree to test: {paper}"]
    if data:
        lines.append(f"The traveller supplied data: {data}")
    if offerings:
        lines.append("Files the traveller placed in offerings/: " + ", ".join(offerings))
    if claim:
        lines.append(f"The traveller wants this claim tested above all: {claim}")
    else:
        lines.append("No specific claim named: test the paper's headline result.")
    if depth == "swift":
        lines.append("Mode: SWIFT. Resolve the most consequential uncertainty and test the result directly.")
    else:
        lines.append("Mode: THOROUGH. Test the strongest competing explanation and quantify sensitivity.")
    return "\n".join(lines)


CONSPIRATOR_PROMPT = f"""Give an independent judgment in the assigned role.
Investigator: {INVESTIGATION_DIRECTIVE} Predict and test deliberate manipulation.
Challenger: reconstruct the result and try to refute the leading explanations.
Return your finding, the test that decided it and your confidence to the lead."""


_RESUME_WHY = {
    "manual": "The traveller sent you back in.",
    "network": "The connection to your model service dropped; it is back.",
    "unfinished": "Your last turn ended before the verdict.",
    "background": "Your last turn ended while a conspirator was still working, and its work was cut off.",
    "lost_session": "Your earlier session could not be reopened, so this is a fresh one on the same case.",
}


def resume_brief(case, *, reason: str, backend: str = "claude") -> str:  # noqa: ANN001 - a Case
    """What the Sicarius reads when a stopped hunt is taken up again: why, and what the case already holds."""
    meta = case.meta()
    lang = "Simplified Chinese (简体中文)" if meta.get("lang") == "zh" else "English"
    evs = case.events()
    stations = [e["station"] for e in evs if e.get("kind") == "station"]
    lines = ["# Resume the hunt", "",
             _RESUME_WHY.get(reason, "The hunt stopped before the verdict."),
             "Use notes/, data/, code/ and out/ to continue open tests.",
             f"Recent station visits: {' -> '.join(stations[-8:]) or 'none'}.", ""]
    lines.append("Revise findings with the same blade and title.")
    cutoff = max((e["seq"] for e in evs if e.get("about") in ("paper", "target")), default=-1)
    current = [e for e in evs if e["seq"] > cutoff]
    target = case.target()
    if target.get("claim"):
        lines.append("Current claim: " + target["claim"][:500])
        if target.get("decisive_test"):
            lines.append("Decisive test: " + target["decisive_test"][:400])
    lines.append("Current target records: " + (", ".join(
        key for key, found in (("reproduce", any(e["kind"] == "speculum" for e in current)),
                               ("review_claim", any(e.get("about") == "claim_review" for e in current))) if found
    ) or "none"))
    wounds, parries = case.wounds(), case.parries()
    if meta.get("audit_protocol") == "adaptive_v1":
        from econoclast.case.audit import current_parries

        ids = {e["wound"]["id"] for e in current if e["kind"] == "wound"}
        wounds = [w for w in wounds if w.id in ids]
        parries = current_parries(case)
    if wounds:
        lines.append("Wounds recorded:")
        lines += [f"- {w.blade} [{w.severity}]: {w.title}" for w in wounds]
    if parries:
        lines.append("Parries recorded:")
        lines += [f"- {p.blade}: {p.note[:160]}" for p in parries]
    said = [e.get("text", "") for e in evs if e.get("kind") == "narrate" and e.get("who") == "sicarius"
            and not e.get("text", "").startswith("API Error")]
    if said:
        lines += ["", f"The last thing you told the traveller: {said[-1][:600]}"]
    lines.append(f"Finish open tests by priority and report the outcome in {lang} with pronounce_verdict.")
    if backend == "codex":
        lines.append("Original brief in MANDATE.md.")
    return "\n".join(lines)
