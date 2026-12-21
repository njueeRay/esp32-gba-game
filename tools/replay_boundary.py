"""Measure LCD completion intervals, TX supply and ledger consistency at snapshot reload."""
import csv
from pathlib import Path
import struct
import sys
import zlib


def records(path, stamped=False):
    for line in path.read_bytes().splitlines():
        values = line.split()[int(stamped):]
        if values and values[0] in (b"AVD", b"PLC", b"TIME", b"FENCES", b"VIEW"):
            yield [s.decode("ascii") for s in values]


def timeline(root, name):
    if name.startswith("long"):
        wire = list(records(root/(name+".log"), True))
        lines = list(records(root/(name.replace("long", "ledger")+".log")))
        observed = [r for r in wire if r[0] == "AVD"]
        if [r for r in lines if r[0] == "AVD"][:len(observed)] != observed:
            raise ValueError("live and retained blocks differ")
        limit = int(observed[-1][2])
    else:
        lines = list(records(root/(name+".log")))
        limit = 840
    for frame in range(120, limit+1, 120):
        def get(tag):
            row, = [r for r in lines if r[0] == tag and int(r[2 if tag == "AVD" else 1]) == frame]
            return row
        a, p = get("AVD"), get("PLC")
        if get("FENCES")[2] != a[4] or a[12:14] != ["0", "0"]:
            raise ValueError("fences, errors or gaps")
        yield [name, frame, a[3], a[4], a[9], p[3], p[4], a[-1], get("VIEW")[2], get("TIME")[-1]]


def boundary(root, name):
    raw = (root/(name+".bin")).read_bytes()
    card, = [r.split() for r in (root/(name+".log")).read_bytes().splitlines() if r.startswith(b"CARD ")]
    if len(raw) != 832000 or zlib.crc32(raw) != int(card[4], 16):
        raise ValueError("capture checksum")
    m = struct.unpack_from("<16000I", raw, 768000)
    before = max(i for i in range(601, 721) if m[i])
    after = min(i for i in range(721, 841) if m[i])
    lost = [160-n for n in m[4000:5200]]
    if min(lost) < 0:
        raise ValueError("invalid block")
    return [name, before, after, m[after]-m[before], sum(lost), sum(n > 0 for n in lost),
            max(lost), min(m[15000+i] >> 4 for i in range(721, 725)), m[840]-m[600]]


if __name__ == "__main__":
    root = Path(sys.argv[1])
    names = sys.argv[2:]
    for tag, columns, data in [
        ("timeline74", "run frame wall_us draws missing repaired residual image view pcm",
         [row for k in names for row in timeline(root, k)]),
        ("boundary74", "run before after lcd_gap_us missing short_blocks worst_block min_queue_next4 span_600_840_us",
         [boundary(root, k) for k in names if k.startswith("q")])
    ]:
        with (root/(tag+".csv")).open("x", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(columns.split())
            writer.writerows(data)
