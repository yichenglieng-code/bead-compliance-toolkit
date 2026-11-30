"""Download the fixed public inputs. A local cache can be reused."""

import hashlib
import itertools
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAN_REV = "32253c890fd05761c7fa205428c2571554f8bd6c"
COLO_REV = "bd86629d07d5fbfb778ebe3afd9d0b05e5191c6b"
GROUPS = list(itertools.product(range(3), (0, 8, 16, 24), (1, 5)))
STATIONS = tuple(range(1, 8))
RAN_SHA = "39285b531ff24612afba1057c54610e5df130b498eb24e8966fe3e4ee3f7069a"
GUIFI_SHA = "babab98e6a8ce0f11e235af66c3bc66b484a974b0c8875116c92812575ab0828"


def radio_path(group, station, slot):
    scheduler, allocation, repetition = group
    imsi = 1010123456000 + 7 * (station - 1) + slot + 2
    return (
        f"rome_static_medium/sched{scheduler}/tr{allocation}/exp{repetition}/"
        f"bs{station}/slices_bs{station}/{imsi}_metrics.csv"
    )


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(spec):
    cache, name, url, expected = spec
    target = cache / name
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".part")
        response = subprocess.run(
            [
                "curl",
                "--silent",
                "--show-error",
                "--location",
                "--retry",
                "3",
                "--max-time",
                "100",
                url,
                "-w",
                "%{http_code}",
                "-o",
                str(temp),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        if response.stdout == "404" and name.startswith("rome_static_medium/"):
            temp.unlink(missing_ok=True)
            return name, None
        if response.stdout != "200":
            raise ValueError(f"{response.stdout} fetching {name}")
        temp.replace(target)
    result = digest(target)
    if expected and result != expected:
        raise ValueError(f"Checksum mismatch for {name}")
    return name, result


def fetch_all(cache):
    specs = [
        (
            cache,
            "ran.csv",
            f"https://raw.githubusercontent.com/wineslab/RANalyzer-Dataset/{RAN_REV}/processed-dataset.csv",
            RAN_SHA,
        ),
        (
            cache,
            "guifi.csv.gz",
            "https://dataverse.harvard.edu/api/access/datafile/7080709",
            GUIFI_SHA,
        ),
        (
            cache,
            "guifi-topology.pkl.bz2",
            "https://dataverse.harvard.edu/api/access/datafile/7080710",
            "a2bf071c43422935fbf00ca9fc73cae1878142bae60d7b58cf78b8cdd6059903",
        ),
    ]
    hashes_path = ROOT / "input_hashes.json"
    hashes = json.loads(hashes_path.read_text()) if hashes_path.exists() else {}
    for group, station, slot in itertools.product(GROUPS, STATIONS, range(6)):
        name = radio_path(group, station, slot)
        specs.append(
            (
                cache,
                name,
                f"https://raw.githubusercontent.com/wineslab/colosseum-oran-coloran-dataset/{COLO_REV}/{name}",
                hashes.get(name),
            )
        )
    with ThreadPoolExecutor(max_workers=12) as pool:
        verified = dict(pool.map(fetch, specs))
    if hashes and verified != hashes:
        raise ValueError("Source list differs from locked input manifest")
    (cache / "verified_inputs.json").write_text(
        json.dumps(verified, sort_keys=True, indent=2) + "\n"
    )
    print(
        f"Checked {len(verified)} paths, "
        f"{sum(v is not None for v in verified.values())} files present"
    )


if __name__ == "__main__":
    fetch_all(Path(sys.argv[1]))
