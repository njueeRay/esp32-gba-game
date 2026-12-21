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

live = rows("data/av54/blocks.csv")
require([int(r["last_frame"]) for r in live] == list(range(120, 88081, 120)), "av54 sequence")
warm, main_run = live[:16], live[16:]
require(sum(int(r["us"]) for r in main_run) >= 1_800_000_000, "av54 duration")
require(sum(int(r["missing"]) for r in warm) == 6, "av54 warm-up")
require(all(int(r["src_peak"]) and not int(r["missing"]) for r in main_run), "av54 supply")
require(all(main_run[-1][key] == warm[-1][key] for key in
            ("errors", "gaps", "repaired", "residual")), "av54 counters")
print("av54 continuous audio OK")

timings = rows("data/av56/profile56.csv")
require(len(timings) == 10, "av56 windows")
for row in timings:
    if row["end"] == "480":
        require(int(row["capacity_count"]) == 55 and int(row["finish_count"]) == 60, row)
print("av56 timing windows OK")

audio = rows("data/av57/entry57.csv")
require(len(audio) == 4 and all(int(r["missing"]) == 0 for r in audio), "av57 gaps")
require(all(r["image4"] == r["pcm4"] == "4" for r in audio), "av57 checkpoints")
water = {r["run"]: int(r["prefeed_points"]) for r in rows("data/av57/water.csv")
         if r["frame"] == "583"}
require(water == {"q571r1": 110, "q571r2": 110, "q573r1": 187, "q573r2": 153}, water)
print("av57 watermarks OK")


def proof_check(version):
    proof = rows(f"data/av{version}/proof.csv")
    require(len(proof) == 46, "two 23-checkpoint sequences")
    for old, new in zip(proof[:23], proof[23:]):
        require(old.pop("switch") == "0" and new.pop("switch") == "3", "switches")
        require(old == new, f"av{version} frame {old['frame']}")
    for record in rows(f"data/av{version}/identity.csv"):
        if record["file"].endswith(".h"):
            header = Path(f"experiments/av{version}") / record["file"]
            require(hashlib.sha256(header.read_bytes()).hexdigest() == record["sha256"], header)


proof_check(58)
runs = rows("data/av58/entry58.csv")
require(len(runs) == 9, "av58 coverage")
require({r["run"] for r in runs if r["image4"] != "4" or r["pcm4"] != "4"}
        == {"q583a1"}, "av58 script exception")
require(all(int(r["plc_residual"]) == 0 for r in runs), "av58 residual")
print("av58 checks OK, Apotris excluded from historical comparison")
