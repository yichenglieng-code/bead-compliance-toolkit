"""Restore selected public research files and verify the recorded snapshot."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent


def check(path, item):
    with path.open("rb") as data:
        if hashlib.file_digest(data, "sha256").hexdigest() == item["sha256"]:
            return True
    # IODA's envelope always carries a new request time. The dated signal values are stable.
    if "series_sha256" in item:
        signal = json.loads(path.read_bytes())["data"]
        raw = json.dumps(signal, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(raw.encode()).hexdigest() == item["series_sha256"]
    return False


class ReadmeLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.href = None
        self.label = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.label = []

    def handle_data(self, data):
        if self.href:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "a":
            if self.href and "".join(self.label).strip() == "README.md":
                self.links.append(self.href)
            self.href = None


def curl(url, dest, options=()):
    subprocess.run(
        [
            "curl",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--retry",
            "2",
            "--connect-timeout",
            "20",
            *options,
            "--output",
            str(dest),
            url,
        ],
        check=True,
    )


def restore(item, dest):
    target = dest / item["path"]
    if target.exists():
        if check(target, item):
            return
        raise ValueError(f"Existing file differs from the catalog: {target}. Use a new directory.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as sandbox:
        stage = Path(sandbox) / "payload"
        url = item["url"]
        if item["method"] == "publisher_readme":
            page = Path(sandbox) / "page.html"
            # Request a fresh public documentation link; publisher signatures expire.
            curl(f"{url}?documentation_time={int(time.time())}", page)
            parser = ReadmeLinks()
            parser.feed(page.read_text(encoding="utf-8"))
            if len(set(parser.links)) != 1:
                raise ValueError(f"Check the publisher's documentation link at {url}")
            # Only the public documentation link is followed. Dataset login is separate.
            url = urljoin(url, parser.links[0])
        if item["method"] == "deflated_zip_member":
            start, length = item["start"], item["compressed_length"]
            compressed = Path(sandbox) / "member"
            curl(
                url,
                compressed,
                ("--range", f"{start}-{start + length - 1}", "--max-filesize", str(length)),
            )
            stage.write_bytes(zlib.decompress(compressed.read_bytes(), -15))
        else:
            curl(url, stage)
        if not check(stage, item):
            raise ValueError(f"Upstream snapshot changed for {item['path']}. Inspect {item['url']}")
        os.replace(stage, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="+", help="Source IDs from the catalog, or all")
    parser.add_argument("--dest", required=True, type=Path, help="Raw data directory")
    args = parser.parse_args()
    files = json.loads((ROOT / "files.json").read_text())
    known = {r["id"] for r in json.loads((ROOT / "catalog.json").read_text())["sources"]}
    if set(args.source) - known - {"all"}:
        parser.error("Unknown source ID. See catalog.json.")
    ids = known if "all" in args.source else set(args.source)
    for key in sorted(ids):
        entries = [f for f in files if f["path"].split("/")[0] == key]
        if not entries:
            print(f"{key}: publisher portal only; see catalog.json")
        for item in entries:
            restore(item, args.dest)
            print(f"Verified {item['path']}", flush=True)


if __name__ == "__main__":
    main()
