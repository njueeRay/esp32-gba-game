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


for doc in [Path("LICENSE.md"), Path("README.md"), Path("CONTRIBUTING.md"), Path("SECURITY.md"),
            *Path("docs").glob("*.md"), Path("data/README.md"), Path("firmware/README.md"),
            *Path("experiments").glob("*/README.md")]:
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


def proof_check(version, baseline="0"):
    proof = rows(f"data/av{version}/proof.csv")
    require(len(proof) == 46, "two 23-checkpoint sequences")
    for old, new in zip(proof[:23], proof[23:]):
        require(old.pop("switch") == baseline and new.pop("switch") == "3", "switches")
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

proof_check(60)
runs = rows("data/av60/entry60.csv")
require(len(runs) == 4 and {r["run"] for r in runs} ==
        {"q601r1", "q603r1", "q603r2", "q603a1"}, "av60 coverage")
require(all(r["image4"] == r["pcm4"] == "4" and int(r["missing"]) == 0
            for r in runs), "av60 replay")
require(next(r for r in runs if r["run"] == "q603a1")["fps"] == "43.742", "Apotris")
increment = {r["path"]: r for r in rows("data/av60/increment.csv")}
for version in (57, 58, 60):
    table = Path(f"data/av{version}/entry{version}.csv")
    require(hashlib.sha256(table.read_bytes()).hexdigest() ==
            increment["fast/pitch/" + table.name]["sha256"], table)
    for run in rows(table):
        for suffix in ("-mic3.wav", "-tx.wav", ".log"):
            record = increment["fast/pitch/" + run["run"] + suffix]
            require(int(record["bytes"]) > 0 and re.fullmatch("[0-9a-f]{64}", record["sha256"]), record)
print("av60 checks OK, 17 capture records indexed")

proof_check(62, "1")
def tile_runs(version):
    runs = rows(f"data/av{version}/entry{version}.csv")
    require(len(runs) == len({r["run"] for r in runs}) > 0, "unique captures")
    for r in runs:
        require(r["image4"] == r["pcm4"] == "4", r["run"])
    return {r["run"]: r for r in runs}


require(set(tile_runs(62)) == {"q621r1", "q623r1"}, "av62 coverage")
print("av62 tile checks OK")

for version in (63, 64):
    proof_check(version, "1")
    require(set(tile_runs(version)) ==
            {f"q{version}{k}{g}1" for k in (1, 3) for g in "br"}, "paired captures")
route = rows("data/av63/route.csv")
require(sum(int(r["frames"]) for r in route) == 19190, "route length")
battle_views = ["b3f36e3d", "bbd95dfe", "02098e21", "a3ae3dcb", "5a580011", "d96375de"]


def battle_blocks(version):
    blocks = rows(f"data/av{version}/test{version}battle.csv")
    for i, r in enumerate(blocks):
        require(int(r["frame"]) == (i+1)*120, "battle continuity")
        require(r["view"] == battle_views[i % 6], "battle view")
        require(int(r["peak"]) > 0 and r["errors"] == r["gaps"] == "0", r["frame"])
    return blocks


require(len(battle_blocks(63)) == 55, "interrupted run")
print("av63–64 replay checks OK")

def audit_runs(version, count):
    proof_check(version, "1")
    measurements = tile_runs(version)
    require(len(measurements) == count, "MIC3 count")
    evidence = {r["file"]: r["sha256"] for r in rows(f"data/av{version}/identity.csv")}
    for name in measurements:
        for ext in (".bin", ".log", "-mic3.wav", "-tx.wav"):
            require(re.fullmatch("[0-9a-f]{64}", evidence[name+ext]), name)
    for path in Path(f"data/av{version}").glob("entry*.csv"):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == evidence[path.name], path)
    return measurements


measurements = audit_runs(65, 12)
require(sum(int(r["missing"]) for r in measurements.values()) == 28, "raw shortage")
require(not any(int(r["plc_residual"]) for r in measurements.values()), "residual")
blocks = battle_blocks(65)
require(len(blocks) == 558 and rows("data/av65/ledger65.csv")[:558] == blocks, "ledger")
require(sum(int(r["us"]) for r in blocks[6:]) == 1824495594, "30 min")
require(all(r["missing"] == r["repaired"] == r["residual"] == "0" for r in blocks), "output")
for i in range(6, 558, 6):
    require(sum(int(r["us"]) for r in blocks[i:i+6]) * 59.7275 * 0.6 < 720e6, "whole replay")
print("av65 live and board records OK")

audit_runs(66, 3)
runs67 = audit_runs(67, 9)
blocks67 = battle_blocks(67)
require(len(blocks67) == 570 and rows("data/av67/ledger67.csv") == blocks67, "ledger 67")
require(sum(int(r["us"]) for r in blocks67[6:]) == 1813650238, "warm duration")
require(all(r["missing"] == r["repaired"] == r["residual"] == "0" for r in blocks67), "av67 output")
require(all(int(r["us"]) * 59.7275 * 0.6 < 120e6 for r in blocks67[6:]), "av67 minimum")
require([int(runs67[f"q672r{i}"]["missing"]) for i in range(1, 4)] == [48]*3, "av67 gap")
print("av66–67 feedback and warm replay checks OK")

