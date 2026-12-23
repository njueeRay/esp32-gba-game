"""Check archived patch coverage. Optionally verify pristine upstream bytes."""
import csv
import hashlib
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
BLIP = "src/third-party/blip_buf/blip_buf.c"
LICENSES = {
    "LICENSE.mGBA": "cde215e5b42363eb28ca2462c4558ff4807b38f383c537624c31e44657ac58f4",
    "LICENSE.blip_buf": "319daefe38ebeead3df178e5937898a52d67c0c795f54f1c0bb10ac3b9cffb63",
    "LICENSE.inih": "9ae3b39e83e9158e44b67733baa3bb2d84e80efdcfb14a5820210a42c7abdf7f",
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def targets(path):
    text = path.read_text(encoding="utf8")
    old = re.findall(r"^--- (.+)$", text, re.M)
    new = re.findall(r"^\+\+\+ (.+)$", text, re.M)
    require(old and all(x.startswith("a/") for x in old), path)
    require(new == ["b/" + x[2:] for x in old], path)
    require(not re.search(r"^(?:GIT binary patch|rename from |copy from )", text, re.M), path)
    return {x[2:] for x in old}


def check(upstream=None):
    fw = ROOT / "firmware"
    for name, digest in LICENSES.items():
        require(hashlib.sha256((fw / name).read_bytes()).hexdigest() == digest, name)
    manifest = (ROOT / "docs/upstream.csv").read_bytes()
    require(hashlib.sha256(manifest).hexdigest() ==
            "452ff3ae647540ac7e760280c25ec6ca01cd254154095b1c0394ec65d334f348", "source inventory")
    entries = list(csv.DictReader(manifest.decode().splitlines()))
    baseline = {line.split()[1]: line.split()[0] for line in (fw / "modified.sha256").read_text().splitlines()}
    require(len(entries) == len(baseline) == 18 and set(baseline) == targets(fw / "mgba.patch"), "coverage")
    require({r["path"]: r["av50_sha256"] for r in entries} == baseline, "av50 hashes")
    require(targets(ROOT / "docs/blip-notice.patch") == {BLIP}, "notice path")
    allowed = {"upstream/" + r["path"] for r in entries if r["basis"] == "MPL-2.0"}
    variants = list((ROOT / "experiments").rglob("*.patch"))
    for patch in variants:
        require(targets(patch) <= allowed | {"main/bench.c", "main/capture.h"}, patch)
    if upstream is not None:
        for item in entries:
            data = (upstream / item["path"]).read_bytes()
            require(hashlib.sha256(data).hexdigest() == item["upstream_sha256"], item["path"])
            blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
            require(blob == item["upstream_blob"], "upstream blob")
        for name, origin in [("LICENSE.mGBA", "LICENSE"), ("LICENSE.blip_buf", "src/third-party/blip_buf/license.txt"),
                             ("LICENSE.inih", "src/third-party/inih/LICENSE.txt")]:
            require((fw / name).read_bytes().replace(b"\r\n", b"\n") ==
                    (upstream / origin).read_bytes().replace(b"\r\n", b"\n"), name)
    print("source inventory:", len(entries), "upstream paths,", len(variants), "experiment patches;",
          "pristine inputs verified" if upstream is not None else "offline scope only")


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("usage: python tools/check_sources.py [pristine-mgba-root]")
    check(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
