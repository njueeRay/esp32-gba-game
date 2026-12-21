import csv,zlib
from pathlib import Path as P
def rows(name):
 return list(csv.DictReader(open(name+'.csv')))
def batch(src):
 return [l.split(' AVD ')[-1].split() for l in P(src+'.log').read_text(errors='replace').splitlines() if ' AVD ' in l]
a=batch('test67battle')+batch('more67')
b=[l.split()[1:] for l in P('ledger67.log').read_text().splitlines() if l.startswith('AVD ')]
for r in a:assert r==b[int(r[1])//120-1]
assert int(a[-1][1])%720==0
end=int(a[-1][1])//120
assert end<=len(b)
print('matched serial blocks, total blocks, ledger crc',len(a),end,hex(zlib.crc32(P('ledger67.log').read_bytes())))
source=rows('ledger67')[:end]
assert sum(int(r['us']) for r in source[6:])>=1800000000
with open('test67battle.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(source[0]));w.writeheader();w.writerows(source)
for v in (65,67):
 x=rows(f'test{v}battle')
 for k in [0,6]:
  g=x[k:]
  s=sum(int(r['us']) for r in g)/1e6
  print(v,len(g),s,len(g)*120/s/59.7275*100,min(1.2e10/int(r['us'])/59.7275 for r in g),sum(int(r['draws']) for r in g)/s,sum(int(r['missing']) for r in g),g[-1]['residual'])
 print('unique images',len(set(r['image'] for r in x)), 'phase pcm',[len(set(r['pcm_crc'] for r in x[6+i::6])) for i in range(6)])
