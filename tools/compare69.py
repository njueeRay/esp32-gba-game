"""离线读取 av69 本地串口日志，保留缺行，不按行号配对。"""
import csv
from pathlib import Path
import sys

root = Path(sys.argv[1])
out = Path(sys.argv[2])


def records(run, token, column):
    items = {}
    for line in (root / (run + '.log')).read_bytes().splitlines():
        if line.startswith((token + ' ').encode()):
            fields = line.decode('ascii').split()
            frame = int(fields[column])
            if frame in items:
                raise ValueError((run, token, frame))
            items[frame] = fields
    return items


with (out / 'entry69audit.csv').open('w', newline='') as f:
    w = csv.writer(f)
    w.writerow('run frame us draws speed_pct image image_ref pcm pcm_ref'.split())
    for row in csv.DictReader((root / 'entry69.csv').read_text().splitlines()):
        run, ref = row['run'], row['ref']
        av, base = (records(k, 'AVD', 2) for k in (run, ref))
        audio, source = (records(k, 'TIME', 1) for k in (run, ref))
        for frame in range(120, 481, 120):
            t = int(av[frame][3])
            w.writerow([run, frame, t, av[frame][4], round(120e8/t/59.7275, 4),
                        av[frame][-1], base[frame][-1], audio.get(frame, ['NA'])[-1], source[frame][-1]])
