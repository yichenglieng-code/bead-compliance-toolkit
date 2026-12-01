"""Audit two Wisconsin BEAD award revisions against the original public workbooks."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

COUNTRY = "CM61-BEAD-WI-53W001"
BAYFIELD = "CM61-BEAD-WI-51W001"
DECEMBER_SHA = "7b9ee9bfecd5a88ed56e372167da2734281282bf4fd122f992949b5179f80b86"
JUNE_SHA = "381c9c4437629fb8c0d472aacb8aaf5afb1c1a8cbdc26d8220d19e07bf5afd0b"
# PSC REF 594514, Table 1: funding for the reassigned locations within each project.
REPLACEMENTS = {
    "CM61-BEAD-WI-14F018": (270, 1800594),
    "CM61-BEAD-WI-15F006": (550, 6874450),
    "CM61-BEAD-WI-27F005": (90, 546750),
    "CM61-BEAD-WI-55L002": (175, 262500),
}
SERVICE_FIELDS = (
    "technology",
    "download_speed_anticipated",
    "upload_speed_anticipated",
    "low_latency",
    "classification",
)


def records(archive, sheet, strings):
    headers = {}
    with archive.open(f"xl/worksheets/sheet{sheet}.xml") as source:
        for _, row in ET.iterparse(source, events=("end",)):
            if not row.tag.endswith("}row"):
                continue
            cells = {}
            for cell in row:
                value = cell.findtext("{*}v")
                if value is not None:
                    col = cell.attrib["r"].rstrip("0123456789")
                    cells[col] = strings[int(value)] if cell.get("t") == "s" else value
            row.clear()
            if not headers:
                headers = cells
            elif cells:
                yield {headers[col]: value for col, value in cells.items()}


def read(path, expected_sha, tracked=()):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha:
        raise ValueError(f"Expected the published Wisconsin snapshot with SHA-256 {expected_sha}")
    with ZipFile(path) as archive:
        table = ET.fromstring(archive.read("xl/sharedStrings.xml"))
        strings = ["".join(value.itertext()) for value in table]
        projects = {r["project_id"]: r for r in records(archive, 2, strings)}
        locations = {}
        for row in records(archive, 3, strings):
            project, location = row["project_id"], row["location_id"]
            if project in (COUNTRY, BAYFIELD) or location in tracked:
                if location in locations:
                    raise ValueError(f"Repeated location ID in the studied cohort: {location}")
                locations[location] = (project, tuple(row[key] for key in SERVICE_FIELDS))
        return projects, locations


def audit(december, june):
    old_projects, old = read(december, DECEMBER_SHA)
    new_projects, new = read(june, JUNE_SHA, old)
    if old.keys() != new.keys():
        raise ValueError("The original cohorts and revised location IDs differ")

    reassigned = Counter()
    bayfield_count = 0
    for location, (project, service) in old.items():
        replacement, terms = new[location]
        if project == COUNTRY:
            reassigned[replacement] += 1
        elif (replacement, terms) == (BAYFIELD, service):
            bayfield_count += 1
        else:
            raise ValueError("Bayfield project or location-level service commitments changed")
    if reassigned != {project: pair[0] for project, pair in REPLACEMENTS.items()}:
        raise ValueError("Country Wireless placements do not match the PSC decision")
    preserved = ("uei", "estimated_performance_start", "estimated_performance_end")
    if any(old_projects[BAYFIELD][k] != new_projects[BAYFIELD][k] for k in preserved):
        raise ValueError("Bayfield awardee or estimated project dates changed")
    original = int(old_projects[COUNTRY]["bead_support"])
    revised = sum(funds for _, funds in REPLACEMENTS.values())
    return {
        "stage": "published_award",
        "country_wireless": {
            "original_location_ids_matched": sum(reassigned.values()),
            "initial_conditional_award_usd": original,
            "replacement_awards_usd": revised,
            "award_increase_usd": revised - original,
            "replacement_projects": [
                {
                    "project_id": project,
                    "name": new_projects[project]["project_name"],
                    "reassigned_locations": reassigned[project],
                    "cohort_award_usd": amount,
                }
                for project, (_, amount) in REPLACEMENTS.items()
            ],
        },
        "bayfield_ashland_north": {
            "unchanged_location_ids_and_service_commitments": bayfield_count,
            "december_published_award_usd": int(old_projects[BAYFIELD]["bead_support"]),
            "june_published_award_usd": int(new_projects[BAYFIELD]["bead_support"]),
        },
        "attributable_platform_savings_usd": None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("december", type=Path)
    parser.add_argument("june", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.december, args.june), indent=2))
