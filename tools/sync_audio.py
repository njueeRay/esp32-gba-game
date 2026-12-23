"""Local TX/MIC3 and source-to-LCD alignment. No ROM or sound published."""
from pathlib import Path
import csv
import sys
import wave
import zlib

import numpy as np
from scipy.signal import correlate

from mic_windows import screen


def pct(values, p):
    return round(float(np.percentile(values, p)), 3) if len(values) else "NA"


def measure(root, name):
    raw = (root/(name+".bin")).read_bytes()
    lines = [l.split() for l in (root/(name+".log")).read_text(errors="replace").splitlines()]
    lines = lines[max(i for i, l in enumerate(lines) if l[:1] == ["CORE"]):]
    def records(tag):
        return [l for l in lines if l[:1] == [tag]]
    card, = records("CARD")
    mode = int(name[3])
    if len(raw) != 832000 or int(card[4], 16) != zlib.crc32(raw) or card[1:4] != ["192000", "192000", "0"]:
        raise ValueError("invalid card record")
    if int(records("CORE")[0][1]) != mode:
        raise ValueError("wrong strategy")
    x, y = np.frombuffer(raw[:768000], "<i2").reshape(-1, 2).astype(float).T
    m = np.frombuffer(raw[768000:], "<u4").astype("int64")
    st, n, rx, g = m[2000:3200], m[4000:5200], m[6000:7200], m[8000:14000]
    quantum = 160
    if int(name[1:3]) >= 76 and mode >= 2:
        quantum = 80
        a, b = n & 255, n >> 8
        st = np.column_stack((st, st+a)).ravel()
        n = np.column_stack((a, b)).ravel()
    if not np.all(st[1:] == st[:-1]+n[:-1]) or np.any(np.diff(rx) <= 0) or max(n) > quantum:
        raise ValueError("timeline")
    c = correlate(y-y.mean(), x-x.mean(), method="fft")/(np.linalg.norm(y-y.mean())*np.linalg.norm(x-x.mean())+1e-12)
    cc = c[len(x)-1:len(x)+1999]
    lag = int(np.argmax(abs(cc)))
    corr = round(float(cc[lag]), 5)
    epoch = np.median(rx-np.arange(1, 1201)*10000)
    start = 601 if name[4] in ("h", "w") else 241
    events = {}
    # Early captures start after the audio writer has primed. Keep the
    # standard speed blocks so a change in the mic window does not move them.
    first = 8 if name[:3] in ("q87", "q88", "q89", "q90", "q91") and name[4] != "w" else start
    for f in range(first+9, 1000):
        if not m[f] or abs(corr) < .5:
            continue
        src = m[1000+f]
        if mode >= 2:
            base, step, repeats = m[8000+f], m[9000+f], m[10000+f]
            if not base or repeats > 24 or repeats*step >= m[11000+f]:
                raise ValueError(("map", name, f))
            out = [base+i*step for i in range(repeats+1)]
        else:
            hits = np.flatnonzero((g > 0) & (src-g >= -64) & (src-g < 64))
            out = hits*128+96+src-g[hits]
        times = []
        for pos in out:
            j = np.searchsorted(st+n, pos, side="right")
            if j >= len(st) or pos < st[j]:
                continue
            tx = j*quantum+pos-st[j]
            if tx+lag >= len(x) or tx < 0 or max(abs(x[max(0, tx-80):tx+80])) < 64:
                continue
            times.append((epoch+(tx+lag)*62.5-m[f])/1000)
        if times:
            events[f] = [len(times), pct(times, 0), pct(times, 50), pct(times, 100), int(m[15000+f] >> 4)]
    for suffix, a in [("mic3", y), ("tx", x)]:
        path = root/(name+"-"+suffix+".wav")
        buf = a.astype("<i2").tobytes()
        if path.exists():
            with wave.open(str(path)) as w:
                if w.readframes(w.getnframes()) != buf:
                    raise ValueError("audio differs")
        else:
            with wave.open(str(path), "wb") as w:
                w.setparams((1, 2, 16000, len(a), "NONE", "NONE"))
                w.writeframes(buf)
    a = records("AVD")
    group = [r for r in a if int(r[2]) in (start+119, start+239)]
    if len(group) != 2 or any(r[12:14] != ["0", "0"] for r in a):
        raise ValueError("I/O")
    seconds = sum(int(l[3]) for l in group)/1e6
    frames = m[start:start+240]
    lcd = np.diff(frames[frames > 0])/1000
    if sum(frames > 0) != sum(int(l[4]) for l in group) or min(lcd) <= 0:
        raise ValueError("LCD")
    mask = (np.arange(quantum) >= n[:, None]).flatten().astype(int)
    edges = np.where(np.diff(np.r_[0, mask, 0]) != 0)[0].reshape(-1, 2)
    max_gap = max([b-a for a, b in edges] or [0])/16
    plc = records("PLC")[-1]
    peaks = np.diff(x)
    stats = [name, round(240/seconds/59.7275*100, 3), round(sum(frames > 0)/seconds, 3),
             pct(lcd, 95), int(sum(mask)), max_gap, plc[3], plc[4], corr, lag/16, len(events),
             pct(abs(peaks), 99.9), int(max(abs(peaks))), int(sum(abs(x) >= 32767))]
    windows = [screen(root, {"log": name, "lag_ms": lag/16, "corr": corr}, k)
               for k in (80, 320)] if corr >= .5 else []
    tones = []
    for _, hz, speed, count, first, last, total in records("PITCH"):
        freq = 16000*(int(count)-1)/(int(last)-int(first))
        tones.append([name, hz, speed, round(freq, 3), round((freq/int(hz)-1)*100, 3), total])
    states = [[name, r[2], r[-1], t[-1]] for r, t in zip(a, records("TIME")) if int(r[2]) <= start+239]
    return stats, events, windows, tones, states