runs68 = audit_runs(68, 13)
require([int(runs68[f"q680r{i}"]["missing"]) for i in range(1, 4)] == [14, 0, 0], "control")
enabled = [r for k, r in runs68.items() if k[3] == "2"]
require(len(enabled) == 9 and not any(int(r["missing"]) for r in enabled), "temporary reserve")
water = rows("data/av68/entry68water.csv")
require([int(r["after"]) for r in water if r["run"].startswith("q682")] == [43, 47, 43], "runway")
raw_index = {r["path"]: r["sha256"] for r in rows("data/av68/increment.csv")}
total = 0
for version in range(62, 69):
    for record in rows(f"data/av{version}/identity.csv"):
        name = record["file"]
        if name.startswith("q") or name == f"av{version}.bin":
            require(raw_index["fast/pitch/" + name] == record["sha256"], name)
    group = tile_runs(version)
    require(not any(int(r["plc_residual"]) for r in group.values()), "residual")
    total += len(group)
require(total == 47, "capture count")
print("47 MIC3 windows and 376 checkpoints verified")

# 原表按行号比较。单独验证缺行实验，历史版本继续要求完整匹配。
proof_check(69, "1")
audit = rows("data/av69/entry69audit.csv")
expected = {f"q69{s}{game}{i}" for s in (0, 2) for game in "br" for i in (1, 2)} | {"q692c1"}
require(len(audit) == 36 and {(r["run"], int(r["frame"])) for r in audit} ==
        {(k, f) for k in expected for f in range(120, 481, 120)}, "av69 coverage")
require(all(r["image"] == r["image_ref"] for r in audit), "av69 image")
require([(r["run"], r["frame"], r["pcm"]) for r in audit if r["pcm"] != r["pcm_ref"]]
        == [("q690r1", "240", "NA")], "av69 missing TIME")
samples = rows("data/av69/entry69.csv")
require(len(samples) == 9 and {r["run"] for r in samples} == expected, "av69 runs")
require(all(r["missing"] == r["plc_residual"] == "0" for r in samples), "av69 shortages")
for key in sorted(k for k in expected if k[4] == "b"):
    parts = [r for r in audit if r["run"] == key and int(r["frame"]) > 240]
    require(sum(int(r["draws"]) for r in parts) == (81 if key[3] == "0" else 99), key)
    require(sum(int(r["us"]) for r in parts)*59.7275*.6 < 240e6, key)
    require((max(int(r["us"]) for r in parts)*59.7275*.6 > 120e6) == (key[3] == "2"), key)
evidence69 = {r["file"]: r["sha256"] for r in rows("data/av69/identity.csv")}
for name in expected:
    for ext in (".bin", ".log", "-mic3.wav", "-tx.wav"):
        require(re.fullmatch("[0-9a-f]{64}", evidence69[name+ext]), name)
for path in Path("data/av69").glob("entry*.csv"):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == evidence69[path.name], path)
print("av69: 9 captures, 36 image and 35 PCM matches, 1 missing TIME, two slow blocks")

costs = rows("data/av69/frame-cost.csv")
require(len(costs) == 44, "prior frame windows")
for ver in (68, 69):
    originals = rows(f"data/av{ver}/entry{ver}.csv")
    for r in originals:
        group = [c for c in costs if c["run"] == r["run"]]
        require([int(c["end"]) for c in group] == [360, 480], r["run"])
        for c in group:
            require(int(c["draw_n"])+int(c["skip_n"]) == 120, "frame classification")
            require(sum(int(c[k]) for k in ("draw_us", "skip_us", "noncore_us")) == int(c["wall_us"]), "time")
        require(abs(240e6/sum(int(c["wall_us"]) for c in group) - float(r["fps"])) <= .00051, "fps")
pairs = rows("data/av69/paired-cost.csv")
for i in (1, 2):
    group = [r for r in pairs if r["control"] == f"q690b{i}"]
    require([int(r["frames"]) for r in group] == [110, 49, 31, 50], "av69 changed positions")
    def cost_for(name):
        return sum(int(c["draw_us"])+int(c["skip_us"]) for c in costs if c["run"] == name)
    require(sum(int(r["saved_us"]) for r in group) == cost_for(f"q690b{i}")-cost_for(f"q692b{i}"), "pair sum")
print("5,280 frame timings and two matched battle windows checked")

