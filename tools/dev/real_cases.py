#!/usr/bin/env python3
"""The README's table: Econoclast's screens on papers that were later retracted or disowned, and on honest reruns.

  .venv/bin/python tools/dev/real_cases.py [folder]        # about a minute, after the downloads

No agent, no news, no paper text: a screen sees one spreadsheet, or the cells of one printed table. The files on OSF
are downloaded into the folder (default: ./real-cases). The two deadline studies come from Data Colada's ResearchBox,
https://researchbox.org/7135 (CC BY 4.0). Download that box in a browser and unpack it into the folder.

What is known about each case, and who established it, is in docs/real-cases.md.
"""
from __future__ import annotations

import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import httpx

from econoclast.tesserae import ledger
from econoclast.viae import forensics, tampering
from econoclast.viae.io import load_table

# name: (OSF file or file name in the ResearchBox, treatment, outcome, id columns)
CAUGHT = {
    "Signing at the top, insurance customers": ("wph5v", "driving.xls", "OMR Version", "Diff All", ["Policy # (masked)"]),
    "Signing at the top, lab study 1": ("2ehzt", "tax-study-1.xlsx", "Cond", "SumDeduction", ["P#"]),
    "Deadlines, study 1 (grades)": ("", "2. Colada 139 - Data - Gradesheet.xls", "Rational?", "Overall Grade", []),
    "Deadlines, study 2 (proofreading)": ("", "1. Colada 138 - Data - Original study.xls", "Condition",
                                          "Errors found in 1 Errors Found", ["ID"]),
}
HONEST = {
    "Signing at the top, rerun, studies 1 to 5": ("5rk4u", "honest-studies1-5.csv", "", "", []),
    "Signing at the top, rerun, study 6": ("x95c4", "honest-study6.csv", "", "", []),
    "Deadlines, rerun, first file": ("", "1. Colada 138 - Data - Replication raw data 1.dta", "", "", []),
    "Deadlines, rerun, second file": ("", "1. Colada 138 - Data - Replication raw data 2.dta", "", "", []),
}

# Giorcelli (2019), American Economic Review 109(1), Table 1: mean, SD, minimum, maximum of 6,065 firms
FIRMS = """Plants per firm|1.33|1.58|1|5
Employees per firm|47.67|56.39|15|250
Current assets|1,632.59|2,355.67|356.72|9,432.76
Annual sales|1,015.63|1,956.78|193.46|7,487.91
Value added|491.55|773.45|60.93|3,945.09
Age|12.41|7.44|4|43
Productivity|2.48|0.51|1.98|3.71"""
# the same paper, Table 2: mean and SD in the treatment and the comparison provinces, for three kinds of applicant
PROVINCES = """Plants per firm|1.17|1.21|1.28|1.25|1.32|1.29|1.50|1.31|1.56|1.45|1.66|1.55
Employees per firm|37.06|39.87|42.52|40.63|57.66|44.65|61.20|46.54|69.26|47.85|66.30|49.82
Productivity|2.63|0.47|2.70|0.45|2.55|0.61|2.58|0.59|2.67|0.88|2.74|0.93"""
SIZES = (146, 658, 233, 945, 386, 1226)
ARMS = ("management, treated", "management, comparison", "technology, treated", "technology, comparison",
        "combined, treated", "combined, comparison")
# Toner-Rodgers (2024), arXiv:2412.17866v1: Table A12 splits the 1,018 scientists of Table 1 by survey response
SCIENTISTS = """Age|42.87|46.12|45.78
Tenure at firm|8.33|10.58|7.12
Share with a doctorate|0.64|0.59|0.61
Patent filings, yearly|0.15|0.27|0.16
Product prototypes, yearly|0.27|0.32|0.20"""


def firms() -> list[dict]:
    """The summary rows of the AER paper: the whole sample, then each arm held against the whole sample's range."""
    rows = [dict(zip(("label", "mean", "sd", "min", "max"), line.split("|"), strict=True)) | {"n": 6065} for line in FIRMS.splitlines()]
    span = {r["label"]: (r["min"], r["max"]) for r in rows}
    for line in PROVINCES.splitlines():
        name, *cells = line.split("|")
        rows += [{"label": f"{name}, {arm}", "mean": cells[2 * k], "sd": cells[2 * k + 1], "min": span[name][0],
                  "max": span[name][1], "n": SIZES[k]} for k, arm in enumerate(ARMS)]
    return rows


