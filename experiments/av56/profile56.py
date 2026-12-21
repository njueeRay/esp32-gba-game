"""Compare the two instrumented traces with the uninstrumented av50 windows."""
import csv
from pathlib import Path
def data(log,tag):
    return [s.split(' '+tag+' ')[1].split() for s in Path(log+'.log').read_text(errors='replace').splitlines() if ' '+tag+' ' in s]
rows=[]
for name in ['probe56a','probe56b']:
    if not Path(name+'.log').exists():continue
    for token in ['AVD','TIME']:
        assert [x[-1] for x in data(name,token)[:5]]==[x[-1] for x in data('ruby50',token)[:5]]
    for a,f,r in zip(data(name,'AVD'),data(name,'FINE'),data(name,'RASTER')):
        x=list(map(int,f));y=list(map(int,r))
        assert x[0]==int(a[1])==y[0] and len(x)==23
        assert not int(a[11]) and not int(a[12])
        assert sum(x[16:19])==y[3] and sum(x[19:22])==y[2]
        def ms(z):return round(z/(240000*120),4)
        rows.append([name,x[0],round(int(a[2])/120000,4),x[11],x[15],
                     *map(ms,[x[14],x[13],x[1],x[2],x[3],x[4],*x[5:11],x[12],*x[16:19],x[22]]),*x[19:22]])
        if x[0] in (360,480):print(rows[-1])
with open('profile56.csv','w',newline='') as h:
    w=csv.writer(h)
    w.writerow('log end wall_ms dirty_lines register_writes lines_ms regs_ms init_ms sprites_ms post_sprite_ms post_buffer_ms mode0_ms mode1_reserved mode2_ms mode3_ms mode4_ms mode5_ms pack_ms other_fence_ms capacity_fence_ms finish_fence_ms audio_prep_ms other_count capacity_count finish_count'.split())
    w.writerows(rows)
