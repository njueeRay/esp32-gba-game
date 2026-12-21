from pathlib import Path as P
import csv,statistics as st,sys
def data(name):
 return list(csv.DictReader(open(name+'.csv')))
def write(name,cols,rows):
 with open(name+'.csv','w',newline='') as f:
  w=csv.writer(f);w.writerow(cols.split());w.writerows(rows)
def avg(rows,k):return st.mean(float(r[k]) for r in rows)
def pct(rows):return 100*120*len(rows)*1e6/59.7275/sum(int(r['us']) for r in rows)
def groups(name):
 a=data(name)
 loops=[]
 for i in range(0,len(a)-5,6):
  g=a[i:i+6]
  us=sum(int(r['us']) for r in g)
  draws=sum(int(r['draws']) for r in g)
  loops.append([i//6+1,us,draws,round(720e6/us,4),round(pct(g),4),round(1e6*draws/us,4),round(min(pct([r]) for r in g),4),sum(int(r['missing']) for r in g),g[-1]['residual']])
 write(name+'loops','loop us draws fps pct lcd_hz min_pct missing cumulative_residual',loops)
 print(name,len(loops),round(pct(a[6:]),4),'phase',[round(pct(a[6+i::6]),2) for i in range(6)])
 return loops
groups('test65battle')
assert data('test65battle')==data('ledger65')[:558]
if P('test67battle.csv').exists():groups('test67battle')
for v in sys.argv[1:]:
 rows=data('entry'+v)
 metrics={r['log']:r for r in data('entry'+v+'metrics')}
 out=[]
 for k in sorted({r['run'][:5] for r in rows}):
  g=[r for r in rows if r['run'][:5]==k]
  out.append([k,len(g),round(avg(g,'fps'),3),round(avg(g,'pct'),3),min(float(r['pct']) for r in g),max(float(r['pct']) for r in g),round(avg([metrics[r['run']] for r in g],'lcd_hz'),3),round(avg(g,'lcd95'),2),int(avg(g,'paired_frames')),round(avg(g,'p95'),2),sum(int(r['missing']) for r in g),sum(int(r['plc_residual']) for r in g),sum(int(r['image4'])+int(r['pcm4']) for r in g)])
 write('entry'+v+'summary','group n fps pct min_pct max_pct lcd_hz lcd95 pairs av95 missing residual checks',out)
 for row in out:print(*row)