def scientists() -> list[tuple[str, list[dict], dict]]:
    return [(name, [{"n": 447, "mean": a}, {"n": 571, "mean": b}], {"n": 1018, "mean": whole})
            for name, a, b, whole in (line.split("|") for line in SCIENTISTS.splitlines())]


def fetch(folder: Path, file: str, osf: str) -> str:
    """The path of a file in the folder, however deep the box was unpacked. Downloads what OSF serves."""
    folder.mkdir(parents=True, exist_ok=True)
    path = next(folder.rglob(file), None)
    if path is None and osf:
        path = folder / file
        for attempt in range(4):
            try:
                got = httpx.get(f"https://osf.io/download/{osf}/", follow_redirects=True, timeout=60)
                got.raise_for_status()
                path.write_bytes(got.content)
                break
            except httpx.HTTPError:
                time.sleep(2 * attempt + 1)
    return str(path) if path and path.exists() else ""


def screen(job: tuple[str, str, str, list[str]]) -> list[dict]:
    path, treatment, outcome, ids = job
    warnings.filterwarnings("ignore")
    data = load_table(path)
    if "studies1-5" in path:  # five experiments share one file
        parts = [part.dropna(axis=1, how="all").reset_index(drop=True) for _, part in data.groupby(data.columns[0])]
    else:
        parts = [data]
    flags = []
    for part in parts:
        flags += forensics.scan(part, treatment=treatment, covariates=[], id_cols=ids)["flags"]
        flags += tampering.scan(part, treatment=treatment, outcome=outcome, id_cols=ids, path=path)["flags"]
    return flags


def grades(path: str) -> str:
    """What the 13 rewritten grades did to the finding: students who set their own deadlines, spread out or not."""
    d = load_table(path)
    rule = 20 + (10 * d["Final Exam"] + 20 * d["Final Project"]) / 3 + (d["B-Points"] + d["WriteUps"]) / 5
    own = d["Cond"] == "Deadlines"

    def gap(grade) -> float:  # noqa: ANN001
        return grade[own & (d["Rational?"] == 1)].mean() - grade[own & (d["Rational?"] == 0)].mean()

    return (f"  Students who spread their deadlines out, against those who did not: {gap(d['Overall Grade']):+.1f} points as posted, "
            f"{gap(rule):+.1f} with the formula restored")


def show(name: str, flags: list[dict]) -> None:
    loud = [f for f in flags if f["hint"] == "high"]
    print(f"\n{name}: {len(loud)} serious, {len(flags) - len(loud)} minor")
    for f in loud:
        print(f"  - {f['test']}: {f.get('where', '')}{': ' if f.get('where') else ''}{f['issue']}")


def main() -> None:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "real-cases")
    print("== Printed tables only")
    show("Management and productivity (AER 2019, retracted 2026), Tables 1 and 2", ledger.summaries(firms()))
    show("AI and scientific discovery (2024, disowned by MIT in 2025), Table A12 against Table 1",
         [f | {"where": name} for name, groups, total in scientists() for f in ledger.pooling(groups, total)])
    for title, cases in (("Retracted: the file only", CAUGHT), ("Honest reruns of the same experiments", HONEST)):
        print(f"\n== {title}")
        jobs = {name: (fetch(folder, file, osf), *rest) for name, (osf, file, *rest) in cases.items()}
        here = {name: job for name, job in jobs.items() if job[0]}
        with ProcessPoolExecutor(4) as pool:
            for name, flags in zip(here, pool.map(screen, here.values()), strict=True):
                show(name, flags)
                if name.endswith("(grades)"):
                    print(grades(here[name][0]))
        for name in jobs.keys() - here.keys():
            print(f"\n{name}: no file. The top of this script says where to get it.")


if __name__ == "__main__":
    main()