# Keep stopped and continuous trials separate, with a fresh 720-frame warmup.
soak = Path("data/av68/soak")
history68 = rows(soak / "interrupted68.csv")
require(len(history68) == 309 and history68[-1]["frame"] == "37080", "interrupted trial")
blocks68 = rows(soak / "test68battle.csv")
timing68 = rows(soak / "timing.csv")
loops68 = rows(soak / "test68battleloops.csv")
require(len(blocks68) == len(timing68) == 570 and len(loops68) == 95, "independent run")
for i, (r, t) in enumerate(zip(blocks68, timing68)):
    require(int(r["frame"]) == (i+1)*120 and r["frame"] == t["frame"], "continuity")
    require(r["view"] == battle_views[i % 6], "av68 phase")
    require(min(int(r["peak"]), int(r["audible"])) > 0, "silent interval")
    require(all(int(r[k]) == 0 for k in ("missing", "repaired", "residual", "errors", "gaps")), "av68 audio")
    require(int(t["lines"]) == int(r["draws"]) * 160 and t["reserve_hits"] == "0", "scanlines")
    if i >= 6:
        require(int(r["us"]) * 59.7275 * .60 < 120e6, "av68 speed")
for index, loop in enumerate(loops68):
    group = blocks68[index*6:index*6+6]
    require(sum(int(r["us"]) for r in group) == int(loop["us"]), "loop duration")
require(sum(int(r["us"]) for r in blocks68[6:]) == 1816165349, "warm duration")
require(sum(int(r["emitted"]) for r in blocks68[6:]) == 29138880, "audio points")
require(sum(int(r["draws"]) for r in blocks68[6:]) == 23682, "LCD frames")
ident68 = {r["file"]: r["sha256"] for r in rows(soak/"identity.csv")}
require(ident68["av68.bin"] == raw_index["fast/pitch/av68.bin"], "av68 build")
for path in soak.glob("*.csv"):
    if path.name != "identity.csv":
        require(hashlib.sha256(path.read_bytes()).hexdigest() == ident68[path.name], path)
print("av68: 309 excluded blocks, 570 independent blocks, 1816.165349 seconds after warmup")
cross68 = rows(soak/"entry68.csv")
require({r["run"] for r in cross68} == {f"q682{g}1" for g in "bracugt"}, "cross-game coverage")
require(len(cross68) == 7 and all(r["image4"] == r["pcm4"] == "4" and
        r["missing"] == r["plc_residual"] == "0" for r in cross68), "independent captures")
for r in cross68:
    for suffix in (".log", ".bin", "-mic3.wav", "-tx.wav"):
        require(re.fullmatch("[0-9a-f]{64}", ident68[r["run"]+suffix]), r["run"])
print("av68 cross-game: 7 independent MIC3 windows checked")


