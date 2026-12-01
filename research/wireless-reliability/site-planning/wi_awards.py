"""Summarize pure fixed-wireless projects in a local Wisconsin PSC BEAD award workbook."""

import argparse
import hashlib
import json
import posixpath
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

HEADERS = {
    "Awarded Entities",
    "Project Name",
    "Project ID",
    "Overlapping Tribal Lands",
    "Technology",
    "Location Count",
    "BEAD Award",
    "Subgrantee Match",
}
MEASURES = {
    "Location Count": "planned_locations",
    "BEAD Award": "bead_award_usd",
    "Subgrantee Match": "committed_match_usd",
}
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def sheet_rows(archive, name):
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    sheet = workbook.find(f".//{{*}}sheet[@name='{name}']")
    if sheet is None:
        raise ValueError(f"Workbook has no {name!r} worksheet")
    relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    relation = relationships.find(f"{{*}}Relationship[@Id='{sheet.get(REL_ID)}']")
    if relation is None:
        raise ValueError(f"Workbook has no file reference for {name!r}")
    target = relation.attrib["Target"]
    sheet_path = posixpath.normpath(posixpath.join("xl", target)).lstrip("/")
    strings = []
    if "xl/sharedStrings.xml" in archive.namelist():
        table = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        strings = ["".join(s.itertext()) for s in table]

    for row in ET.fromstring(archive.read(sheet_path)).findall(".//{*}sheetData/{*}row"):
        cells = {}
        for cell in row.findall("{*}c"):
            key = cell.attrib["r"].rstrip("0123456789")
            value = cell.findtext("{*}v", "")
            if cell.get("t") == "s":
                value = strings[int(value)]
            elif cell.get("t") == "inlineStr":
                value = "".join(cell.find("{*}is").itertext())
            if value.strip():
                cells[key] = value.strip()
        if cells:
            yield cells


def project_rows(archive):
    rows = sheet_rows(archive, "projects")
    headers = next(rows, {})
    if len(headers) != len(HEADERS) or set(headers.values()) != HEADERS:
        raise ValueError(f"Unexpected projects headers: {list(headers.values())}")
    for cells in rows:
        yield {headers[key]: value for key, value in cells.items()}


def number(row, field):
    value = row.get(field, "")
    if not value.isascii() or not value.isdecimal():
        raise ValueError(f"Expected nonnegative integer {field!r} for {row.get('Project ID')!r}")
    return int(value)


def recipient_totals(archive):
    rows = sheet_rows(archive, "Recipients")
    groups, headers = next(rows, {}), next(rows, {})
    expected = [
        "Awarded Projects",
        "Awarded BEAD Funds",
        "Committed Match Funds",
        "Homes and Businesses (BSLs)",
        "CAIs",
    ]
    if (
        groups.get("M") != "Fixed Wireless (Licensed and Unlicensed)"
        or [headers.get(c) for c in "MNOPQ"] != expected
        or headers.get("A") != "Awarded Entities"
    ):
        raise ValueError("Unexpected Recipients fixed-wireless summary columns")
    totals = [row for row in rows if row.get("A") == "Total"]
    if len(totals) != 1:
        raise ValueError("Expected one total row in the Recipients worksheet")
    row = totals[0]
    return {
        "projects": number(row, "M"),
        "planned_locations": number(row, "P") + number(row, "Q"),
        "bead_award_usd": number(row, "N"),
        "committed_match_usd": number(row, "O"),
    }


def summarize(archive):
    projects = []
    seen_ids = set()
    all_totals = dict.fromkeys(MEASURES, 0)
    control = None
    for row in project_rows(archive):
        if control is not None:
            raise ValueError("Unexpected nonempty row after the projects total")
        if row.get("Awarded Entities") == "Total":
            control = row
            continue
        project_id = row.get("Project ID")
        if not project_id or project_id in seen_ids:
            raise ValueError(f"Missing or duplicate project ID: {project_id!r}")
        seen_ids.add(project_id)
        amounts = {field: number(row, field) for field in MEASURES}
        for field, amount in amounts.items():
            all_totals[field] += amount
        if row["Technology"] == "Fixed Wireless":
            if not amounts["Location Count"]:
                raise ValueError(f"Missing planned locations for {project_id}")
            projects.append(
                {
                    "project_id": project_id,
                    "name": row["Project Name"],
                    "awardee": row["Awarded Entities"],
                    **{key: amounts[field] for field, key in MEASURES.items()},
                }
            )
    if control is None or number(control, "Project ID") != len(seen_ids):
        raise ValueError("Project count does not match the worksheet total")
    if any(number(control, field) != amount for field, amount in all_totals.items()):
        raise ValueError("Locations, awards or match do not reconcile to the worksheet total")
    if not projects:
        raise ValueError("No projects with technology 'Fixed Wireless'")
    totals = {
        "projects": len(projects),
        **{key: sum(row[key] for row in projects) for key in MEASURES.values()},
    }
    published = recipient_totals(archive)
    return {
        "stage": "award",
        "technology": "Fixed Wireless",
        "totals": totals,
        "totals_source": "projects",
        "recipients_sheet_check": {
            "matches": totals == published,
            "published": published,
            "projects_minus_recipients": {key: totals[key] - published[key] for key in totals},
        },
        "actual_expenditure_usd": None,
        "actual_locations_connected": None,
        "projects": projects,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    args = parser.parse_args()
    try:
        with args.workbook.open("rb") as source:
            digest = hashlib.sha256(source.read()).hexdigest()
            with ZipFile(source) as archive:
                result = summarize(archive)
    except (OSError, BadZipFile, ET.ParseError, ValueError, KeyError, IndexError) as error:
        parser.exit(1, f"Cannot summarize Wisconsin award workbook: {error}\n")
    print(json.dumps({"source_sha256": digest, **result}, indent=2))
