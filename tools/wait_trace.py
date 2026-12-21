"""Extract waits without dropping unattributed cycles. Input is private UART output."""
import csv
from pathlib import Path
import sys


def parse(path):
    records = {}
    for raw in path.read_bytes().splitlines():
        r = raw.split()[1:]
        if not r or r[0] not in (b'BARRIER', b'RASTER', b'WAKE', b'TIME', b'AVD', b'PLC', b'FENCES'):
            continue
        fields = [x.decode("ascii") for x in r]
        key = fields[0]
        end = int(fields[2 if key == "AVD" else 1])
        rec = records.setdefault(end, {})
        if key == "BARRIER":
            rec.setdefault(key, []).append(fields[2:])
        elif key in rec:
            raise ValueError(("duplicate", key, end))
        else:
            rec[key] = fields[2:]
    return records


def extract(path, sites):
    for i, (frame, r) in enumerate(parse(path).items()):
        if frame != (i+1)*120:
            raise ValueError(("discontinuity", frame))
        av, raster = r["AVD"], list(map(int, r["RASTER"]))
        if int(av[2])*160 != raster[0]:
            raise ValueError("scanline count")
        buckets = {k: [0]*4 for k in ("finish", "store16", "store32", "room", "other", "multi", "drain")}
        for addr, *values in r.get("BARRIER", []):
            col = buckets[sites.get(addr, "other")]
            for j, value in enumerate(values):
                col[j] = col[j]+int(value) if j < 3 else max(col[j], int(value))
        for j in (0, 1):
            if sum(s[j] for s in buckets.values()) != raster[j+1]:
                raise ValueError(("unbalanced", path, frame))
        yield [path.stem, frame, av[1], av[2], r["TIME"][1], r["WAKE"][0],
               r.get("FENCES", ["0"])[0], raster[2], av[7], r["PLC"][3], av[12], r["TIME"][3],
               *(v for b in buckets.values() for v in b)]


if __name__ == "__main__":
    root, dest = map(Path, sys.argv[1:3])
    with (root/sys.argv[3]).open() as file:
        mapping = {r["pc"]:r["site"] for r in csv.DictReader(file)}
    mapping["00000002"] = "room"
    columns = "run frame wall_us draws core_us notifications fences wait_cycles missing residual image pcm".split()
    columns += [k+"_"+j for k in ("finish", "store16", "store32", "room", "other", "multi", "drain")
                for j in ("n", "cycles", "pending", "max")]
    results = []
    for name in sys.argv[4:]:
        g = list(extract(root/(name+".log"), mapping))
        results.extend(g)
        warm = g[6:]
        if not warm:
            continue
        def total(i):
            return sum(int(r[i]) for r in warm)
        n = len(warm)*120
        print(name, n, "draws", total(3), "notify", total(5), "fences", total(6),
              "ms", *(round(total(i)/1000/n, 5) for i in (2, 4)),
              "wait", round(total(7)/240000/n, 5), "by site",
              [(columns[i], total(i-1), round(total(i)/240000/n, 6)) for i in range(13, len(columns), 4)])
    with dest.open("x", newline="") as out:
        w = csv.writer(out)
        w.writerow(columns)
        w.writerows(results)
