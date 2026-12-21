from pathlib import Path as P
import csv,numpy as np
with open('entry68water.csv','w',newline='') as f:
 w=csv.writer(f)
 w.writerow('run f582_us f583_us before after shortage_by_600 added initial_switches'.split())
 for p in sorted(P('.').glob('q6[78][02]r?.bin')):
  m=np.fromfile(p,'<u4',offset=768000)
  ls=[l.split() for l in p.with_suffix('.log').read_text(errors='ignore').splitlines()]
  def val(t,i):
   a=next((r[i] for r in ls if r[:2]==[t,'600']),'0')
   return int(a)
  w.writerow([p.stem,*m[14582:14584],*(m[15582:15584]>>4),val('PLC',3)+val('PLC',4),val('PAD',2)*64,val('PACE',3)])
