"""Reconcile an award workbook to the Wisconsin PSC's dated termination letter and reports."""

import argparse
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile

from wi_awards import summarize

DOCUMENT_URL = "https://apps.psc.wi.gov/ERF/ERFview/viewdoc.aspx?docid="
WORKBOOK_HASH = "021e66f05e69921209975a9bc0b0446b8a8393d721e414f994eec9cf209f3c55"
DOCUMENT_HASHES = {
    "617220": "28485f8f19b00efd34d8e26d93a54efd113bfb6264c530b0401880b5cdd6a446",
    "615242": "a55ae415dc69aea92bba25414c710f313c6e4244e77e2b3ca7e59c068c38b740",
    "615244": "9ee1338c60d33f6f86dee139a4d6091c5f0b16c2531ba665cb77c13abbe7a882",
    "615245": "8d0eb1cff62a737c869800dc7f96f01ad5c2aff6d9883b5f7be26e118f0eee96",
    "615249": "90fbee8e7b8ef5510d4d2acbbe01a714fb56014d4673ef18ddb74c19283a8ad8",
    "615252": "7f25b688a2650d2f9d3e707276cbe8e39872855a10048b966f497549a3b944e2",
    "615253": "ac3754256b606962d0fd7b1181566bd55c53379fb3db7b5bc8350a3d6b6495a9",
}


def letter_rows(text):
    text = " ".join(text.split())
    if "hereby terminates the BEAD Grant Agreements in Table 1" not in text or (
        "No funds have been disbursed." not in text
    ):
        raise ValueError("Cannot verify termination scope and disbursement statement")
    table = text.split("Project Name NTIA Project ID Grant Award Amount ", 1)[1]
    table = table.split(" The BEAD Notice of Funding Opportunity", 1)[0]
    pattern = re.compile(r"(Bug Tussel [A-Za-z ]+?) (CM61-BEAD-WI-41[FW]\d{3}) \$([\d,]+)")
    result = []
    for line in re.split(r" (?=Bug Tussel )", table):
        match = pattern.fullmatch(line)
        if not match:
            raise ValueError("Unrecognized project row in termination letter")
        name, printed_id, amount = match.groups()
        if name.endswith("Fixed Wireless"):
            result.append((name, printed_id, int(amount.replace(",", ""))))
    return result


def report_data(text):
    header = next(line for line in text.splitlines() if " | " in line).split(" | ")
    if (
        len(header) != 4
        or header[1] != "Hilbert Communications LLC"
        or (header[3] != "07/01/2026 - 09/30/2026")
    ):
        raise ValueError("Unexpected quarterly report heading")
    normalized = " ".join(text.split())
    amount_pattern = (
        r"What is the amount of BEAD (award|match) funds expended toward the project "
        r"as of the reporting period end date\? This answer should be cumulative since "
        r"the inception of the project\.\s*\$?([\d,]+(?:\.\d{1,2})?)(?=\s)"
    )
    amounts = re.findall(amount_pattern, normalized)
    if sorted(amounts) != [("award", "0"), ("match", "0")]:
        raise ValueError("Unexpected or incomplete Q3 expenditure statements in pinned reports")
    return {"name": header[2], "recipient_award_spend_usd": 0, "recipient_match_spend_usd": 0}


def join_contracts(projects, terminations, reports):
    rows = []
    used_reports = set()
    used_projects = set()
    for name, printed_id, amount in terminations:
        matches = [p for p in projects if p["name"] == name and p["bead_award_usd"] == amount]
        if len(matches) != 1 or matches[0]["project_id"] in used_projects:
            raise ValueError(f"Missing, ambiguous or repeated name and amount: {name}")
        award = matches[0]
        used_projects.add(award["project_id"])
        # The source form for Ashland spells the county 'Ashlad'. Allow this single alias.
        report_ids = [
            doc_id
            for doc_id, r in reports.items()
            if r["name"].replace("Ashlad Iron", "Ashland Iron") == name
        ]
        if len(report_ids) != 1 or report_ids[0] in used_reports:
            raise ValueError(f"Missing, ambiguous or repeated progress report: {name}")
        doc_id = report_ids[0]
        used_reports.add(doc_id)
        rows.append(
            {
                "project": name,
                "award_workbook_id": award["project_id"],
                "termination_letter_id": printed_id,
                "id_matches": printed_id == award["project_id"],
                "planned_locations_in_june": award["planned_locations"],
                "original_award_usd": amount,
                "q3_report_psc_id": doc_id,
                "recipient_award_spend_through_september_usd": reports[doc_id][
                    "recipient_award_spend_usd"
                ],
                "recipient_match_spend_through_september_usd": reports[doc_id][
                    "recipient_match_spend_usd"
                ],
            }
        )
    if used_reports != set(reports) or not rows:
        raise ValueError("Quarterly reports and termination rows do not fully reconcile")
    return {
        "letter_date": "2026-11-03",
        "scope": "fixed-wireless agreements listed in Wisconsin PSC document 617220",
        "agreement_count": len(rows),
        "id_conflicts": sum(not r["id_matches"] for r in rows),
        "june_planned_locations": sum(r["planned_locations_in_june"] for r in rows),
        "original_award_usd": sum(r["original_award_usd"] for r in rows),
        "public_disbursed_by_letter_date_usd": 0,
        "verified_new_households": None,
        "savings_attributable_to_platform_usd": None,
        "projects": rows,
        "award_workbook_sha256": WORKBOOK_HASH,
        "document_sha256_by_psc_id": DOCUMENT_HASHES,
    }


def pdf_text(cache, doc_id, fetch):
    from pypdf import PdfReader

    path = cache / f"{doc_id}.pdf"
    if not path.exists() and fetch:
        contents = subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--max-time",
                "30",
                "--retry",
                "2",
                "-A",
                "Mozilla/5.0",
                DOCUMENT_URL + doc_id,
            ]
        )
    else:
        contents = path.read_bytes()
    if hashlib.sha256(contents).hexdigest() != DOCUMENT_HASHES[doc_id]:
        raise ValueError(f"Source hash changed for PSC document {doc_id}")
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents)
    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(contents)).pages)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workbook", type=Path)
    cli.add_argument("pdf_cache", type=Path)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    workbook = args.workbook.read_bytes()
    if hashlib.sha256(workbook).hexdigest() != WORKBOOK_HASH:
        cli.error("Expected Wisconsin's June 17, 2026 award summary")
    with ZipFile(io.BytesIO(workbook)) as archive:
        awards = summarize(archive)["projects"]
    text = {d: pdf_text(args.pdf_cache, d, args.fetch) for d in DOCUMENT_HASHES}
    terminations = letter_rows(text.pop("617220"))
    reports = {doc_id: report_data(page) for doc_id, page in text.items()}
    print(json.dumps(join_contracts(awards, terminations, reports), indent=2))


if __name__ == "__main__":
    main()
