"""Run all fixed studies from verified public data and reproduce the evidence tables."""

import argparse
import csv
import json
from pathlib import Path

import field
import history
import numpy as np
import release
import replay
import topology
from sources import ROOT, digest, fetch_all


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output
    if out.resolve() == (ROOT / "results").resolve():
        parser.error("Choose a new output directory to compare with the archived results")
    out.mkdir(parents=True, exist_ok=True)
    fetch_all(args.cache)
    release.freeze(args.cache, out)
    archive = json.loads((ROOT / "audit" / "first_release_lock.json").read_text())
    assert digest(ROOT / "audit" / "release_v1.py.txt") == archive["implementation_sha256"]
    # Floating point libraries can vary by platform; compare pre-score forecasts to the original.
    with (
        (out / "release_forecasts.csv").open() as candidate,
        (ROOT / "results" / "release_forecasts.csv").open() as original,
    ):
        a, b = csv.DictReader(candidate), csv.DictReader(original)
        assert a.fieldnames == b.fieldnames
        for current, first in zip(a, b, strict=True):
            assert current.pop("version") == first.pop("version")
            np.testing.assert_allclose(
                list(map(float, current.values())),
                list(map(float, first.values())),
                rtol=1e-6,
                atol=1e-8,
            )
    release.score(args.cache, out)
    samples = list(topology.windows(args.cache))
    topology.score(samples, out)
    field.run(args.cache, out)
    replay.run(samples, out)
    history.run(samples, out)
    print(f"Completed all comparisons in {out}")


if __name__ == "__main__":
    main()
