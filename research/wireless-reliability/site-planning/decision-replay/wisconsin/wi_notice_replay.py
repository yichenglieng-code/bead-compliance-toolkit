"""Compare timestamped public notices with subsequent named Wisconsin BEAD decisions."""

import argparse
import csv
import hashlib
import json
import subprocess
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_json(name):
    return json.loads((HERE / name).read_text())


def available(sources, key, cutoff, include_meeting):
    source = sources[key]
    if source["kind"] != "input":
        raise ValueError(f"Outcome or context cannot supply an alert: {key}")
    return source["public_on"] <= cutoff and (
        source.get("channel") != "in_person" or include_meeting
    )


def alerts(roster, notices, sources, cutoff, include_meeting):
    if sources["roster"]["public_on"] > cutoff:
        raise ValueError("Project roster had not been published by cutoff")
    notice = notices["hilbert_project_risk"]
    has_notice = available(sources, notice["source"], cutoff, False)
    named = set(notice["projects"]) if has_notice else set()
    if not named <= roster:
        raise ValueError("Notice refers to an unknown roster ID")
    review = any(
        available(sources, key, cutoff, include_meeting)
        for key in notices["hilbert_operator_reviews"]
    )
    return {"psc_named_bond_notice": named, "county_operator_review": roster if review else set()}


def days(sources, earlier, later):
    return (
        date.fromisoformat(sources[later]["public_on"])
        - date.fromisoformat(sources[earlier]["public_on"])
    ).days


def report():
    sources, notices = load_json("sources.json"), load_json("notices.json")
    with (HERE / "hilbert_projects.csv").open(newline="") as f:
        projects = list(csv.DictReader(f))
    roster = {p["project_id"] for p in projects}
    if len(projects) != len(roster):
        raise ValueError("Duplicate roster project")
    snapshots = [
        ("2026-09-16", True),
        ("2026-09-17", False),
        ("2026-09-17", True),
        ("2026-10-02", False),
        ("2026-10-12", False),
    ]
    predictions = [
        (cutoff, meeting, alerts(roster, notices, sources, cutoff, meeting))
        for cutoff, meeting in snapshots
    ]
    labels = load_json("outcomes.json")
    decisions = labels["hilbert_named_by_letter"]
    scores = []
    for cutoff, meeting, rules in predictions:
        for outcome, ids in decisions.items():
            if sources[outcome]["public_on"] <= cutoff:
                raise ValueError("Outcome must be later than the snapshot")
            named = set(ids)
            if len(ids) != len(named) or not named <= roster:
                raise ValueError("Outcome IDs must be unique roster IDs")
            for rule, flagged in rules.items():
                scores.append(
                    {
                        "cutoff": cutoff,
                        "public_meeting_channel": meeting,
                        "rule": rule,
                        "outcome_source": outcome,
                        "flagged": len(flagged),
                        "flagged_and_named": len(flagged & named),
                        "flagged_but_not_named": len(flagged - named),
                        "named_but_unflagged": len(named - flagged),
                        "neither_flagged_nor_named": len(roster - flagged - named),
                    }
                )
    warning = notices["country_risk_source"]
    outcome = labels["country_rescission"]
    if not available(sources, warning, sources[warning]["public_on"], False):
        raise ValueError("Country risk source must be a contemporaneous public document")
    return {
        "country": {
            "first_documented_auditor_obstacle": sources[warning]["public_on"],
            "psc_received_same_filing": sources[warning]["public_on"],
            "rescission_date": sources[outcome]["public_on"],
            "calendar_days_before_rescission": days(sources, warning, outcome),
            "calendar_days_before_state_receipt": days(sources, warning, warning),
            "final_extension_days_before_rescission": days(sources, "582666", outcome),
        },
        "hilbert": {
            "fixed_wireless_roster_size": len(roster),
            "county_meeting_days_before_initial_termination": days(
                sources, "county_meeting", "616397"
            ),
            "county_meeting_days_before_psc_bond_warning": days(
                sources, "county_meeting", "614152"
            ),
            "county_packet_days_after_psc_bond_warning": days(sources, "614152", "county_archive"),
            "psc_bond_warning_days_before_initial_termination": days(sources, "614152", "616397"),
            "county_packet_days_before_initial_termination": days(
                sources, "county_archive", "616397"
            ),
            "days_from_initial_to_revised_termination": days(sources, "616397", "617220"),
            "fixed_wireless_scores": scores,
        },
        "proven_incremental_public_savings_usd": None,
        "proven_household_improvement": None,
    }


def check_sources():
    for key, source in load_json("sources.json").items():
        data = subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--max-time",
                "45",
                "--retry",
                "2",
                "-A",
                "Mozilla/5.0",
                source["source"],
            ]
        )
        if hashlib.sha256(data).hexdigest() != source["sha256"]:
            raise ValueError(f"Source bytes differ from the reviewed snapshot: {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-sources", action="store_true", help="download and hash sources")
    args = parser.parse_args()
    if args.check_sources:
        check_sources()
    print(json.dumps(report(), indent=2))
