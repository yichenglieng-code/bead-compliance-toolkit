"""Transfer two fixed award review orders to the Wisconsin PSC June 2026 project roster."""

import argparse
import hashlib
import io
import json
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile

from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wi_awards import number, project_rows  # noqa: E402
from wi_contracts import DOCUMENT_HASHES, WORKBOOK_HASH  # noqa: E402

LETTERS = {
    "2026-10-27": ("616397", "94e9ffcba0aa024b22edc6c68ce45377e0c2be123e2f97faadbfd31d8eca39a6"),
    "2026-11-03": ("617220", DOCUMENT_HASHES["617220"]),
}


def verified_file(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Source hash mismatch: {path}")
    return io.BytesIO(data)


def projects(workbook):
    with ZipFile(verified_file(workbook, WORKBOOK_HASH)) as archive:
        raw = list(project_rows(archive))
    control, rows = raw[-1], []
    if control["Awarded Entities"] != "Total" or number(control, "Project ID") != len(raw) - 1:
        raise ValueError("Workbook project count does not reconcile")
    for r in raw[:-1]:
        rows.append(
            {
                "id": r["Project ID"],
                "name": r["Project Name"],
                "recipient": r["Awarded Entities"],
                "technology": r["Technology"],
                "locations": number(r, "Location Count"),
                "award": number(r, "BEAD Award"),
            }
        )
    if len({r["id"] for r in rows}) != len(rows) or any(not r["locations"] for r in rows):
        raise ValueError("Each June project needs a unique ID and positive planned location count")
    if sum(r["award"] for r in rows) != number(control, "BEAD Award") or (
        sum(r["locations"] for r in rows) != number(control, "Location Count")
    ):
        raise ValueError("Workbook award and location totals do not reconcile")
    return rows


def letter_table(source):
    contents = " ".join(" ".join(page.extract_text() for page in PdfReader(source).pages).split())
    if not all(
        part in contents
        for part in (
            "Hilbert Communications LLC DBA Bug Tussel",
            "hereby terminates the BEAD Grant Agreements in Table 1",
        )
    ):
        raise ValueError("PSC letter lacks the expected grantee or termination decision")
    table = contents.split("Project Name NTIA Project ID Grant Award Amount ", 1)[1]
    table = table.split(" The BEAD Notice of Funding Opportunity", 1)[0]
    rows = []
    for item in re.split(r" (?=Bug Tussel )", table):
        row = re.fullmatch(r"(Bug Tussel [A-Za-z ]+?) (CM61-BEAD-WI-41[FW]\d{3}) \$([\d,]+)", item)
        if not row:
            raise ValueError(f"Unparsed decision table entry: {item}")
        name, printed_id, amount = row.groups()
        rows.append((name, printed_id, int(amount.replace(",", ""))))
    return rows


def joined_outcomes(rows, terms):
    joined = {}
    for name, printed_id, award in terms:
        hits = [
            r["id"]
            for r in rows
            if (r["name"], r["award"], r["recipient"])
            == (name, award, "Hilbert Communications LLC")
        ]
        if len(hits) != 1 or hits[0] in joined:
            raise ValueError(f"Expected one-to-one June project name/recipient/amount: {name}")
        joined[hits[0]] = printed_id
    return joined


def ranked_queues(rows):
    budget = len(rows) // 10
    orders = {
        "low_award_per_location": lambda r: (Fraction(r["award"], r["locations"]), r["id"]),
        "highest_award": lambda r: (-r["award"], r["id"]),
    }
    return {name: [r["id"] for r in sorted(rows, key=key)[:budget]] for name, key in orders.items()}


def run(workbook, pdf_dir):
    roster = projects(workbook)
    groups = {
        "all": roster,
        "fixed_wireless": [r for r in roster if r["technology"] == "Fixed Wireless"],
    }
    queues = {name: ranked_queues(rows) for name, rows in groups.items()}
    output = {
        "features": {"workbook_date": "2026-06-17", "workbook_sha256": WORKBOOK_HASH},
        "projects_by_technology": dict(sorted(Counter(r["technology"] for r in roster).items())),
        "cohorts": {},
        "source_letters": {},
    }
    for name, rows in groups.items():
        selected = set().union(*queues[name].values())
        output["cohorts"][name] = {
            "total_projects": len(rows),
            "review_budget": len(rows) // 10,
            "queues": queues[name],
            "selected_projects": [r for r in rows if r["id"] in selected],
            "scores_by_letter_date": {},
        }
    for date, (doc, expected) in LETTERS.items():
        terms = letter_table(verified_file(pdf_dir / f"{doc}.pdf", expected))
        joined = joined_outcomes(roster, terms)
        output["source_letters"][date] = {
            "document": doc,
            "sha256": expected,
            "named_recipients": sorted({r["recipient"] for r in roster if r["id"] in joined}),
            "id_disagreements": {k: v for k, v in joined.items() if k != v},
        }
        for name, rows in groups.items():
            named = {r["id"] for r in rows if r["id"] in joined}
            output["cohorts"][name]["scores_by_letter_date"][date] = {
                "projects_named": len(named),
                "projects_without_known_outcome_in_letter": len(rows) - len(named),
                "named_in_queue": {
                    k: [i for i in ids if i in named] for k, ids in queues[name].items()
                },
            }
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workbook", type=Path)
    cli.add_argument("pdf_directory", type=Path)
    args = cli.parse_args()
    print(json.dumps(run(args.workbook, args.pdf_directory), indent=2))