def verify_costs(version, count):
    captures = audit_runs(version, count)
    folder = Path(f"data/av{version}")
    recorded = {r["file"]: r["sha256"] for r in rows(folder/"identity.csv")}
    pairs = rows(folder/f"pairs{version}.csv")
    require(hashlib.sha256((folder/f"pairs{version}.csv").read_bytes()).hexdigest()
            == recorded[f"pairs{version}.csv"], "paired cost evidence")
    data = rows(folder/f"entry{version}cost.csv")
    require(len(data) == 2*count and len({r["control"] for r in pairs}) == count//2, "coverage")
    for name, record in captures.items():
        group = [r for r in data if r["run"] == name]
        require([int(r["end"]) for r in group] == [360, 480], name)
        require(record["missing"] == record["plc_residual"] == "0", "shortage")
        if name[3] in "13":
            require(all(r["draw_n"] == r["skip_n"] == "60" for r in group), name)
        if name[3] in "01":
            other = name[:3]+str(int(name[3])+2)+name[4:]
            part = [r for r in pairs if r["control"] == name and r["candidate"] == other]
            require(sum(int(r["frames"]) for r in part) == 240, "paired frames")
            def total(run):
                return sum(int(r["draw_us"])+int(r["skip_us"]) for r in data if r["run"] == run)
            require(total(name)-total(other) == sum(int(r["saved_us"]) for r in part), name)
    return data, pairs


timing70, pairs70 = verify_costs(70, 12)
require(sum(int(r["saved_us"]) for r in pairs70 if r["control"].startswith("q701b")) == 198321, "fixed gain")
require(max(int(r["wall_us"]) for r in timing70 if r["run"].startswith("q702b")) == 3367335, "dynamic tail")
print("av70 checked: fixed gain, dynamic slow block and 12 independent captures")
timing71, pairs71 = verify_costs(71, 8)
require(sum(int(r["saved_us"]) for r in pairs71 if r["control"].startswith("q711b")) == 830, "extra gain")
screen = rows("data/av71/mic_windows.csv")
expected_runs = {r["run"] for r in cross68 + rows("data/av70/entry70.csv") + rows("data/av71/entry71.csv")}
for window, count in [(5, 49757), (20, 12488)]:
    group = [r for r in screen if int(r["ms"]) == window]
    require({r["run"] for r in group} == expected_runs and len(group) == 27, "MIC3 runs")
    require(sum(int(r["active"]) for r in group) == count, "active")
    require(all(r["weak"] == r["rail_samples"] == "0" for r in group), "attenuation")
recovery = rows("data/av71/recovery71.csv")
require(len(recovery) == 10 and recovery[-1]["frame"] == "1200", "recovery duration")
require(recovery[-1]["missing"] == recovery[-1]["cumulative_repaired"] == "46" and
        recovery[-1]["cumulative_residual"] == "0", "late compensation")
for record in rows("data/av71/identity.csv"):
    if record["file"].endswith(".csv"):
        require(hashlib.sha256((Path("data/av71")/record["file"]).read_bytes()).hexdigest()
                == record["sha256"], record["file"])
print("av71 checked: 8 captures, 27 aligned MIC3 records, 46 late samples compensated on av68")

def wait_rows(version, path):
    folder = Path(f"data/av{version}")
    for row in rows(folder/"identity.csv"):
        if row["file"].endswith(".csv"):
            require(hashlib.sha256((folder/row["file"]).read_bytes()).hexdigest() == row["sha256"], row)
    data = [r for r in rows(folder/f"waits{version}.csv") if r["run"] == f"wait{version}{path}"]
    require([int(r["frame"]) for r in data] == list(range(120, 2881, 120)), "replay")
    for r in data:
        require(sum(int(v) for k, v in r.items() if k.endswith("_cycles") and k != "wait_cycles")
                == int(r["wait_cycles"]), "wait attribution")
        require(r["other_n"] == r["room_n"] == r["residual"] == "0", "unexpected wait or residual")
    return data[6:]


from statistics import median
for path, expected in [(0, 1752150022), (2, 1848049094)]:
    blocks72 = wait_rows(72, path)
    require(sum(int(r["wait_cycles"]) for r in blocks72) == expected, "av72 cycles")
    require(sum(int(r["finish_n"]) for r in blocks72) == 750, "av72 finishes")
keys72 = rows("data/av72/key72.csv")
require(len(keys72) == 6 and median(int(r["changed_done_us"]) for r in keys72) == 109979.5, "GPIO0")
require(all(r["neutral_crc"] != r["changed_crc"] and int(r["to_set_us"]) <= int(r["to_draw_us"])
            <= int(r["changed_done_us"]) for r in keys72), "display response")
print("av72 checked: two wait traces and six GPIO0 trials")

timing73, pairs73 = verify_costs(73, 12)
a73, b73 = (wait_rows(73, i) for i in (0, 2))
for group, wall, draws, lost in [(a73, 57918557, 750, 20), (b73, 54832591, 993, 658)]:
    require([sum(int(r[k]) for r in group) for k in ("wall_us", "draws", "missing")]
            == [wall, draws, lost], "av73 timing")
require(all(r["draws"] == r["fences"] for r in b73), "av73 fence coverage")
full73 = rows("data/av73/waits73.csv")
require(all(x[k] == y[k] for x, y in zip(full73[:24], full73[24:]) for k in ("image", "pcm")), "av73 CRC")
for length, active in [(5, 23837), (20, 5962)]:
    windows = [r for r in rows("data/av73/mic73.csv") if int(r["ms"]) == length]
    require(len(windows) == 12 and sum(int(r["active"]) for r in windows) == active, "av73 active")
    require(all(r["weak"] == r["rail_samples"] == "0" for r in windows), "av73 MIC3")
print("av73 checked: 24 paired checkpoints, 12 MIC3 recordings and 993 frame fences after warmup")

for file in rows("data/av74/identity.csv"):
    if file["file"].endswith(".csv"):
        require(hashlib.sha256((Path("data/av74")/file["file"]).read_bytes()).hexdigest()
                == file["sha256"], file["file"])
boundary = rows("data/av74/boundary74.csv")
require({r["run"]: int(r["missing"]) for r in boundary}
        == {"q740b1": 223, "q740b2": 220, "q742b1": 0, "q742b2": 0}, "boundary shortages")
captures74 = tile_runs(74)
require(len(captures74) == 4, "capture count")
for row in boundary:
    record = captures74[row["run"]]
    require(record["paired_frames"] == "162" and record["missing"] == row["missing"]
            and record["plc_residual"] == "0", record)
for length, active in [(5, 9580), (20, 2393)]:
    windows = [r for r in rows("data/av74/mic74.csv") if int(r["ms"]) == length]
    require(len(windows) == 4 and sum(int(r["active"]) for r in windows) == active, "av74 active")
    require(all(r["weak"] == r["rail_samples"] == "0" for r in windows), "av74 MIC3")
timeline = rows("data/av74/timeline74.csv")
for name in [*captures74, "long740", "long742"]:
    records = [r for r in timeline if r["run"] == name]
    require([int(r["frame"]) for r in records] == list(range(120, 841 if name in captures74 else 2881, 120)), name)
    require(all(r["view"] == battle_views[i % 6] and r["residual"] == "0" for i, r in enumerate(records)), name)
for name in ["long740", "long742"]:
    require(all(x[k] == y[k] for x, y in zip(full73, [r for r in timeline if r["run"] == name])
                for k in ("image", "pcm")), name)
for version in [72, 73, 74]:
    doc = Path(f"experiments/av{version}/README.md")
    for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8-sig")):
        if not link.startswith(("https://", "#")):
            require((doc.parent / link.split("#")[0]).is_file(), link)
print("av74 replay boundaries, equal checkpoints, evidence and links OK")
for k, missing, draws in [("long740", 1001, 993), ("long742", 0, 999)]:
    blocks = [r for r in timeline if r["run"] == k and int(r["frame"]) > 720]
    require(sum(int(r["missing"]) for r in blocks) == missing == int(blocks[-1]["repaired"]), k)
    require(sum(int(r["draws"]) for r in blocks) == draws, k)
restored = rows("data/av74/recovery74.csv")
require(len(restored) == 10 and restored[-1]["frame"] == "1200", "restore")
require(all(r["errors"] == r["gaps"] == r["cumulative_residual"] == "0" for r in restored), "restore audio")

soak = rows("data/av74/soak/blocks.csv")
broken = rows("data/av74/soak/interrupted.csv")
require(len(broken) == 97 and broken[-1]["frame"] == "11640", "first attempt")
require(len(soak) == 306 and [int(r["frame"]) for r in soak] == list(range(120, 36721, 120)), "soak length")
require(sum(int(r["wall_us"]) for r in soak[6:]) == 916067234 and
        sum(int(r["draws"]) for r in soak[6:]) == 16650, "post-warmup av74")
require(int(soak[-1]["elapsed_us"]) >= 900000000, "host time")
for r, old in zip(soak, rows("data/av68/soak/test68battle.csv")):
    require(r["draws"] == r["fences"] and r["image"] == old["image"] and r["view"] == old["view"]
            and r["pcm"] == old["pcm_crc"], "av74 checkpoints")
    require(all(r[k] == "0" for k in ("missing", "repaired", "residual", "errors", "gaps")), "av74 audio")
for r in rows("data/av74/soak/identity.csv"):
    if r["file"].endswith(".csv"):
        require(hashlib.sha256((Path("data/av74/soak")/r["file"]).read_bytes()).hexdigest() == r["sha256"], r)
print("av74 independent soak: interrupted attempt retained, 306 complete blocks verified")

def audio_trials(version):
    folder = Path("data")/f"av{version}"
    hashes = {r["file"]: r["sha256"] for r in rows(folder/"identity.csv")}
    for path in folder.glob("*.csv"):
        if path.name != "identity.csv":
            require(hashlib.sha256(path.read_bytes()).hexdigest() == hashes[path.name], path)
    measurements = rows(folder/"metrics.csv")
    events = rows(folder/"events.csv")
    for r in measurements:
        name = r["run"]
        for ext in [".log", ".bin", "-tx.wav", "-mic3.wav"]:
            require(len(hashes[name+ext]) == 64, name)
        values = sorted(abs(float(v["median_ms"])) for v in events if v["run"] == name and v["shared"] == "1")
        require(len(values) == int(r["shared"]), name)
        if values:
            pos = (len(values)-1)*.95
            i = int(pos)
            p95 = values[i]+(values[min(i+1, len(values)-1)]-values[i])*(pos-i)
            require(abs(p95-float(r["abs95_ms"])) < .0011, name)
    return measurements


trials75 = audio_trials(75)
require([int(r["missing"]) for r in trials75] == [0, 615, 606, 1831], "av75 missing")
require(all(r["shared"] == "209" for r in trials75), "common frames")
print("av75 latency trade-offs checked")

trials76 = audio_trials(76)
require([int(r["missing"]) for r in trials76] == [0, 0, 70], "av76 windows")
require([r["plc_repaired"] for r in trials76] == ["0", "11", "143"], "av76 startup")
require(all(r["shared"] == "214" for r in trials76), "av76 matched frames")
require(max(abs(float(r["error_pct"])) for r in rows("data/av76/pitch.csv")) < 1.70, "tone")
print("av76 DMA timing and pitch checked")

trials77 = audio_trials(77)
require(len(trials77) == 4 and all(r["missing"] == r["plc_repaired"] == r["plc_residual"] == "0"
                                  and r["shared"] == "214" for r in trials77), "av77 continuity")
print("av77 complete, including repeat")

trials78 = audio_trials(78)
require(len(trials78) == 11 and sum(int(r["missing"]) for r in trials78) == 304, "av78")
require(set(r["run"][4] for r in trials78) == set("bmwcg"), "five scenarios")
nav = rows("data/av78/walk78.csv")
require([(r["total_frames"], r["checksum"]) for r in nav if r["command"].startswith("dump:")]
        == [("3816", "f4864153"), ("5506", "246f92df")], "extra scenes")
print("av78 continuous map, encounter and cross-game records checked")

trials79 = audio_trials(79)
joint = rows("data/av79/comparison79.csv")
combined = rows("data/av78/events.csv") + rows("data/av79/events.csv")
raw_checks = rows("data/av78/states.csv") + rows("data/av79/states.csv")
require(len(joint) == 19 and len(trials79) == 8, "joint windows")
for r in joint:
    name = r["run"]
    group = [k["run"] for k in joint if k["run"][4] == name[4]]
    shared = set.intersection(*[{v["frame"] for v in combined if v["run"] == k} for k in group])
    require(len(shared) == int(r["shared"]), name)
    samples = [v for v in combined if v["run"] == name and v["frame"] in shared]
    for key, result in [("median_ms", "p95_abs_ms"), ("last_ms", "p95_last_abs_ms")]:
        ordered = sorted(abs(float(v[key])) for v in samples)
        pos = .95*(len(ordered)-1)
        j = int(pos)
        value = ordered[j]+(pos-j)*(ordered[j+1]-ordered[j])
        require(abs(value-float(r[result])) < .0011, name)
    checks = [[(v["frame"], v["image"], v["pcm"]) for v in raw_checks if v["run"] == k] for k in group]
    require(all(len(c) == 4 and c == checks[0] for c in checks), "scene state")
tail = {r["run"]: float(r["p95_abs_ms"]) for r in joint if r["run"].startswith("q79")}
require(sum(t < 50 for t in tail.values()) == 7 and sum(int(r["missing"]) for r in trials79) == 28, "av79 limits")
require(sum(tail[r["run"]] < 50 and r["missing"] == "0" for r in trials79) == 6, "joint pass")
for version in range(75, 80):
    for sample in rows(f"data/av{version}/mic.csv"):
        require(sample["rail_samples"] == sample["weak"] == "0", "MIC3")
    doc = Path(f"experiments/av{version}/README.md")
    for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8-sig")):
        if not link.startswith(("https://", "#")):
            require((doc.parent / link.split("#")[0]).is_file(), link)
recovered = rows("data/av79/recovery79.csv")
require(len(recovered) == 10 and all(r["missing"] == r["cumulative_residual"] == "0" for r in recovered), "restore")
print("av79 verified: 19 comparable windows, 7/8 below 50 ms, 6/8 also without shortages")


from transfer import build as paired_table
for group in ("av80/pilot", "av80", "av81", "av82", "av83", "av84", "av85", "av86", "av87", "av88", "av89", "av90", "av91", "av92", "av93", "av94", "av95", "av96", "av97", "av98", "av99"):
    directory = Path("data") / group
    require(paired_table(directory) == (directory / "paired.csv").read_text(encoding="utf8"), group)
require(len(rows("data/av80/blocks.csv")) == 44, "av80 timing")
require(len(rows("data/av81/blocks.csv")) == 20, "av81 timing")
require(len(rows("data/av82/blocks.csv")) == 2 * len(rows("data/av82/metrics.csv")), "av82 timing")
require(len(rows("data/av83/blocks.csv")) == 2 * len(rows("data/av83/metrics.csv")), "av83 timing")
require(len(rows("data/av84/blocks.csv")) == 2 * len(rows("data/av84/metrics.csv")), "av84 timing")
require(len(rows("data/av85/blocks.csv")) == 2 * len(rows("data/av85/metrics.csv")), "av85 timing")
require(len(rows("data/av86/blocks.csv")) == 2 * len(rows("data/av86/metrics.csv")), "av86 timing")
require(len(rows("data/av87/blocks.csv")) == 2 * len(rows("data/av87/metrics.csv")), "av87 timing")
require(len(rows("data/av88/blocks.csv")) == 2 * len(rows("data/av88/metrics.csv")), "av88 timing")
require(len(rows("data/av89/blocks.csv")) == 2 * len(rows("data/av89/metrics.csv")), "av89 timing")
require(len(rows("data/av90/blocks.csv")) == 2 * len(rows("data/av90/metrics.csv")), "av90 timing")
require(len(rows("data/av91/blocks.csv")) == 2 * len(rows("data/av91/metrics.csv")), "av91 timing")
require(len(rows("data/av92/blocks.csv")) == 2 * len(rows("data/av92/metrics.csv")), "av92 timing")
require(len(rows("data/av93/blocks.csv")) == 2 * len(rows("data/av93/metrics.csv")), "av93 timing")
require(len(rows("data/av94/blocks.csv")) == 2 * len(rows("data/av94/metrics.csv")), "av94 timing")
require(len(rows("data/av95/blocks.csv")) == 2 * len(rows("data/av95/metrics.csv")), "av95 timing")
require(len(rows("data/av96/blocks.csv")) == 2 * len(rows("data/av96/metrics.csv")), "av96 timing")
require(len(rows("data/av97/blocks.csv")) == 2 * len(rows("data/av97/metrics.csv")), "av97 timing")
require(len(rows("data/av98/blocks.csv")) == 2 * len(rows("data/av98/metrics.csv")), "av98 timing")
require(len(rows("data/av99/blocks.csv")) == 2 * len(rows("data/av99/metrics.csv")), "av99 timing")
print("av80–99 paired transfer records verified")

from scenes import build as scene_table
for v in range(82, 100):
    folder = Path(f"data/av{v}")
    require(scene_table(folder) == (folder / "scenes.csv").read_text(encoding="utf8"), f"av{v} scene table")
p0 = [r for r in rows("data/av83/scenes.csv") if r["windows"] == "3"]
for level, totals in [("2", [36, 8, 2, 2795, 3778]), ("3", [36, 22, 16, 0, 4884])]:
    group = [r for r in p0 if r["mode"] == level]
    require(set(r["scene"] for r in group) == set("utbmdchgvjax"), "P0 coverage")
    require([sum(int(r[k]) for r in group) for k in
             ("windows", "audio_pass", "joint_pass", "missing", "warm_repaired")] == totals, "P0 totals")
print("P0 verified, 72 windows across 12 scripts")

# Compare corresponding blocks after one and two 720-frame laps separately.
for scene, count, short, mismatch in [("battle", 300, 7, []), ("map", 288, 0, [840])]:
    raw = rows(f"data/av86/86{scene}.csv")
    require([int(r["frame"]) for r in raw] == list(range(120, (count+7)*120, 120)), scene)
    sample = raw[6:]
    wall = [int(r["wall_us"]) for r in sample]
    require(sum(wall) >= 900000000 and 120e8 / 59.7275 / max(wall) >= 60, scene)
    require(all(int(r[k]) == 0 for r in raw for k in ("errors", "gaps", "residual_total")), scene)
    require(sum(int(r["missing"]) for r in sample) == short ==
            int(raw[-1]["repaired_total"]) - int(raw[5]["repaired_total"]), scene)
    require(all(a["image"] == b["image"] for a, b in zip(sample, sample[6:])), scene)
    delta = [int(a["frame"]) for a, b in zip(sample, sample[12:]) if a["pcm"] != b["pcm"]]
    require(delta == mismatch, (scene, delta))
    print(scene, len(sample), sum(wall)/1e6, "seconds, two-lap PCM exceptions", delta)


for mode, expected in [("2", [15, 2, 485, 209]), ("3", [15, 12, 116, 477])]:
    batch = [r for r in rows("data/av86/scenes.csv") if r["mode"] == mode]
    require([sum(int(r[k]) for r in batch) for k in
             ("windows", "joint_pass", "missing", "warm_repaired")] == expected, mode)
    require({r["scene"]: int(r["windows"]) for r in batch} ==
            {k: 3 if k in "rsk" else 1 for k in "rskbmiyzp"}, mode)
back = rows("data/av86/recovery.csv")
require([int(r["end"]) for r in back] == list(range(120, 1201, 120)), "rollback")
require(all(int(r[k]) == 0 for r in back for k in
            ("missing", "errors", "gaps", "cumulative_repaired", "cumulative_residual")), "rollback counters")
print("av86 frozen trials and av68 recovery verified")
from onset import build as phase_table
for version, count, lost in [(87, 16, [650, 483]), (88, 20, [682, 352]), (89, 16, [32, 2]), (90, 28, [650, 348]), (91, 24, [673, 295])]:
    d = Path(f"data/av{version}")
    require(phase_table(d) == (d / "phases.csv").read_text(encoding="utf8"), "phase metrics")
    captures = rows(d / "metrics.csv")
    require(len(captures) == count, "captures")
    require([sum(int(r["missing"]) for r in captures if r["run"][3] == mode)
             for mode in "23"] == lost, "onset gaps")
    require(all(r["same_state"] == r["states"] for r in rows(d / "paired.csv")), "paired states")
    require(all(r["run"] in {m["run"] for m in captures} and int(r["cycles"]) >= 0
                for r in rows(d / "barriers.csv")), "render barriers")
    print("phase verification", version, count, lost)

require(sum(sum(int(row["same_state"]) for row in rows(f"data/av{v}/paired.csv")
                if row["run"][3] == "3") for v in range(87, 92)) == 235, "paired checks")
for mode, over, passed in [("2", 94, 6), ("3", 143, 7)]:
    paired = [r for r in rows("data/av91/paired.csv") if r["run"][3] == mode]
    require(sum(int(r["paired_frames"]) for r in paired) == 2540, "common frames")
    require(sum(int(r["over50"]) for r in paired) == over, "onset tail")
    group = [r for r in rows("data/av91/scenes.csv") if r["mode"] == mode]
    require(sum(int(r["joint_pass"]) for r in group) == passed, "joint checks")
    require({r["scene"]: int(r["windows"]) for r in group} ==
            dict(w=3, k=2, m=2, i=1, b=1, u=1, a=1, r=1), "scene coverage")
back = rows("data/av91/recovery.csv")
require([int(r["end"]) for r in back] == list(range(120, 1201, 120)), "av91 recovery")
require(all(int(r[k]) == 0 for r in back for k in
            ("missing", "errors", "gaps", "cumulative_repaired", "cumulative_residual")), "av91 rollback")
print("av87-91 onset, tail and recovery checks passed")

from raster import build as raster_table
for v, count in [(92, 10), (93, 8), (94, 10), (95, 8), (96, 8), (97, 26), (98, 6), (99, 30)]:
    d = Path(f"data/av{v}")
    require(raster_table(d) == (d / "raster.csv").read_text(encoding="utf8"), "render summary")
    require(phase_table(d) == (d / "phases.csv").read_text(encoding="utf8"), "phase summary")
    require(len(rows(d / "metrics.csv")) == count, "render captures")
    require(all(r["paired_rgb"] == r["matched_rgb"] for r in rows(d / "raster.csv")), "RGB")
    require(all(r["states"] == r["same_state"] for r in rows(d / "paired.csv")), "source PCM")
    print("render verification", v, count)

# Check the actual scripts and fixed draw budget, including negative audio results.
images = sound = captures = 0
for v in range(92, 98):
    d = Path(f"data/av{v}")
    runs = {m["run"] for m in rows(d / "metrics.csv")}
    captures += len(runs)
    pairs = [r for r in rows(d / "paired.csv") if r["run"][3] == "3"]
    images += sum(int(r["matched_rgb"]) for r in rows(d / "raster.csv") if r["run"][3] == "3")
    sound += sum(int(r["same_state"]) for r in pairs)
    require(len(runs) == 2*len(pairs) and {r["run"] for r in rows(d / "work.csv")} == runs, "sample coverage")
    if v >= 94:
        require(all(int(r["mirror_bytes"]) == 98304 for r in rows(d / "video.csv")
                    if r["run"][3] == "3"), "VRAM mirror")
    if v >= 96:
        for name in sorted(n for n in runs if n[4] in "ax"):
            sample = [b for b in rows(d / "blocks.csv") if b["run"] == name]
            require([(int(r["end"]), int(r["draws"])) for r in sample] == [(360, 60), (480, 60)],
                    "Apotris draw budget")
back = rows("data/av97/recovery.csv")
require([int(r["end"]) for r in back] == list(range(120, 1201, 120)), "av97 recovery")
require(all(int(r[k]) == 0 for r in back for k in
            ("missing", "errors", "gaps", "cumulative_repaired", "cumulative_residual")), "av97 rollback")
print("av92-97 captures, image and audio pairs:", captures, images, sound)
require((captures, images, sound) == (70, 745, 149), "av92-97 totals")
for mode, gaps, reloads, tail, passed in [("2", 2087, 0, 127, 7), ("3", 0, 101, 99, 10)]:
    group = [r for r in rows("data/av97/paired.csv") if r["run"][3] == mode]
    require(len(group) == 13 and sum(int(r["paired_frames"]) for r in group) == 3351, "matched frames")
    require(sum(int(r["missing"]) for r in group if r["run"][4] in "ax") == gaps, "Apotris gaps")
    require(sum(int(r["missing"]) for r in group if r["run"][4] == "w") == reloads, "reload gaps")
    require(sum(int(r["over50"]) for r in group) == tail, "av97 tail")
    require(sum(int(r["joint_pass"]) for r in rows("data/av97/scenes.csv")
                if r["mode"] == mode) == passed, "av97 joint")

def check_restore(folder):
    samples = rows(folder / "restore.csv")
    work = {(x["run"], x["frame"]): x for x in rows(folder / "work.csv")}
    names = {x["run"] for x in rows(folder / "metrics.csv") if x["run"][4] == "w"}
    require(names and len(samples) == len(names) and names == {x["run"] for x in samples},
            "import trace coverage")
    for x in samples:
        k = (x["run"], x["frame"])
        require(k[1] == "721" and work[k]["core_us"] == x["core_us"], "restore frame")
        pieces = [int(x[field]) for field in ("handoff_us", "load_us", "mirror_us", "prepare_us", "core_us")]
        require(min(pieces) >= 0 and 0 <= int(x["total_us"]) - sum(pieces) < 5000, "restore timing")
        require(int(x["after_feed"]) >= int(x["before_load"]) >= int(x["before_feed"]) >= 0,
                "queue trend across restore")


check_restore(Path("data/av98"))

from tails import build as playback_tails

d = Path("data/av99")
check_restore(d)
require(playback_tails(d) == (d / "tails.csv").read_text(encoding="utf8"), "playback tails")
for mode in "23":
    scripts = {x["scene"]: int(x["windows"]) for x in rows(d / "scenes.csv") if x["mode"] == mode}
    require(scripts == dict(a=3, x=3, w=3, b=3, k=1, m=1, r=1), "av99 scripts")
for v in (98, 99):
    d = Path(f"data/av{v}")
    for x in rows(d / "blocks.csv"):
        if x["run"][4] in "ax":
            require(int(x["draws"]) == 60 and int(x["end"]) in (360, 480), "fixed draw budget")
    for mode in "23":
        samples = [x for x in rows(d / "paired.csv") if x["run"][3] == mode]
        print(v, mode, "captures", len(samples), "missing", sum(int(x["missing"]) for x in samples))
back = rows("data/av99/recovery.csv")
require([int(r["end"]) for r in back] == list(range(120, 1201, 120)), "av99 recovery")
require(all(int(r[k]) == 0 for r in back for k in
            ("missing", "errors", "gaps", "cumulative_repaired", "cumulative_residual")), "av99 rollback")
print("av98-99 restore, tail and rollback verified")


from first_result import summarize

example = summarize(Path("data/av99"))
require("\n".join(example) in Path("README.md").read_text(encoding="utf8"), "README example")
print("README av99 example verified")

from check_sources import check as check_sources

check_sources()

from check_licenses import check as check_licenses

check_licenses()
