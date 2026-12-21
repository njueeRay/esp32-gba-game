"""Run from the repository root with Python 3.10 or higher."""
import csv
import hashlib
import re
from pathlib import Path


def rows(name):
    with Path(name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def require(test, message):
    if not test:
        raise ValueError(message)


for doc in [Path("README.md"), *Path("docs").glob("*.md"), Path("data/README.md")]:
    for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8-sig")):
        if not link.startswith(("https://", "#")):
            require((doc.parent / link.split("#")[0]).is_file(), link)

history = Path("data/history")
index = {r["path"]: r for r in rows(history / "manifest.csv")}
tables = sorted(history.glob("*.csv"))
for table in tables:
    if table.name == "manifest.csv":
        continue
    digest = hashlib.sha256(table.read_bytes()).hexdigest()
    require(digest == index["fast/pitch/" + table.name]["sha256"], table)

flex = rows(history / "flex50.csv")
require(len(flex) == 4, "paired runs")
for r in flex:
    sec = float(r["sec"])
    require(abs(float(r["fps"]) * sec - 240) < 0.01, r)
    require(abs(float(r["hz"]) * sec - int(r["draws"])) < 0.01, r)
    require(abs(float(r["pct"]) - 401.81875 / sec) < 0.001, r)
soak = rows(history / "soak42.csv")
require(sum(float(r["seconds"]) for r in soak) >= 1800, "duration")
require(sum(int(r["silent_blocks"]) for r in soak) == 315, "silent windows")
require(all(int(r["missing"]) == 0 for r in soak), "missing")
print(f"{len(tables)-1} historical tables, {len(index)} file digests, links and metrics OK")

firmware = Path("firmware")
for row in (firmware / "SHA256SUMS").read_text().splitlines():
    digest, name = row.split("  ", 1)
    require(hashlib.sha256((firmware / name).read_bytes()).hexdigest() == digest, name)
require(hashlib.sha256((firmware / "main/bench.c").read_bytes()).hexdigest()
        == index["fast/pitch/bench50.c"]["sha256"], "av50 source identity")
print("av50 inputs OK")