def batch(root, names, folder):
    rows, all_events, windows, tones, states = [], {}, [], [], []
    for name in names:
        stats, events, w, t, s = measure(root, name)
        rows.append(stats)
        all_events[name] = events
        windows.extend(w)
        tones.extend(t)
        states.extend(s)
    detail = []
    for row in rows:
        name = row[0]
        group = [set(e) for k, e in all_events.items() if k[4] == name[4]]
        common = sorted(set.intersection(*group))
        e = all_events[name]
        vals = [e[f][2] for f in common]
        row.extend([len(vals), pct(vals, 50), pct(np.abs(vals), 95), pct([abs(e[f][3]) for f in common], 95),
                    pct([e[f][4]/16 for f in common], 50), pct([abs(a[2]) for a in e.values()], 95)])
        print(*row)
        detail.extend([name, f, *v, int(f in common)] for f, v in e.items())
    if folder:
        folder.mkdir(exist_ok=True)
        for key, header, data in [
            ("metrics", "run speed_pct lcd_hz lcd_p95_ms missing max_gap_ms plc_repaired plc_residual corr lag_ms active step999 max_step rail shared median_ms abs95_ms last95_ms queue50_ms all95_ms", rows),
            ("events", "run frame hits first_ms median_ms last_ms queued shared", detail),
            ("mic", "run ms lag_samples windows active weak longest_ms median_gain min_relative_db rail_samples", windows),
            ("pitch", "run hz speed measured_hz error_pct total", tones),
            ("states", "run frame image pcm", states)
        ]:
            with (folder/(key+".csv")).open("x", newline="") as out:
                writer = csv.writer(out)
                writer.writerow(header.split())
                writer.writerows(data)


if __name__ == "__main__":
    batch(Path(sys.argv[1]), sys.argv[3:], Path(sys.argv[2]) if sys.argv[2] != "-" else None)
