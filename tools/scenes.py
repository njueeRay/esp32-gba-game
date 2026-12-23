"""Group repeated hardware windows. A row is never a full-game certification."""
import csv
import io
import sys
from pathlib import Path
from transfer import read

TARGET = {"b":60, "m":60, "w":60, "r":60, "s":60, "t":60, "d":60, "u":60, "v":60,
          "l":60, "k":60, "c":80, "h":80, "g":80, "j":80, "a":80, "x":80,
          "i":80, "n":80, "f":90, "y":90, "z":80, "p":90}


def build(folder):
    stats = {r["run"]: r for r in read(folder, "metrics")}
    paired = {r["run"]: r for r in read(folder, "paired")}
    blocks = read(folder, "blocks")
    if stats.keys() != paired.keys() or stats.keys() != {r["run"] for r in blocks}:
        raise ValueError("inconsistent samples")
    groups = {}
    for name, m in stats.items():
        scene = name[4]
        p = paired[name]
        sections = [b for b in blocks if b["run"] == name]
        if sorted(int(b["end"]) for b in sections) != ([720,840] if scene in ("h", "w") else [360,480]):
            raise ValueError(name)
        durations = [int(b["wall_us"]) for b in sections]
        rate = 240e8/59.7275/sum(durations)
        lcd = sum(int(b["draws"]) for b in sections)*1e6/sum(durations)
        if abs(rate-float(m["speed_pct"])) > .002 or abs(lcd-float(m["lcd_hz"])) > .002:
            raise ValueError((name, "timing"))
        floor = 120e8/59.7275/max(durations)
        reliable = (int(p["paired_frames"]) >= 100 and p["weak5"] != "NA" and
                    p["same_state"] == p["states"] and float(m["corr"]) >= .5)
        short = int(p["missing"])
        ok = (reliable and not short and float(p["paired95_ms"]) < 50
              and float(p["all95_ms"]) < 50 and not int(p["weak5"]) and not int(p["clipped5"]))
        g = groups.setdefault((scene, name[3]), [])
        g.append((floor, float(m["speed_pct"]), float(m["lcd_hz"]), int(p["paired_frames"]),
                  p["paired95_ms"], short, ok, ok and floor >= TARGET[scene],
                  int(sections[0]["warm_repaired"]), int(p["same_state"]) != int(p["states"])))
    result = io.StringIO()
    w = csv.writer(result, lineterminator="\n")
    w.writerow("scene mode windows target_pct min120_pct mean_pct mean_hz min_shared min95_ms max95_ms missing audio_pass joint_pass warm_repaired state_fail".split())
    for (scene, mode), group in sorted(groups.items()):
        floor, rates, hz, counts, p95, short, ok, joint, warm, mismatch = zip(*group)
        values = [float(x) for x in p95 if x != "NA"]
        w.writerow([scene, mode, len(group), TARGET[scene], round(min(floor),3),
                    round(sum(rates)/len(group),3), round(sum(hz)/len(group),3), min(counts),
                    min(values,default="NA"), max(values,default="NA"), sum(short),
                    sum(ok),sum(joint),sum(warm),sum(mismatch)])
    return result.getvalue()


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    target = directory / "scenes.csv"
    content = build(directory)
    if sys.argv[2:] == ["--write"]:
        with target.open("xb") as f:
            f.write(content.encode())
    elif sys.argv[2:] or target.read_text(encoding="utf8") != content:
        raise SystemExit("Mismatch in scenes.csv")
    print(directory, "scenes verified")
